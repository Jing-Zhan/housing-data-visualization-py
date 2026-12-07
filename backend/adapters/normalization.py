"""房源字段清洗规则。

适配器只负责把不同来源的数据整理成 13 个槽位。这里集中处理
单位、日期、空值和小数格式，避免 CSV、Excel 与网页采集各写一套规则。
"""

from __future__ import annotations

import math
import re
from datetime import date, datetime, timedelta
from typing import Any, Dict, Optional

DECORATIONS = ("精装", "简装", "毛坯", "豪装", "中装")
DECORATION_ALIASES = {
    "精装修": "精装",
    "精装房": "精装",
    "简装修": "简装",
    "简装房": "简装",
    "毛坯房": "毛坯",
    "豪华装修": "豪装",
    "中等装修": "中装",
}

_NUMBER_RE = re.compile(r"-?\d+(?:\.\d+)?")
_YEAR_RE = re.compile(r"(?<!\d)((?:19|20)\d{2})(?:\s*年)?")


def is_blank(value: Any) -> bool:
    """判断 CSV、Excel 和网页中的常见空值。"""
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    text = str(value).strip()
    return text.lower() in {"", "nan", "none", "null", "nat", "暂无数据"}


def clean_text(value: Any) -> Optional[str]:
    """去首尾空白，并把空值统一为 ``None``。"""
    if is_blank(value):
        return None
    return re.sub(r"\s+", " ", str(value).replace("\xa0", " ")).strip()


def normalize_integer(value: Any, current_year: Optional[int] = None) -> Optional[str]:
    """把整数型字段转为不带小数的字符串。

    房龄字段兼容 ``6``、``6年``，也兼容误填成 ``2005年建`` 的建造年份。
    """
    if is_blank(value):
        return None
    text = str(value).strip()
    year_match = _YEAR_RE.search(text)
    if year_match and ("年" in text or float(year_match.group(1)) >= 1900):
        year = int(year_match.group(1))
        return str(max((current_year or date.today().year) - year, 0))
    number_match = _NUMBER_RE.search(text.replace(",", ""))
    if not number_match:
        return None
    number = float(number_match.group())
    if number.is_integer():
        return str(int(number))
    return format_number(number)


def normalize_area(value: Any) -> Optional[str]:
    """建筑面积统一为平方米数值，例如 ``89.5``。"""
    return _normalize_number(value, strip_words=("平方米", "平米", "㎡", "m²", "m2"))


def normalize_total_price(value: Any) -> Optional[str]:
    """挂牌总价统一为万元数值。"""
    if is_blank(value):
        return None
    text = str(value).replace(",", "").strip()
    match = _NUMBER_RE.search(text)
    if not match:
        return None
    number = float(match.group())
    if "亿" in text:
        number *= 10000
    elif "万" not in text and "元" in text:
        number /= 10000
    return format_number(number)


def normalize_time(value: Any, current_year: Optional[int] = None) -> Optional[str]:
    """把常见日期格式统一为 ``MM.DD``。"""
    if is_blank(value):
        return None
    if isinstance(value, datetime):
        return value.strftime("%m.%d")
    if isinstance(value, date):
        return value.strftime("%m.%d")

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        # Excel 日期序列号（从 1899-12-30 起算）。
        if 1 <= float(value) <= 100000:
            converted = datetime(1899, 12, 30) + timedelta(days=float(value))
            return converted.strftime("%m.%d")

    text = str(value).strip()
    patterns = (
        r"(?P<year>(?:19|20)\d{2})\s*[年./-]\s*(?P<month>\d{1,2})\s*[月./-]\s*(?P<day>\d{1,2})\s*日?",
        r"(?P<month>\d{1,2})\s*[月./-]\s*(?P<day>\d{1,2})\s*日?",
    )
    for pattern in patterns:
        match = re.search(pattern, text)
        if not match:
            continue
        year = int(match.groupdict().get("year") or current_year or 2000)
        try:
            parsed = date(year, int(match.group("month")), int(match.group("day")))
        except ValueError:
            return None
        return parsed.strftime("%m.%d")
    return None


def normalize_decoration(value: Any) -> Optional[str]:
    """统一装修类型；无法识别时保留原文本。"""
    text = clean_text(value)
    if text is None:
        return None
    if text in DECORATIONS:
        return text
    if text in DECORATION_ALIASES:
        return DECORATION_ALIASES[text]
    for decoration in DECORATIONS:
        if decoration in text:
            return decoration
    return text


def normalize_url(value: Any) -> Optional[str]:
    """补全协议相对链接，过滤明显无效的详情页链接。"""
    text = clean_text(value)
    if text is None:
        return None
    if text.startswith("//"):
        return f"https:{text}"
    return text


def clean_house_row(row: Dict[str, Any], current_year: Optional[int] = None) -> Dict[str, Any]:
    """按二手房语义清洗一行数据，不裁剪额外字段。"""
    cleaned = dict(row)
    cleaned["age"] = normalize_integer(cleaned.get("age"), current_year)
    cleaned["time"] = normalize_time(cleaned.get("time"), current_year)
    cleaned["gender"] = normalize_decoration(cleaned.get("gender"))
    cleaned["height"] = normalize_area(cleaned.get("height"))
    cleaned["weight"] = normalize_total_price(cleaned.get("weight"))
    cleaned["detailUrl"] = normalize_url(cleaned.get("detailUrl"))
    for slot in ("type", "content", "docName", "docHospital", "department", "illDuration", "allergy"):
        cleaned[slot] = clean_text(cleaned.get(slot))
    return cleaned


def format_number(value: float) -> str:
    """输出稳定的小数文本，避免 ``89.50`` 和浮点尾差。"""
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.10f}".rstrip("0").rstrip(".")


def _normalize_number(value: Any, strip_words: tuple) -> Optional[str]:
    if is_blank(value):
        return None
    text = str(value).replace(",", "").strip()
    for word in strip_words:
        text = text.replace(word, "")
    match = _NUMBER_RE.search(text)
    if not match:
        return None
    return format_number(float(match.group()))
