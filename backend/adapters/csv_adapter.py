"""离线文件适配器：读取 CSV / Excel、清洗并映射到 13 个槽位。

用法::

    adapter = CsvAdapter(profile, path="data/sample_house.csv")
    rows = adapter.fetch(limit=100)
    print(adapter.errors)
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from backend.adapters.base import DataSourceAdapter, Row
from backend.adapters.normalization import clean_house_row, clean_text
from backend.domain.profile import DomainProfile


class CsvAdapter(DataSourceAdapter):
    """CSV / Excel 文件适配器，列名即槽位名。"""

    key = "csv"
    label = "离线文件（CSV / Excel）"
    kind = "file"

    # 历史成交数据没有原始标题描述，content 允许为空；
    # 类型、区域和详情链接仍然是不可缺失的事实字段。
    REQUIRED = ("type", "department", "detailUrl")

    def fetch(self, limit: Optional[int] = None) -> List[Row]:
        path = self.options.get("path")
        if not path:
            raise ValueError("CsvAdapter 需要 path 参数")

        file_path = Path(path)
        if not file_path.exists():
            raise FileNotFoundError(f"数据文件不存在：{file_path}")

        if file_path.suffix.lower() in (".xlsx", ".xls", ".xlsm"):
            headers, records = self._read_excel(file_path)
        else:
            headers, records = self._read_csv(file_path)

        self._validate_headers(headers)
        if not records:
            raise ValueError("文件没有数据行")

        self.errors: List[Dict[str, Any]] = []
        rows: List[Row] = []
        for line_number, record in enumerate(records, start=2):
            cleaned = (
                clean_house_row(record)
                if self.profile.name == "house"
                else {key: clean_text(value) for key, value in record.items()}
            )
            missing = [key for key in self.REQUIRED if not cleaned.get(key)]
            if missing:
                self.errors.append(
                    {
                        "line": line_number,
                        "missing": missing,
                        "message": f"第 {line_number} 行缺少必填字段：{', '.join(missing)}",
                    }
                )
            rows.append(self.normalize(cleaned))

        return rows[:limit] if limit else rows

    def _validate_headers(self, headers: Sequence[str]) -> None:
        """允许省略可选字段，但拒绝拼错的未知列。"""
        normalized = [str(header).strip() for header in headers if str(header).strip()]
        missing = [key for key in self.REQUIRED if key not in normalized]
        if missing:
            raise ValueError(f"文件缺少必需列：{', '.join(missing)}")

        unknown = [header for header in normalized if header not in self.profile.slots]
        if unknown:
            raise ValueError(f"文件包含未知列：{', '.join(unknown)}")

    @staticmethod
    def _read_csv(file_path: Path) -> tuple:
        for encoding in ("utf-8-sig", "gb18030"):
            try:
                with file_path.open("r", encoding=encoding, newline="") as handle:
                    reader = csv.DictReader(handle)
                    headers = reader.fieldnames or []
                    return headers, list(reader)
            except UnicodeDecodeError:
                continue
        raise UnicodeDecodeError("csv", b"", 0, 1, "无法识别文件编码，请另存为 UTF-8")

    @staticmethod
    def _read_excel(file_path: Path) -> tuple:
        try:
            import pandas as pd
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("读取 Excel 需要 pandas，请执行 pip install -r requirements.txt") from exc
        frame = pd.read_excel(file_path)
        headers = [str(column).strip() for column in frame.columns]
        records = frame.where(frame.notnull(), None).to_dict(orient="records")
        return headers, records
