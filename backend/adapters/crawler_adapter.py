"""链家二手房列表页采集适配器。

采集约束：单页间隔不少于 5 秒、轮换 User-Agent、只取列表页公开字段，
``detailUrl`` 作为唯一键用于去重。
"""

from __future__ import annotations

import gzip
import random
import re
import time
from datetime import date
from html import unescape
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen

from backend.adapters.base import DataSourceAdapter, Row
from backend.adapters.normalization import (
    clean_text,
    normalize_area,
    normalize_decoration,
    normalize_integer,
    normalize_time,
    normalize_total_price,
)
from backend.domain.profile import DomainProfile

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0 Safari/537.36",
]

BEIJING_DISTRICTS = {
    "dongcheng": "东城区",
    "xicheng": "西城区",
    "chaoyang": "朝阳区",
    "haidian": "海淀区",
    "fengtai": "丰台区",
    "shijingshan": "石景山区",
    "tongzhou": "通州区",
    "changping": "昌平区",
    "daxing": "大兴区",
    "yizhuang": "亦庄开发区",
    "fangshan": "房山区",
    "shunyi": "顺义区",
    "mentougou": "门头沟区",
    "huairou": "怀柔区",
    "miyun": "密云区",
    "pinggu": "平谷区",
    "yanqing": "延庆区",
}

SHANGHAI_DISTRICTS = {
    "pudong": "浦东新区",
    "minhang": "闵行区",
    "xuhui": "徐汇区",
    "jingan": "静安区",
    "putuo": "普陀区",
    "changning": "长宁区",
    "yangpu": "杨浦区",
    "hongkou": "虹口区",
    "huangpu": "黄浦区",
    "baoshan": "宝山区",
    "jiading": "嘉定区",
    "songjiang": "松江区",
    "qingpu": "青浦区",
    "fengxian": "奉贤区",
    "jinshan": "金山区",
    "chongming": "崇明区",
}

CITY_DISTRICTS = {
    "bj": BEIJING_DISTRICTS,
    "sh": SHANGHAI_DISTRICTS,
}

CITY_BASE_URLS = {
    "bj": "https://bj.lianjia.com/ershoufang/",
    "sh": "https://sh.lianjia.com/ershoufang/",
}


