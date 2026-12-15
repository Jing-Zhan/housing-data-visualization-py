# 城市居住数据可视化与智能分析平台

一个能跑起来的二手房数据平台：**采集 → 入库（去重 + 版本快照）→ 大屏可视化 → 机器学习预测 → AI 对话问答 → 报告导出**。

基于开源项目「医疗数据可视化系统」扩展而来，沿用原来的 13 个业务字段作为通用槽位，
靠「领域配置 + 数据源适配器」切换题材，因此换成医疗、二手车等题材时数据库结构不用动。

- **形态**：Flask 后端 + Vue 2 前端 + MySQL 存储
- **数据**：北京二手房。在线采自链家公开列表页，或导入离线 CSV / 样例文件
- **当前进度**：数据链路、可视化、模型预测、AI 对话、报告导出均已可用

---

## 一、这个系统能看什么

| 页面 | 地址 | 内容 |
|---|---|---|
| 市场总览 | `/` | 房源总量、均价、面积、区域/户型/价格/装修等图表 |
| 房源明细 | `/houses` | 带筛选的分页列表，可点进详情 |
| 房源详情 | `/houses/detail/<id>` | 挂牌价、单价、四格指标、链家原站外链与内嵌预览 |
| 区域地图 | `/regions` | 北京区县分布与热力 |
| **智能预测** | `/pred` | 5 个模型可选，看交叉验证指标 + 预测过程 + 结果 |
| **模型评估** | `/model-evaluation` | 各模型 R² / MAE / 准确率 / 混淆矩阵 |
| **AI 助手** | `/ai-chat` | 流式对话，模型自己决定调用哪个数据工具；历史会话可回看 |
| **报告生成** | `/report` | 按模板与筛选条件现算，导出 HTML（可打印 PDF）与 Word |
| 数据管理 | `/data-center` | 采集适配器、触发采集、文件导入、版本回滚、数据源监控 |
| 领域配置 | `/domain` | 切换领域配置（house / medical） |

---

## 二、技术栈

| 层 | 技术 |
|---|---|
| 后端 | Python 3.10+ / Flask 3 / PyMySQL / numpy |
| 存储 | MySQL 8.0（`cases` 事实表 + 4 张辅助表）；对话历史另存 SQLite |
| 前端 | Vue 2 / Vue Router / ECharts / Element UI |
| 模型 | 纯 numpy 实现最小二乘、CART 回归树、随机森林、kNN、多项式朴素贝叶斯 |
| 智能 | 任意 OpenAI 兼容的 Chat Completions 接口，需要支持 function calling |
| 定时 | APScheduler（首个 HTTP 请求后挂载，默认每小时采集一次） |

> 没有用 scikit-learn：当前常见环境里 numpy 2.x 与旧 scipy 的 C ABI 不兼容，
> 自己实现这几个算法反而只有几十行，而且便于把"预测过程"直接画给用户看。

---

## 三、本地部署（零基础照着做）

以下步骤默认 **Windows + PowerShell**，macOS/Linux 把路径分隔符和激活命令换掉即可。
每条命令都给了"执行后应该看到什么"，对不上就查第六节的报错速查表。

### 第 0 步：装好四样东西，并确认版本

| 软件 | 版本要求 | 检查命令 | 应该看到 |
|---|---|---|---|
| Python | **3.10 ~ 3.12**（推荐 3.11） | `python --version` | `Python 3.11.x` |
| Node.js | **16 LTS 最稳**；17 及以上也能跑，见下方说明 | `node --version` | `v16.x` / `v20.x` / `v24.x` |
| MySQL | 8.0 | `mysql --version` | `mysql  Ver 8.0.x` |
| Git | 任意 | `git --version` | `git version 2.x` |

> **Node 17+ 必读**：本项目用的是 vue-cli 4（webpack 4），在 Node 17 及以上会报
> `error:0308010C:digital envelope routines::unsupported`。解决办法是启动前加一个环境变量：
>
> ```powershell
> $env:NODE_OPTIONS = "--openssl-legacy-provider"
> ```
>
> 本文档所有 npm 命令都默认你已经执行过这一行。

> **不要用 Anaconda 的 base 环境装依赖**。base 里通常已有一份 numpy/scipy/pandas，
> 版本互相打架时会报 `numpy.dtype size changed` 之类的错。第 2 步会建独立虚拟环境。

