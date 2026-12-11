"""测试的公共装置。

对话历史与模型配置都会落盘，单元测试不能读写本机 ``instance/`` 下的真实文件，
所以这两个路径统一指向 pytest 的临时目录；模型调用一律被 monkeypatch 掉，不发真实请求。
"""

import os
import sys
from pathlib import Path

import pytest

os.environ["SCHEDULER_ENABLED"] = "false"

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture
def chat_client(tmp_path):
    """配好假模型与临时历史库的客户端，等价于"已经配置过、但不会真请求模型"。"""
    from backend.app import create_app
    from backend.config import TestConfig

    class ChatTest(TestConfig):
        AGENT_MODEL = "test-model"
        AGENT_API_KEY = "test-key"
        CHAT_DB_PATH = str(tmp_path / "chat.sqlite3")

    return create_app(ChatTest).test_client()


@pytest.fixture
def unconfigured_client(tmp_path):
    """没有模型与密钥的客户端，用来验证 503 与"先去配置"的提示。"""
    from backend.app import create_app
    from backend.config import TestConfig

    class BareTest(TestConfig):
        AGENT_MODEL = ""
        AGENT_API_KEY = ""
        CHAT_DB_PATH = str(tmp_path / "chat.sqlite3")

    return create_app(BareTest).test_client()


@pytest.fixture
def config_client(tmp_path):
    """可读写模型配置的客户端，配置落在临时目录。"""
    from backend.app import create_app
    from backend.config import TestConfig

    class ConfigTest(TestConfig):
        AGENT_USE_STORED_CONFIG = True
        AGENT_CONFIG_FILE = str(tmp_path / "agent_config.json")
        AGENT_MODEL = ""
        AGENT_API_KEY = ""
        AGENT_TIMEOUT = 60
        CHAT_DB_PATH = str(tmp_path / "chat.sqlite3")

    return create_app(ConfigTest).test_client()
