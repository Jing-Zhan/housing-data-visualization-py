# 房源数据说明

本目录保存数据适配器的样例、真实历史数据和当前房源快照。采集与导入统一使用
`house.yaml` 中定义的 13 个槽位。

## 字段映射

| 槽位 | 二手房含义 | 清洗规则 |
|---|---|---|
| `type` | 户型 | 例如 `2室1厅`，必填 |
| `gender` | 装修 | 精装、简装、毛坯等 |
| `age` | 房龄 | 整数年；建造年份会换算为房龄 |
| `time` | 挂牌日期 | 统一为 `MM.DD` |
| `content` | 标题与描述 | 当前房源使用真实标题；历史成交数据无原始描述，留空 |
| `docName` | 经纪人 | 列表页通常不提供，可为空 |
| `docHospital` | 小区 | 当前房源从列表页提取；历史数据只有小区 ID，留空 |
| `department` | 区域 | 区县名称 |
| `detailUrl` | 详情链接 | 唯一键，必填 |
| `height` | 建筑面积 | 统一为平方米数值 |
| `weight` | 挂牌总价 | 统一为万元数值 |
| `illDuration` | 楼层 | 例如 `中楼层/共18层` |
| `allergy` | 朝向与权属 | 例如 `南北 · 满五唯一` |

## CSV / Excel 导入

文件至少包含 `type`、`department`、`detailUrl` 三列，其他槽位可以留空；
列名必须使用上表英文槽位名。空字符串、`NULL`、`nan` 会统一转为空值。

```powershell
python scripts/import_csv.py --file data/sample_house.csv
```

导入时按 `detailUrl` 去重。第一次写入计入新增，重复导入计入跳过，
缺少必填字段或数值越界的行计入异常。

## 链家列表页采集

默认采集北京链家入口页，30 条为止。入口页不需要登录，普通第二页和分区页当前需要登录，
本项目首版不使用个人登录态：

```powershell
python scripts/collect_lianjia.py --city bj --pages 1 --limit 30
```

常用参数：

- `--city`：`bj` 或 `sh`，默认 `bj`。
- `--district`：可选区域拼音；分区页需要登录。
- `--pages`：每个区域翻页数。
- `--limit`：最多保留条数。
- `--interval`：分页间隔，最低 5 秒。
- `--output`：输出 CSV，默认 `data/current_beijing_snapshot.csv`。

采集结果只包含列表页公开字段，不采集经纪人电话、身份证等个人信息。
列表页没有原始挂牌日期时，`time` 使用本次采集日期，并在 `.meta.json` 中注明。
若站点返回验证码、403 或页面结构变化，程序会停止并给出错误，不会生成伪记录。

## Kaggle 北京历史数据

下载源数据后，用转换脚本生成首版 5000 条基础数据：

```powershell
python scripts/build_kaggle_dataset.py --input data/raw/lianjia.zip --output data/kaggle_beijing_2017.csv --limit 5000
```

脚本只映射真实字段：

- 成交日期映射为 `time`，业务含义仍是成交日期，不是挂牌日期。
- 成交总价映射为 `weight`，单位万元，不是挂牌总价。
- 建成年代计算房龄。
- 区域编码映射为北京区县。
- 未生成 `content`、`docName`、`docHospital`，缺失就留空。

输出旁的 `.meta.json` 记录来源、许可、记录性质、字段语义和 SHA-256。
不要把历史成交数据描述成当前挂牌数据。

当前生成文件：

| 文件 | 用途 |
|---|---|
| `kaggle_beijing_2017.csv` | 5000 条北京历史成交数据，作为首版基础数据 |
| `kaggle_beijing_2017.meta.json` | 历史数据来源、许可、字段语义和校验值 |
| `current_beijing_snapshot.csv` | 不登录采集的北京当前房源快照，约 30 条 |
| `current_beijing_snapshot.meta.json` | 当前快照的采集时间、城市和字段语义 |

历史成交 CSV 中 `content`、`docName`、`docHospital` 为空，字段完整率约
`76.9%`，低于系统 `90%` 提示线。这是真实数据缺失导致的预期结果，不应通过
生成标题、小区名或经纪人消除提示。

当前快照只用于验证采集、去重和版本新增，不应直接混入历史成交主表；
否则大屏会把成交日期、成交总价和挂牌日期、挂牌总价混在一起。

## 离线自检

以下命令使用内置假 HTML 和脏 CSV 验证解析、单位、日期与错误行提示，
不需要数据库或外网：

```powershell
python scripts/verify_adapter_module.py
```

没有外网时仍可使用 `data/sample_house.csv` 或 `DATA_SOURCE=mock` 演示。


## 市场追踪数据口径

`kaggle_beijing_monthly.json` 汇总 Kaggle 原始北京成交样本的 2011–2017 年完整年份。以详情 URL 去重，面积保留 10–1000 ㎡、总价保留 10–10000 万元，按月展示样本套数和成交单价中位数。详情模式仍使用独立的 2017 年 5,000 条样本。派生统计沿用原数据 CC BY-NC-SA 4.0，来源为 Ruiqurm 的 [Housing price in Beijing](https://www.kaggle.com/datasets/ruiqurm/lianjia)。

```powershell
python scripts/build_market_trend.py data/raw/lianjia.zip
```

在线追踪以成功采集入库的最早版本作为首次发现时间，按日或月累计。首批包含采集开始前已经挂牌的房源；后来出现的记录也只能确认本站何时首次发现。在线列表的样本单价按当前已采集的挂牌记录计算，和历史成交单价采用独立视图。


在线总览的采集月份来自首次成功采集的年月。只有一个采集月份时，总览省略月份筛选，市场追踪展示实际观察时段和套数。装修和房龄未公开的记录归为“未披露”。顶部分别展示浏览器检查时间、最近成功采集时间及快照生成时间。