### 第 1 步：获取代码

```powershell
git clone https://github.com/Jing-Zhan/housing-data-visualization-py.git
cd housing-data-visualization-py
```

如果只要稳定版，切到 main：

```powershell
git checkout main
```

> 想自己改代码就用 `develop`（默认分支），功能都先合到那里。

### 第 2 步：装后端依赖（用独立虚拟环境）

```powershell
# 1) 建虚拟环境，会在当前目录生成 .venv 文件夹
python -m venv .venv

# 2) 激活它（命令行前面会出现 (.venv) 字样）
.\.venv\Scripts\Activate.ps1

# 3) 升级 pip 并安装依赖
python -m pip install --upgrade pip
pip install -r requirements.txt
```

执行完应该看到最后一行类似 `Successfully installed Flask-3.x ...`。

**如果第 2 步报"无法加载文件……因为在此系统上禁止运行脚本"**，执行一次：

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

**macOS / Linux 的激活命令**是 `source .venv/bin/activate`。

**国内网络慢**可以换镜像：

```powershell
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

### 第 3 步：建数据库和表

这一步最容易卡住，因为要区分**管理员账号**和**应用账号**。

#### 3.1 先用管理员账号建库、建表

打开 MySQL 命令行（或者 Navicat / DBeaver 之类的图形工具），用 **root** 登录：

```powershell
mysql -u root -p
```

然后**二选一**：

**方式 A（推荐，符合最小权限）**：直接执行建表脚本

```powershell
# 在仓库根目录、另开一个终端窗口执行（不用进 mysql 交互界面）
mysql -u root -p < backend\models\schema.sql
```

`backend/models/schema.sql` 会自动建库 `housinginfo` 并创建 5 张表。

**方式 B（省事）**：把 root 密码临时写进 `.env` 的 `DB_USER`/`DB_PASSWORD`，
跑 `python scripts/init_db.py`，跑完再改回应用账号。不推荐，容易忘。

#### 3.2 再建一个只能增删改查的应用账号

在 mysql 交互界面里执行（把里面的密码换成你自己的，**不要用中文**）：

```sql
CREATE USER IF NOT EXISTS 'housing_app'@'localhost' IDENTIFIED BY 'ChangeMe123!';
GRANT SELECT, INSERT, UPDATE, DELETE ON housinginfo.* TO 'housing_app'@'localhost';
FLUSH PRIVILEGES;
```

> **为什么要单独建账号**：应用只做增删改查，就不该有建表删库的权限。
> 这也是本项目对话历史没放进 MySQL 的原因——应用账号没有 `CREATE` 权限，
> 只好把历史存在本地 SQLite（见 `docs/15`）。
>
> 如果你图省事，把上面 `GRANT` 换成 `GRANT ALL PRIVILEGES ON housinginfo.* TO ...` 也能跑，
> 但那样应用就有删库能力了。

**如果后面连接时报 `Access denied for user 'housing_app'@'localhost'`**，
说明 MySQL 把 `127.0.0.1` 和 `localhost` 当成了不同来源，再补一条：

```sql
CREATE USER IF NOT EXISTS 'housing_app'@'127.0.0.1' IDENTIFIED BY 'ChangeMe123!';
GRANT SELECT, INSERT, UPDATE, DELETE ON housinginfo.* TO 'housing_app'@'127.0.0.1';
FLUSH PRIVILEGES;
```

**如果 MySQL 不在默认端口 3306**（比如你原来是 3307），记下实际端口，下一步要用。

### 第 4 步：写配置文件 `.env`

仓库里有个 `.env.example` 模板，复制成 `.env` 再改：

```powershell
copy .env.example .env
```

用记事本或 VS Code 打开 `.env`，按下面改。**前 5 行是连你自己的 MySQL，必须改**；
`DATA_SOURCE` 与 `DATA_READ_SOURCE` 也一起改掉，否则页面会读演示数据、看不到你导入的东西。

```dotenv
# ① 必须改：连你自己的 MySQL
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=housing_app
DB_PASSWORD=ChangeMe123!        # 换成你在 3.2 步设的密码
DB_NAME=housinginfo

# ② 必须改：让页面读真实数据库
DATA_SOURCE=crawler             # 采集源：crawler=链家  mock=演示数据  csv=离线文件
DATA_READ_SOURCE=db             # 读取源：db=读数据库（推荐）  mock=读演示缓存

