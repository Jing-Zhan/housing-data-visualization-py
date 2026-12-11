"""报告渲染：同一份数据块输出 HTML（浏览器可打印为 PDF）与 DOCX。"""

from __future__ import annotations

from html import escape
from io import BytesIO
from typing import Any, Dict


def blocks(report: Dict[str, Any]) -> list:
    """把报告数据块整理成 (标题, 类型, 内容)，HTML 与 DOCX 共用。"""
    metrics, sections, out = report["metrics"], report["sections"], []
    if "overview" in sections:
        out.append(("概览指标", "kv", [
            ("匹配样本", f"{report['matched']} 套"),
            ("平均总价", _wan(metrics["avgPrice"])),
            ("总价中位数", _wan(metrics["medianPrice"])),
            ("总价区间", f"{_wan(metrics['minPrice'])} ~ {_wan(metrics['maxPrice'])}"),
            ("平均建筑面积", _num(metrics["avgArea"], " ㎡")),
            ("平均单价", _num(metrics["avgUnitPrice"], " 万元/㎡")),
        ]))
    if "districts" in sections and report["districts"]:
        out.append(("区域分布（按套数）", "table", (
            ["区域", "套数", "均价（万元）", "平均面积（㎡）"],
            [[item["name"], item["count"], item["avgWeight"], item["avgHeight"]] for item in report["districts"]],
        )))
    if "layouts" in sections and report["layouts"]:
        out.append(("户型结构", "table", (
            ["户型", "套数", "均价（万元）", "平均面积（㎡）"],
            [[item["name"], item["count"], item["avgWeight"], item["avgHeight"]] for item in report["layouts"]],
        )))
    if "bands" in sections:
        total = sum(item["count"] for item in report["bands"]) or 1
        out.append(("总价分档", "table", (
            ["档位", "套数", "占比"],
            [[item["name"], item["count"], f"{item['count'] / total:.1%}"] for item in report["bands"]],
        )))
    if "samples" in sections and report["samples"]:
        out.append(("明细样本（前 15 条）", "table", (
            ["区域", "小区", "户型", "装修", "面积（㎡）", "总价（万元）", "日期"],
            [[row["department"], row["docHospital"], row["type"], row["gender"],
              row["height"], row["weight"], row["time"]] for row in report["samples"]],
        )))
    source = report["source"]
    out.append(("数据来源", "kv", [
        ("数据来源", str(source["label"])),
        ("记录性质", source["recordKind"]),
        ("数据源总记录", f"{source['recordCount']} 条"),
        ("快照 revision", str(source["revision"])),
        ("快照读取时间", str(source["loadedAt"] or "—")),
        ("筛选条件", "、".join(f"{k}={v}" for k, v in report["filters"].items()) or "全部数据"),
        ("生成时间", report["generatedAt"]),
    ]))
    return out


def _num(value, unit=""):
    return "—" if value is None else f"{value}{unit}"


def _wan(value):
    return "—" if value is None else f"{value} 万元"


def to_html(report: Dict[str, Any]) -> str:
    parts = [
        "<!doctype html><html lang='zh-CN'><meta charset='utf-8'>",
        f"<title>{escape(report['title'])}</title>",
        "<style>",
        "body{font-family:'Microsoft YaHei',system-ui,sans-serif;max-width:900px;margin:44px auto;padding:0 24px;color:#333a52;line-height:1.75}",
        "h1{font-size:25px;margin:0 0 6px}h2{font-size:16px;margin:30px 0 10px;padding-bottom:6px;border-bottom:1px solid #e7eaf3}",
        ".meta{color:#8b95a9;font-size:12px;margin-bottom:8px}",
        "table{border-collapse:collapse;width:100%;font-size:13px;margin-top:6px}",
        "th,td{border:1px solid #e7eaf3;padding:7px 10px;text-align:left}th{background:#f7f8fc;color:#6c7790;font-weight:600}",
        "dl{display:grid;grid-template-columns:150px 1fr;gap:6px 14px;font-size:13px;margin:6px 0}",
        "dt{color:#8b95a9}dd{margin:0}",
        ".note{color:#98a2b4;font-size:12px;margin-top:26px;border-top:1px solid #e7eaf3;padding-top:12px}",
        "@media print{body{margin:0}h2{page-break-after:avoid}}",
        "</style>",
        f"<h1>{escape(report['title'])}</h1>",
        f"<p class='meta'>{escape(report['templateName'])} · 生成于 {report['generatedAt']} · 匹配 {report['matched']} 套</p>",
    ]
    for heading, kind, content in blocks(report):
        parts.append(f"<h2>{escape(heading)}</h2>")
        if kind == "kv":
            parts.append("<dl>" + "".join(
                f"<dt>{escape(str(key))}</dt><dd>{escape(str(value))}</dd>" for key, value in content
            ) + "</dl>")
        else:
            header, rows = content
            parts.append("<table><thead><tr>" + "".join(f"<th>{escape(str(c))}</th>" for c in header) + "</tr></thead><tbody>")
            parts.append("".join(
                "<tr>" + "".join(f"<td>{escape('—' if cell in (None, '') else str(cell))}</td>" for cell in row) + "</tr>"
                for row in rows
            ))
            parts.append("</tbody></table>")
    parts.append(
        "<p class='note'>本报告的每个数字都由后端按当前数据快照实时计算，"
        "与数据管理页、大屏使用同一个读取源。需要 PDF 时用浏览器打印并选择「另存为 PDF」。</p>"
    )
    parts.append("</html>")
    return "".join(parts)


def to_docx(report: Dict[str, Any]) -> BytesIO:
    from docx import Document

    document = Document()
    document.add_heading(report["title"], level=0)
    document.add_paragraph(f"{report['templateName']} · 生成于 {report['generatedAt']}")
    for heading, kind, content in blocks(report):
        document.add_heading(heading, level=1)
        if kind == "kv":
            table = document.add_table(rows=0, cols=2)
            for key, value in content:
                cells = table.add_row().cells
                cells[0].text, cells[1].text = str(key), str(value)
        else:
            header, rows = content
            table = document.add_table(rows=1, cols=len(header))
            table.style = "Table Grid"
            for index, name in enumerate(header):
                table.rows[0].cells[index].text = str(name)
            for row in rows:
                cells = table.add_row().cells
                for index, cell in enumerate(row):
                    cells[index].text = "—" if cell in (None, "") else str(cell)
    stream = BytesIO()
    document.save(stream)
    stream.seek(0)
    return stream