class _ListingParser(HTMLParser):
    """从链家列表页中提取 ``div.info.clear`` 节点。"""

    CAPTURE_CLASSES = {
        "houseInfo": "_house_info",
        "positionInfo": "_position_info",
        "totalPrice": "_total_price",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.items: List[Dict[str, Any]] = []
        self._item: Optional[Dict[str, Any]] = None
        self._item_depth = 0
        self._div_classes: List[set] = []
        self._captures: Dict[str, Dict[str, Any]] = {}
        self._anchor: Optional[Dict[str, Any]] = None

    def handle_starttag(self, tag: str, attrs: List[tuple]) -> None:
        attributes = dict(attrs)
        classes = set((attributes.get("class") or "").split())

        if tag == "div":
            if self._item is None:
                if {"info", "clear"}.issubset(classes):
                    self._item = {
                        "_title": "",
                        "_href": None,
                        "_house_info": "",
                        "_position_info": "",
                        "_total_price": "",
                        "_text": [],
                    }
                    self._item_depth = 1
                    self._div_classes = [classes]
                return

            self._item_depth += 1
            self._div_classes.append(classes)
            for class_name, target in self.CAPTURE_CLASSES.items():
                if class_name in classes and target not in self._captures:
                    self._captures[target] = {"depth": 1, "text": []}
            return

        if self._item is None:
            return

        if tag == "a" and any("title" in classes for classes in self._div_classes):
            self._anchor = {"href": attributes.get("href"), "text": []}

    def handle_data(self, data: str) -> None:
        if self._item is None or not data:
            return
        text = unescape(data)
        self._item["_text"].append(text)
        for capture in self._captures.values():
            capture["text"].append(text)
        if self._anchor is not None:
            self._anchor["text"].append(text)

    def handle_endtag(self, tag: str) -> None:
        if self._item is None:
            return

        if tag == "a" and self._anchor is not None:
            self._item["_title"] = clean_text("".join(self._anchor["text"])) or ""
            self._item["_href"] = self._anchor["href"]
            self._anchor = None
            return

        if tag != "div":
            return

        for target, capture in list(self._captures.items()):
            capture["depth"] -= 1
            if capture["depth"] == 0:
                self._item[target] = clean_text("".join(capture["text"])) or ""
                self._captures.pop(target)

        if self._div_classes:
            self._div_classes.pop()
        self._item_depth -= 1
        if self._item_depth == 0:
            self._item["_text"] = clean_text("".join(self._item["_text"])) or ""
            self.items.append(self._item)
            self._item = None
            self._captures = {}
            self._anchor = None


class LianjiaCrawlerAdapter(DataSourceAdapter):
    """链家二手房列表页采集器。"""

    key = "crawler"
    label = "链家二手房列表页"
    kind = "crawler"

    @property
    def city(self) -> str:
        city = str(self.options.get("city", "bj")).strip().lower()
        return city if city in CITY_BASE_URLS else "bj"

    @property
    def base_url(self) -> str:
        return CITY_BASE_URLS[self.city]

    def fetch(self, limit: Optional[int] = None) -> List[Row]:
        """按区域和页码采集，返回去重后的 13 槽位数据。"""
        target = max(1, int(limit or self.options.get("limit", 30)))
        interval = max(float(self.options.get("interval", 5.0)), 5.0)
        pages = max(1, int(self.options.get("pages", self.options.get("max_pages", 1))))
        districts = self.options.get("districts")
        if districts is None:
            districts = [""]
        if isinstance(districts, str):
            districts = [districts]

        fetcher = self.options.get("fetcher", self._request_html)
        sleeper = self.options.get("sleeper", self._sleep)
        collected_at = self.options.get("collected_at") or date.today()
        rows: List[Row] = []
        seen_urls = set()
        requests_made = 0

        for district in districts:
            district_code = str(district).strip().lower()
            district_label = CITY_DISTRICTS[self.city].get(district_code, district_code)
            for page in range(1, pages + 1):
                if len(rows) >= target:
                    break
                if requests_made:
                    sleeper(interval)

                page_url = self._page_url(district_code, page)
                html = fetcher(page_url, self._headers())
                requests_made += 1
                if self._looks_like_login(html):
                    raise RuntimeError("链家列表页要求登录或验证，未绕过站点限制，本次采集已停止")

                for item in self._parse_html(
                    html,
                    page_url=page_url,
                    district_label=district_label,
                    collected_at=collected_at,
                ):
                    detail_url = item.get("detailUrl")
                    if not detail_url or detail_url in seen_urls:
                        continue
                    seen_urls.add(detail_url)
                    rows.append(item)
                    if len(rows) >= target:
                        break

            if len(rows) >= target:
                break

        if not rows:
            raise RuntimeError("列表页未解析到房源，请检查页面结构或站点反爬限制")
        return rows

    def _page_url(self, district_code: str, page: int) -> str:
        if district_code:
            return f"{self.base_url}{district_code}/pg{page}/"
        return f"{self.base_url}pg{page}/"

    def _headers(self) -> Dict[str, str]:
        return {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.7",
            "Referer": self.base_url,
            "Connection": "close",
        }

    @staticmethod
    def _looks_like_login(html: str) -> bool:
        markers = ("ke-passport", "loginApp", "loginHolder")
        return any(marker in (html or "") for marker in markers)

    def _request_html(self, url: str, headers: Dict[str, str]) -> str:
        request = Request(url, headers=headers)
        try:
            with urlopen(request, timeout=float(self.options.get("timeout", 15))) as response:
                payload = response.read()
                if response.headers.get("Content-Encoding", "").lower() == "gzip":
                    payload = gzip.decompress(payload)
                charset = response.headers.get_content_charset() or "utf-8"
                return payload.decode(charset, errors="replace")
        except HTTPError as exc:
            if exc.code == 403:
                raise RuntimeError("链家返回 403，已停止采集；请降低频率后稍后重试") from exc
            raise RuntimeError(f"链家请求失败：HTTP {exc.code}") from exc
        except URLError as exc:
            raise RuntimeError(f"链家请求失败：{exc.reason}") from exc

    def _parse_html(
        self,
        html: str,
        page_url: Optional[str] = None,
        district_label: Optional[str] = None,
        collected_at: Any = None,
    ) -> List[Row]:
        parser = _ListingParser()
        parser.feed(html)
        parser.close()
        source_url = page_url or self.base_url
        return [
            self._parse_item(item, source_url, district_label, collected_at)
            for item in parser.items
        ]

    def _parse_item(
        self,
        item: Dict[str, Any],
        source_url: str,
        district_label: Optional[str],
        collected_at: Any,
    ) -> Row:
        house_info = item.get("_house_info") or ""
        position_info = item.get("_position_info") or ""
        full_text = item.get("_text") or ""
        parts = [part.strip() for part in house_info.split("|") if part.strip()]

        layout = self._first_match(r"(\d+\s*室\s*\d+\s*厅)", f"{item.get('_title', '')} {house_info}")
        area = normalize_area(self._first_match(r"([\d.]+)\s*(?:平米|平方米|㎡)", house_info))
        total_price = normalize_total_price(item.get("_total_price"))
        decoration = normalize_decoration(
            next((part for part in parts if normalize_decoration(part) in {"精装", "简装", "毛坯", "豪装", "中装"}), None)
        )
        orientation = next(
            (part for part in parts if re.fullmatch(r"[东南西北]{1,3}", part)),
            None,
        )
        floor = next((part for part in parts if "楼层" in part), None)
        year_text = f"{item.get('_title', '')} {house_info}"
        built_year = (
            self._first_match(r"((?:19|20)\d{2})\s*年建", year_text)
            or self._first_match(r"建成\s*((?:19|20)\d{2})\s*年", year_text)
        )
        age = normalize_integer(f"{built_year}年" if built_year else None)
        community = self._community(parts, position_info)
        department = self._department(position_info, district_label)
        rights = self._rights(full_text)
        title = clean_text(item.get("_title")) or community or layout
        detail_url = urljoin(source_url, item.get("_href") or "")

        allergy = " · ".join(value for value in (orientation, rights) if value) or None
        return self.normalize(
            {
                "type": re.sub(r"\s+", "", layout) if layout else None,
                "gender": decoration,
                "age": age,
                "time": normalize_time(collected_at),
                "content": title,
                "docName": None,
                "docHospital": community,
                "department": department,
                "detailUrl": detail_url or None,
                "height": area,
                "weight": total_price,
                "illDuration": floor,
                "allergy": allergy,
            }
        )

    @staticmethod
    def _first_match(pattern: str, text: str) -> Optional[str]:
        match = re.search(pattern, text or "")
        return match.group(1) if match else None

    @staticmethod
    def _community(parts: List[str], position_info: str) -> Optional[str]:
        ignored = (
            "室",
            "厅",
            "平米",
            "㎡",
            "楼层",
            "年建",
            "板楼",
            "塔楼",
            "平层",
            "别墅",
        )
        for part in parts:
            if any(token in part for token in ignored):
                continue
            if re.fullmatch(r"[东南西北]{1,3}", part):
                continue
            if normalize_decoration(part) in {"精装", "简装", "毛坯", "豪装", "中装"}:
                continue
            return clean_text(part)
        first_position = re.split(r"\s+-\s+|\s+/\s+", position_info)[0]
        return clean_text(first_position)

    @staticmethod
    def _department(position_info: str, district_label: Optional[str]) -> Optional[str]:
        if district_label and district_label in position_info:
            return district_label
        position_parts = [
            part.strip()
            for part in re.split(r"\s+-\s+|\s+/\s+", position_info)
            if part.strip()
        ]
        if position_parts:
            return clean_text(position_parts[-1])
        return district_label

    @staticmethod
    def _rights(text: str) -> Optional[str]:
        for right in ("满五唯一", "满五", "满二", "唯一"):
            if right in text:
                return right
        return None

    # ------------------------------------------------------------------ 工具
    @staticmethod
    def _sleep(interval: float = 5.0) -> None:
        time.sleep(interval)

    def describe(self) -> Dict[str, Any]:
        info = super().describe()
        info["site"] = self.base_url
        info["city"] = self.city
        info["interval_seconds"] = self.options.get("interval", 5)
        info["districts"] = self.options.get("districts") or [""]
        info["pages"] = self.options.get("pages", 1)
        info["limit"] = self.options.get("limit", 30)
        return info
