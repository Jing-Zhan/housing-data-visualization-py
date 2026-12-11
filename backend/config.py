"""应用配置：全部从环境变量读取，默认值只用于本地开发。"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent

load_dotenv(PROJECT_DIR / ".env")


class Config:
    """Flask 配置对象。"""

    SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "dev-only-secret")

    # 领域与数据源
    DOMAIN = os.getenv("DOMAIN", "house")
    DATA_SOURCE = os.getenv("DATA_SOURCE", "mock")
    MOCK_ROWS = int(os.getenv("MOCK_ROWS", "300"))
    # 数据读取源：mock=适配器缓存（默认，前端无感）；db=数据库优先（空库回退适配器）
    DATA_READ_SOURCE = os.getenv("DATA_READ_SOURCE", "mock")

    # 数据源适配器参数（DATA_SOURCE 的配置出口，见 docs/13 第 3.2 节）
    CSV_PATH = os.getenv("CSV_PATH", "")
    CRAWLER_CITY = os.getenv("CRAWLER_CITY", "bj")
    CRAWLER_PAGES = int(os.getenv("CRAWLER_PAGES", "1"))
    CRAWLER_LIMIT = int(os.getenv("CRAWLER_LIMIT", "30"))
    CRAWLER_INTERVAL = int(os.getenv("CRAWLER_INTERVAL", "5"))

    # 目录
    DOMAIN_DIR = BASE_DIR / "domain" / "profiles"
    LEGACY_DIR = BASE_DIR / "legacy"

    # 定时采集（需求 7.3：演示模式每 30 秒，采集模式按小时）
    SCHEDULER_ENABLED = os.getenv("SCHEDULER_ENABLED", "false").lower() in ("1", "true", "yes")
    SCHEDULER_INTERVAL = int(os.getenv("SCHEDULER_INTERVAL", "30"))

    # 数据库
    DB_CONFIG = {
        "host": os.getenv("DB_HOST", "127.0.0.1"),
        "port": int(os.getenv("DB_PORT", "3306")),
        "user": os.getenv("DB_USER", "root"),
        "password": os.getenv("DB_PASSWORD", ""),
        "database": os.getenv("DB_NAME", "housinginfo"),
        "charset": os.getenv("DB_CHARSET", "utf8mb4"),
    }

    # 大模型对话：三项都填了才启用。密钥只放在 .env，不要写进本文件（本文件进版本库）
    AGENT_BASE_URL = os.getenv("AGENT_BASE_URL", "https://api.openai.com/v1")
    AGENT_API_KEY = os.getenv("AGENT_API_KEY") or os.getenv("OPENAI_API_KEY", "")
    AGENT_MODEL = os.getenv("AGENT_MODEL", "")
    # 一轮问答的总预算（秒）。推理模型单轮就要十几秒，留够 4 轮左右
    AGENT_TIMEOUT = int(os.getenv("AGENT_TIMEOUT", "60"))
    # 是否读取前端保存到 instance/agent_config.json 的配置（测试里关掉，避免用上真实密钥）
    AGENT_USE_STORED_CONFIG = os.getenv("AGENT_USE_STORED_CONFIG", "true").lower() in ("1", "true", "yes")
    # 页面保存的配置文件位置；空表示用 instance/agent_config.json（测试里指向临时目录）
    AGENT_CONFIG_FILE = os.getenv("AGENT_CONFIG_FILE", "")

    # 对话历史库（SQLite）。空表示用 instance/chat_history.sqlite3，只属于本机运行产物
    CHAT_DB_PATH = os.getenv("CHAT_DB_PATH", "")

    JSON_AS_ASCII = False


class TestConfig(Config):
    """单元测试配置：不连数据库，固定使用 mock 数据。"""

    TESTING = True
    SCHEDULER_ENABLED = False
    DATA_READ_SOURCE = "mock"
    DATA_SOURCE = "mock"
    MOCK_ROWS = 50
    # 测试只认本文件里的配置，不读 instance/ 下页面保存的真实密钥
    AGENT_USE_STORED_CONFIG = False
    # 把 .env 里的真实模型配置清掉，免得单测真的去打 DeepSeek
    AGENT_BASE_URL = "http://127.0.0.1:9/v1"
    AGENT_MODEL = ""
    AGENT_API_KEY = ""
    AGENT_TIMEOUT = 30
