"""让测试可以直接 import backend 包。"""

import os
import sys
from pathlib import Path

os.environ["SCHEDULER_ENABLED"] = "false"

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
