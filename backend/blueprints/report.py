"""报告生成接口：按模板从当前数据快照现算，可下载 HTML 与 DOCX。"""

from __future__ import annotations

from uuid import uuid4

from flask import Blueprint, Response, current_app, jsonify, request, send_file

from backend.report.builder import TEMPLATES, build
from backend.report.render import to_docx, to_html

bp = Blueprint("report", __name__, url_prefix="/api/reports")

#: 已生成的报告留在内存里供下载，够演示用，不落盘
REPORTS_KEY = "generated_reports"
KEEP = 20
FORMATS = ("html", "docx")


@bp.get("/health")
def health():
    return jsonify({
        "code": 200, "message": "success",
        "data": {"status": "ready", "formats": list(FORMATS), "templates": list(TEMPLATES)},
    })


@bp.get("/templates")
def templates():
    return jsonify({"code": 200, "message": "success", "data": [
        {"id": key, "title": value["title"], "desc": value["desc"]} for key, value in TEMPLATES.items()
    ]})


@bp.post("/generate")
def generate():
    payload = request.get_json(silent=True) or {}
    template_id = payload.get("templateId") or "tpl-month"
    if template_id not in TEMPLATES:
        return jsonify({"code": 400, "message": f"模板不存在：{template_id}", "data": None}), 400
    filters = payload.get("filters") or {}
    if not isinstance(filters, dict):
        return jsonify({"code": 400, "message": "filters 必须是对象", "data": None}), 400

    report = build(current_app, template_id, str(payload.get("title") or ""), filters)
    report["id"] = uuid4().hex[:12]
    store = current_app.extensions.setdefault(REPORTS_KEY, {})
    store[report["id"]] = report
    while len(store) > KEEP:
        store.pop(next(iter(store)))

    return jsonify({"code": 200, "message": "success", "data": {
        **report,
        "downloadUrl": f"/api/reports/{report['id']}.html",
        "downloadUrlDocx": f"/api/reports/{report['id']}.docx",
    }})


@bp.get("/<report_id>.<fmt>")
def download(report_id, fmt):
    if fmt not in FORMATS:
        return jsonify({"code": 400, "message": "只支持 html 或 docx", "data": None}), 400
    report = current_app.extensions.get(REPORTS_KEY, {}).get(report_id)
    if report is None:
        return jsonify({"code": 404, "message": "报告已过期，请重新生成", "data": None}), 404
    if fmt == "docx":
        return send_file(
            to_docx(report), as_attachment=True,
            download_name=f"{report['id']}.docx",
            mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    return Response(to_html(report), mimetype="text/html")