# ③ 先别开定时采集，等全部装好再打开
SCHEDULER_ENABLED=false
SCHEDULER_INTERVAL=3600         # 打开后是 3600 秒（1 小时）一次
```

> `DATA_SOURCE` 和 `DATA_READ_SOURCE` 是**两个独立开关**：
> 前者决定数据从哪来，后者决定页面读哪里。只改前者的结果是"能采但页面看不到"。

> **`.env` 千万不要提交到 git**。它已经在 `.gitignore` 里，不要用 `git add -f` 强加。

改完立刻验证一下连不连得上：

```powershell
python -c "import pymysql; from backend.config import Config; print('OK' if pymysql.connect(**Config.DB_CONFIG) else '')"
```

看到 `OK` 就对了。

### 第 5 步：让数据库里有数据

刚建好的库是空的，页面会一片空白。三种方式任选一种：

**方式 A：导入仓库自带的样例（最快，10 条，不依赖网络）**

```powershell
python scripts/import_csv.py --file data/sample_house.csv
```

或者打开前端「数据管理」页 → 「文件导入 MySQL」→ 选 `data/sample_house.csv` → 确认导入。

**方式 B：真的去链家采集（推荐，能拿到实时数据）**

后端跑起来以后，打开前端「数据管理」页 → 点「触发采集并入库」。
命令行等价写法（注意用 `curl.exe`，PowerShell 里的 `curl` 是别名）：

```powershell
curl.exe -X POST http://127.0.0.1:5000/api/data/refresh
```

返回里会有 `inserted`、`updated`、`skipped` 三个数字。

> 采集遵守站点规则：单页间隔不少于 5 秒、轮换 User-Agent、只取列表页公开字段。
> 如果链家返回 403 或要求登录，程序会**明确报错并停止**，不会伪造数据。
> 此时退回方式 A 即可。

**历史成交数据不用导入**。`data/kaggle_beijing_2017.csv`（5000 条）已经在仓库里，
在「市场总览」顶部把数据集切到「2017 历史成交」就能看，它由后端直接读这个文件。

> 历史成交的 `weight` 是**成交价**、`time` 是**成交日期**，在线挂牌是**挂牌价**与**挂牌日期**，
> 口径不同。**不要**用 `import_csv.py` 把 `kaggle_beijing_2017.csv` 导进 `cases` 表——
> 那会把成交价混进挂牌样本，大屏的数字就失真了。系统已经拦住了这种导入（会返回 409）。

### 第 6 步：启动后端

```powershell
python -m flask --app backend.app run --host 127.0.0.1 --port 5000
```

看到这些就成功了：

```
 * Serving Flask app 'backend.app'
 * Running on http://127.0.0.1:5000
```

**这个窗口不要关**，关了后端就停了。新开一个终端做下一步。

验证一下（浏览器直接打开也行）：

```powershell
curl.exe http://127.0.0.1:5000/api/health
```

应该返回一段 JSON，里面 `"code": 200`、`"domain": "house"`。

> `python -m backend.app` 也能启动，区别是它会打开调试模式与热重载。
> 两种方式都会在**第一个请求进来时**挂上定时采集（`SCHEDULER_ENABLED=true` 时）。

### 第 7 步：启动前端

**新开一个终端**，进入 `frontend` 目录：

```powershell
cd frontend
$env:NODE_OPTIONS = "--openssl-legacy-provider"   # Node 17+ 必须有这一行
npm install
npm run serve
```

`npm install` 要装 1300 多个包，第一次通常 2~5 分钟。国内网络慢：

```powershell
npm install --registry=https://registry.npmmirror.com
```

装完看到这些就成功了：

```
  App running at:
  - Local:   http://127.0.0.1:8080/
```

### 第 8 步：打开页面

浏览器访问 <http://127.0.0.1:8080>。

前端开发服务器会把 `/api/...` 的请求代理到 `127.0.0.1:5000`（见 `frontend/vue.config.js`），
所以**后端必须先在 5000 端口跑着**，否则页面全是空白和 404。

### 第 9 步（可选）：配置 AI 模型

不配也能用其余全部功能，只是「AI 助手」页会显示"模型未配置"。

两种配法，任选一种：

**方式 A：在页面上填（推荐，配一次以后都记得）**

打开 <http://127.0.0.1:8080/ai-chat>，右侧「模型设置」填：

| 字段 | 填什么 |
|---|---|
| 接口地址 | `https://api.deepseek.com`（**不要**带 `/chat/completions`） |
| 模型名 | `deepseek-chat`、`deepseek-flash`、`gpt-4o-mini` 等，取决于你的服务商 |
| 超时（秒） | `100`。推理模型单轮十几秒，填太小会超时 |
| 密钥 | 你的 API Key |

