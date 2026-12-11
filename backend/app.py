"""应用入口：创建 Flask 应用并注册蓝图。

本地运行::

    python -m backend.app

默认使用 mock 数据源，无需数据库即可访问 /api/dashboard/overview。
"""

from __future__ import annotations

import os

from flask import Flask, jsonify
from flask_cors import CORS
from werkzeug.exceptions import BadRequest

from backend import __version__
from backend.adapters.base import AdapterConfigError
from backend.blueprints.ai import bp as ai_bp
from backend.blueprints.dashboard import bp as dashboard_bp
from backend.blueprints.data import bp as data_bp
from backend.blueprints.domain import bp as domain_bp
from backend.blueprints.predict import bp as predict_bp
from backend.blueprints.report import bp as report_bp
from backend.config import Config
from backend.runtime import get_profile, init_runtime

BLUEPRINTS = (dashboard_bp, data_bp, domain_bp, ai_bp, predict_bp, report_bp)


def create_app(config_object=None) -> Flask:
    """应用工厂，测试时可注入自定义配置。"""
    app = Flask(__name__)
    app.config.from_object(config_object or Config)
    app.json.ensure_ascii = False
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    init_runtime(app)

    for blueprint in BLUEPRINTS:
        app.register_blueprint(blueprint)

    @app.before_request
    def _start_collector():
        """第一个请求进来时才挂上定时采集。

        放在这里而不是模块顶层或 ``__main__``：``flask run``、``flask --app ... run``、
        ``python -m backend.app`` 都能覆盖，而 pytest 和任何只是 import 本模块的脚本
        都不会意外打真实站点。开着热重载时主进程不接收请求，也就不会重复启动。
        """
        if app.extensions.get("collector"):
            return
        from backend.services.scheduler_service import autostart

        app.extensions["collector"] = autostart(app) or "disabled"

    @app.get("/api/health")
    def health():
        from backend.services.scheduler_service import status as scheduler_status

        profile = get_profile(app)
        return jsonify(
            {
                "code": 200,
                "message": "success",
                "data": {
                    "version": __version__,
                    "domain": profile.name,
                    "title": profile.title,
                    "dataSource": app.config.get("DATA_SOURCE"),
                    "readSource": app.config.get("DATA_READ_SOURCE"),
                    "scheduler": scheduler_status(app),
                },
            }
        )

    @app.errorhandler(BadRequest)
    def bad_request(error):
        return jsonify({"code": 400, "message": error.description, "data": None}), 400

    @app.errorhandler(NotImplementedError)
    def not_implemented(error):
        return jsonify(
            {"code": 501, "message": str(error) or "功能暂未实现", "data": None}
        ), 501

    @app.errorhandler(AdapterConfigError)
    def adapter_config_error(error):
        """数据源配置问题（如 CSV_PATH 未填、文件不存在）按 400 处理。"""
        return jsonify({"code": 400, "message": str(error), "data": None}), 400

    @app.errorhandler(404)
    def not_found(_error):
        return jsonify({"code": 404, "message": "接口不存在", "data": None}), 404

    @app.errorhandler(500)
    def server_error(error):
        app.logger.exception("服务异常：%s", error)
        return jsonify({"code": 500, "message": "服务内部错误", "data": None}), 500

    return app


app = create_app()


if __name__ == "__main__":
    # 定时采集由 before_request 启动（首个请求触发），这里只管起服务。
    app.run(
        host=os.getenv("FLASK_RUN_HOST", "127.0.0.1"),
        port=int(os.getenv("FLASK_RUN_PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "1").lower() not in ("0", "false", "no"),
    )