点「保存配置」。密钥会加密存到 `instance/agent_config.json`（已被 gitignore），
页面只显示掩码 `sk-abc…1234`，刷新也还在。

**方式 B：写进 `.env`**

```dotenv
AGENT_BASE_URL=https://api.deepseek.com
AGENT_MODEL=deepseek-chat
AGENT_API_KEY=sk-你的密钥
AGENT_TIMEOUT=100
```

改完**必须重启后端**（`.env` 只在进程启动时读一次）。

常用服务商的取值：

| 服务商 | `AGENT_BASE_URL` | `AGENT_MODEL` |
|---|---|---|
| DeepSeek | `https://api.deepseek.com` | `deepseek-chat` / `deepseek-flash` |
| 通义千问 | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-plus` |
| OpenAI | `https://api.openai.com/v1` | `gpt-4o-mini` |
| 本地 Ollama | `http://127.0.0.1:11434/v1` | `qwen2.5:7b`（密钥随便填个占位） |

**只接受支持 function calling（`tools` / `tool_calls`）的模型**，否则模型不会去调数据工具。

验证：打开「AI 助手」，问一句「库里一共多少套房？」，应该看到
「正在连接模型…」→「模型思考中…」→ 文字逐字出现 → 展开工具调用记录。

---

## 四、验收清单

逐项打勾，全过就说明部署成功。

| # | 操作 | 应该看到 |
|---|---|---|
| 1 | `curl http://127.0.0.1:5000/api/health` | `code: 200`，`domain: house` |
| 2 | `curl http://127.0.0.1:5000/api/data/health` | `db: ok`，`cases_total` 大于 0 |
| 3 | 打开 <http://127.0.0.1:8080> | 大屏有数字和图表，不是骨架屏 |
| 4 | 打开「房源明细」 | 列表有数据，能翻页 |
| 5 | 打开「智能预测」 | 5 张模型卡片，能看到 R² / 准确率 |
| 6 | 在预测页点「开始预测」 | 出数值 + 散点图 + 面积曲线 + 系数贡献 |
| 7 | 切到「历史成交」数据集 | 样本量变成 5000，价格模型 R² 明显变好 |
| 8 | 打开「模型评估」 | 有混淆矩阵和逐类指标 |
| 9 | 打开「报告生成」→ 生成 | 显示真实数字，能打开 HTML / 下载 Word |
| 10 | 打开「数据管理」 | 看见采集适配器、数据源状态、版本列表 |
| 11 | 打开「AI 助手」问一句 | 有回答，且能展开工具调用记录（没配模型时是"未配置"，属正常） |
| 12 | 刷新「AI 助手」页 | 上次对话还在（历史已落库） |

命令行跑一遍单元测试：

```powershell
python -m pytest tests -q
```

期望 `49 passed`。测试不会连你的数据库、不会发网络请求、不会碰你的密钥。

---

## 五、日常使用

### 启动（每次开机后）

开两个终端：

```powershell
# 终端 1：后端
.\.venv\Scripts\Activate.ps1
python -m flask --app backend.app run --host 127.0.0.1 --port 5000

# 终端 2：前端
cd frontend
$env:NODE_OPTIONS = "--openssl-legacy-provider"
npm run serve
```

### 让数据自己更新

`.env` 里打开定时采集，重启后端：

```dotenv
SCHEDULER_ENABLED=true
SCHEDULER_INTERVAL=3600     # 秒。演示可以用 30，正式用 3600
```

行为：**第一个 HTTP 请求进来时**挂上调度器（打开页面即触发），立刻采一次，
之后每 `SCHEDULER_INTERVAL` 秒一次。下一次采集时间可以看
<http://127.0.0.1:5000/api/health> 里的 `scheduler.nextRunAt`。

### 数据管理页在做什么

| 区块 | 含义 |
|---|---|
| 查询房源总量 | **页面读取源**的条数。`DATA_READ_SOURCE=db` 时就是 `cases` 表条数 |
| MySQL 房源总量 | 直接 `COUNT(*) FROM cases`，与上面应一致 |
| 读取来源提示 | 明确写出数字是来自 MySQL 还是演示缓存 |
| 采集适配器 | 当前用哪个适配器，以及可选列表 |
| 数据源运行监控 | 上次采集时间、成功/失败、累计新增 |
| 数据版本与快照恢复 | 每次入库都会留一个整表快照，可以回滚到任一版本 |

> **重要**：`DATA_READ_SOURCE=mock` 时，页面读的是适配器生成的演示数据，
> 你导入再多文件列表条数也不会变。看到"导入了但列表没变"先查这个开关。

---

## 六、报错速查表

| 报错 / 现象 | 原因 | 解决 |
|---|---|---|
| `ModuleNotFoundError: No module named 'flask'` | 没激活虚拟环境 | 执行 `.\.venv\Scripts\Activate.ps1`，看到 `(.venv)` 再装 |
| `numpy.dtype size changed` / `_ARRAY_API not found` | 用了 Anaconda base，numpy 与 scipy/pandas 版本打架 | 按第 2 步建独立 venv，别在 base 里装 |
| `error:0308010C:digital envelope routines::unsupported` | Node 17+ 与 webpack 4 | `$env:NODE_OPTIONS = "--openssl-legacy-provider"` |
| `Access denied for user 'housing_app'@'localhost'` | 账号不存在 / 密码不对 / host 不匹配 | 回到 3.2 步建账号，必要时再建 `'housing_app'@'127.0.0.1'` |
| `Table 'housinginfo.cases' doesn't exist` | 没建表 | 用 root 执行 `mysql -u root -p < backend\models\schema.sql` |
| `CREATE command denied to user 'housing_app'` | 应用账号没有建表权限 | 这是**正确**的最小权限。用 root 跑 `schema.sql`，别用应用账号跑 `init_db.py` |
| `OSError: [WinError 10048] 通常每个套接字地址只允许使用一次` | 5000 端口被占 | 换个端口 `--port 5001`，同时改 `frontend/vue.config.js` 里的代理目标 |
| 前端页面全是空白 / 请求 404 | 后端没启动，或端口不是 5000 | 先起后端；端口不同就改 `frontend/vue.config.js` 的 `proxy.target` |
| 页面有数字但列表是空的 | `DATA_READ_SOURCE=mock` | 改成 `db` 并重启后端 |
| 导入文件成功但列表条数不变 | 同上 | 同上 |
| `模型尚未配置` | 没配 API Key | 第 9 步 |
| 对话报"对话已超时" | `AGENT_TIMEOUT` 太小（推理模型单轮十几秒） | `.env` 里调到 100 以上，或页面上改 |
| 模型不调用工具、只回文字 | 该模型不支持 function calling | 换模型 |
| 采集报 403 / 要求登录 | 链家反爬 | 降低频率、稍后重试；或改用样例 CSV / Kaggle 数据 |
| `npm install` 卡住 | 网络 | `--registry=https://registry.npmmirror.com` |
| 访问 `/pred` 返回 404 | 用 `curl` 直接请求，没带 `Accept: text/html` | 浏览器访问正常，忽略即可 |

---

## 七、配置项说明

| 变量 | 说明 | 默认 |
|---|---|---|
| `DOMAIN` | 领域配置名，对应 `backend/domain/profiles/*.yaml` | `house` |
| `DATA_SOURCE` | **采集源**：`mock` / `csv` / `crawler` / `api` | `mock` |
| `DATA_READ_SOURCE` | **读取源**：`mock`（演示缓存）/ `db`（读数据库，空库回退） | `mock` |
| `MOCK_ROWS` | 演示数据条数 | `300` |
| `CSV_PATH` | `DATA_SOURCE=csv` 时的数据文件 | 空 |
| `CRAWLER_CITY` / `_PAGES` / `_LIMIT` / `_INTERVAL` | 链家采集：城市 / 页数 / 条数 / 页间隔秒 | `bj` / `1` / `30` / `5` |
| `SCHEDULER_ENABLED` / `SCHEDULER_INTERVAL` | 定时采集开关与间隔（秒） | `false` / `30` |
| `DB_HOST` / `DB_PORT` / `DB_USER` / `DB_PASSWORD` / `DB_NAME` | MySQL 连接 | `127.0.0.1` / `3306` / `root` / 空 / `housinginfo` |
| `AGENT_BASE_URL` / `AGENT_MODEL` / `AGENT_API_KEY` | 模型接口、模型名、密钥 | 空 |
| `AGENT_TIMEOUT` | 一轮问答总预算（秒） | `60` |
| `AGENT_USE_STORED_CONFIG` | 是否读取页面保存的配置 | `true` |
| `CHAT_DB_PATH` | 对话历史 SQLite 路径 | `instance/chat_history.sqlite3` |
| `FLASK_SECRET_KEY` | Flask 会话密钥 | `dev-only-secret` |

> **采集源和读取源是两个独立开关**：`DATA_SOURCE` 决定数据从哪来，
> `DATA_READ_SOURCE` 决定页面读哪里。`DATA_SOURCE=mock` 时点「触发采集」会被拒绝（409），
> 因为演示数据不该污染真实库。

**配置优先级**：前端「模型设置」保存的值 > `.env` > 代码默认值。
在页面上点「回落到 .env」可以清掉页面保存的那份。

---

## 八、目录结构

```text
housing-data-visualization-py/
├─ backend/
│  ├─ app.py                  # 应用入口：create_app + 蓝图注册 + 采集挂载
│  ├─ config.py               # 配置读取（全部来自 .env）
│  ├─ runtime.py              # 领域配置、数据源适配器与快照缓存
│  ├─ domain/                 # 领域配置层（house.yaml / medical.yaml）
│  ├─ adapters/               # 数据源：mock / csv / crawler / openapi
│  ├─ blueprints/             # 接口层：dashboard / data / ai / predict / report / domain
│  ├─ services/               # 指标、图表、采集落库、定时调度
│  ├─ repo/                   # 仓储层：cases、版本、数据源、对话历史
│  ├─ ml/                     # 模型预测：特征、估计器、注册表、编排
│  ├─ agent/                  # AI 对话：工具循环、工具注册、配置存取
│  ├─ report/                 # 报告：数据块与 HTML/DOCX 渲染
│  ├─ models/schema.sql       # MySQL 建表脚本
│  └─ legacy/                 # 原医疗系统实现（仅作对照，不参与运行）
├─ frontend/src/
│  ├─ views/                  # 各页面
│  ├─ components/             # 图表、AgentConfig、房源卡片等
│  ├─ api/                    # 接口封装
│  └─ utils/                  # markdown 渲染、地图、筛选
├─ data/                      # 样例数据与历史成交样本
├─ docs/                      # 需求、接口、评审与实现说明（01~15）
├─ scripts/                   # 建库、导入、采集、数据集构建脚本
├─ tests/                     # 单元测试（49 条）
├─ instance/                  # 运行产物：对话历史、模型配置、本机密钥（全部 gitignore）
└─ .env.example               # 配置模板
```

---

## 九、13 个字段槽位

数据库沿用原医疗系统的通用槽位，二手房语义如下：

| 槽位 | 原医疗含义 | 二手房含义 | 清洗规则 |
|---|---|---|---|
| `type` | 疾病类型 | 户型 | 如 `2室1厅` |
| `gender` | 性别 | 装修 | 精装 / 简装 / 毛坯 |
| `age` | 年龄 | 房龄 | 整数年 |
| `time` | 就诊时间 | 挂牌日期 | 统一 `MM.DD`，**不含年份** |
| `content` | 病情描述 | 标题与描述 | 历史成交样本为空 |
| `docName` | 医生 | 经纪人 | 列表页通常不提供 |
| `docHospital` | 医院 | 小区 | 取自 positionInfo 第一段 |
| `department` | 科室 | 区域 | 在线采集只到**商圈**，历史样本是**区县** |
| `detailUrl` | 详情链接 | 房源链接 | 唯一键，用于去重 |
| `height` | 身高 | 建筑面积 | 平方米数值 |
| `weight` | 体重 | 挂牌总价 | 万元数值 |
| `illDuration` | 病程 | 楼层 | 如 `中楼层/共18层` |
| `allergy` | 过敏史 | 朝向与权属 | 如 `南北 · 满五` |

> `time` 没有年份，所以"最近三个月""今年成交"这类依赖年份的问题系统答不了，这是数据本身的性质。

---

## 十、主要接口

| 接口 | 方法 | 说明 |
|---|---|---|
| `/api/health` | GET | 版本、领域、数据源、定时采集状态 |
| `/api/dashboard/overview` | GET | 大屏一次性取全部指标与图表 |
| `/api/dashboard/snapshot` | GET | 明细快照，带 ETag，`?dataset=historical` 切历史成交 |
| `/api/data/cases` | GET | 分页 + 区域/户型/装修/日期筛选 |
| `/api/data/import` | POST | 上传 CSV / Excel 导入 |
| `/api/data/refresh` | POST | 手动触发采集入库 |
| `/api/data/versions` | GET | 数据版本列表 |
| `/api/data/versions/<id>/restore` | POST | 回滚到指定版本 |
| `/api/ai/models` | GET | 模型清单 + 交叉验证指标，`?dataset=online\|history` |
| `/api/ai/predict` | POST | `{dataset, modelId, inputs}`，返回结果 + 过程 + 指标 |
| `/api/ai/model` | GET | 模型评估页用的汇总 |
| `/api/ai/chat` | POST | 阻塞式对话 |
| `/api/ai/chat/stream` | POST | **流式对话（SSE）** |
| `/api/ai/sessions` | GET | 历史会话列表（落 SQLite） |
| `/api/ai/config` | GET/PUT/DELETE | 模型配置，只回显掩码 |
| `/api/reports/generate` | POST | 生成报告，返回 HTML / DOCX 下载地址 |

完整字段与事件定义见 `docs/06-前后端接口清单.md`。

---

## 十一、分支与提交规范

| 分支 | 用途 | 规则 |
|---|---|---|
| `main` | 可演示、可交付的稳定版本 | 只接受来自 `develop` 的合并，不直接提交 |
| `develop` | 集成分支 | 功能分支合并到这里，保持可运行 |
| `feature/<模块>-<简述>` | 单人功能开发 | 从 `develop` 切出，完成后提 PR |
| `fix/<简述>` | 缺陷修复 | 从 `main` 或 `develop` 切出 |

约定：

1. 提交信息用 `feat: / fix: / docs: / refactor: / test: / chore:` 前缀。
2. 合并前本地跑 `python -m pytest tests -q`，全绿再提 PR。
3. **`.env`、`instance/`、任何密钥都不许提交**。提交前自查：

```powershell
git grep -nE 'sk-[A-Za-z0-9]{20,}' -- ':!frontend/node_modules' ':!instance'
git ls-files | Select-String -Pattern '(^|/)\.env$|instance/|\.key$'
```

两条都应该没有输出。

---

## 十二、文档索引

| 文档 | 说明 |
|---|---|
| `docs/01-需求规格说明书.md` | 需求规格说明书 V1.0 |
| `docs/02-UML/` | 用例图、类图、时序图、状态图、部署图 |
| `docs/03-项目分工报告.docx` | 六人分工与需求覆盖对照 |
| `docs/06-前后端接口清单.md` | 接口约定、页面映射、SSE 事件、联调步骤 |
| `docs/07-项目进度与遗留需求.md` | 需求完成度与优先级（早期版本） |
| `docs/09-数据读取来源决策.md` | mock 与读库的取舍 |
| `docs/12-数据采集与入库交接说明.md` | 真实数据来源、字段语义、许可 |
| `docs/13-真实数据接入交接清单.md` | 真实数据联调结论与验收清单 |
| **`docs/14-模型预测与报告实现说明.md`** | 预测方案论证、实测指标、报告与一致性核对 |
| **`docs/15-模型配置与对话历史.md`** | 对话落盘、模型配置、密钥隔离与"前端加密"的边界 |

---

## 十三、数据来源与许可

- 链家二手房：<https://bj.lianjia.com/ershoufang/>
- Kaggle 北京历史成交：<https://www.kaggle.com/datasets/ruiqurm/lianjia>（CC BY-NC-SA 4.0）
- 北京历史成交月度数据：`data/beijing_public_transactions_monthly.json`

采集遵守站点规则：单页间隔不少于 5 秒、轮换 User-Agent、仅采集列表页公开字段，
不采集联系方式等个人信息。站点返回验证码或 403 时程序会停止并报错，不生成伪记录。

仅用于课程教学与学习，数据版权归原平台所有。
