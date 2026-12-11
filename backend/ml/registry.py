"""可预测的模型清单。

"预测哪些维度"不是随意定的，而是从真实落库字段里挑出来的：
``height``（面积）与 ``weight``（总价）覆盖率接近 100%，``type``（户型）100%，
``gender``（装修）/``illDuration``（楼层）/``allergy``（朝向）覆盖六到八成；
``time``（挂牌日期）全部是同一天且没有年份，不能用来做时间序列。
所以能预测的只有两类目标：**总价** 与 **户型/价格档位**。

另外两份数据的可行性差别很大：历史成交 5,000 条带 13 个区县，价格模型 5 折
交叉验证 R² 能到 0.74；在线采集目前只有几十条、区域只到商圈，价格基本只能靠面积。
两个数据集都保留，让指标自己说话，而不是拿一份数据的结果去描述另一份。
"""

from __future__ import annotations

from typing import Any, Dict, List

from backend.ml.estimators import (
    CharNaiveBayes,
    DecisionTreeRegressor,
    KNeighborsClassifier,
    LinearRegressor,
    RandomForestRegressor,
)

TABULAR_INPUTS: List[Dict[str, Any]] = [
    {"key": "area", "label": "建筑面积", "type": "number", "unit": "㎡", "min": 5, "max": 1000, "step": 0.5, "default": 89},
    {"key": "rooms", "label": "卧室数", "type": "select", "unit": "间", "default": 2,
     "options": [{"value": 1, "label": "1 室"}, {"value": 2, "label": "2 室"}, {"value": 3, "label": "3 室"},
                 {"value": 4, "label": "4 室"}, {"value": 5, "label": "5 室"}]},
    {"key": "halls", "label": "客厅数", "type": "select", "unit": "间", "default": 1,
     "options": [{"value": 0, "label": "0 厅"}, {"value": 1, "label": "1 厅"}, {"value": 2, "label": "2 厅"}]},
    {"key": "gender", "label": "装修", "type": "select", "default": "精装",
     "options": [{"value": "精装", "label": "精装"}, {"value": "简装", "label": "简装"},
                 {"value": "毛坯", "label": "毛坯"}, {"value": "", "label": "未知"}]},
    {"key": "illDuration", "label": "楼层位置", "type": "select", "default": "中楼层",
     "options": [{"value": "低楼层", "label": "低楼层"}, {"value": "中楼层", "label": "中楼层"},
                 {"value": "高楼层", "label": "高楼层"}]},
    {"key": "allergy", "label": "朝向", "type": "select", "default": "南北",
     "options": [{"value": "南北", "label": "南北"}, {"value": "南", "label": "南"}, {"value": "北", "label": "北"},
                 {"value": "东", "label": "东"}, {"value": "西", "label": "西"}]},
    {"key": "age", "label": "房龄", "type": "number", "unit": "年", "min": 0, "max": 100, "step": 1, "default": 10},
]

TEXT_INPUTS: List[Dict[str, Any]] = [
    {"key": "content", "label": "房源标题与描述", "type": "textarea", "default": "",
     "placeholder": "例如：新通国际花园 2室1厅 西南 精装 近地铁"},
]

MODELS: List[Dict[str, Any]] = [
    {
        "id": "price-linear",
        "name": "线性回归 · 总价预测",
        "task": "regression",
        "target": "weight",
        "unit": "万元",
        "features": "tabular",
        "description": "最小二乘拟合「总价 = 截距 + Σ 系数 × 特征」，系数可以直接读成每项特征值多少钱。",
        "build": LinearRegressor,
    },
    {
        "id": "price-tree",
        "name": "决策树回归 · 总价预测",
        "task": "regression",
        "target": "weight",
        "unit": "万元",
        "features": "tabular",
        "description": "按特征递归切分样本，叶子节点的均价就是预测值，每条规则都能读。",
        "build": lambda: DecisionTreeRegressor(max_depth=4, min_samples_leaf=5),
    },
    {
        "id": "price-forest",
        "name": "随机森林 · 总价预测",
        "task": "regression",
        "target": "weight",
        "unit": "万元",
        "features": "tabular",
        "description": "25 棵自助采样的决策树取平均，比单棵树稳，代价是规则不再可读。",
        "build": lambda: RandomForestRegressor(n_estimators=20, max_depth=5, min_samples_leaf=5),
    },
    {
        "id": "band-knn",
        "name": "kNN 分类 · 价格档位",
        "task": "classification",
        "target": "band",
        "unit": "",
        "features": "tabular",
        "description": "在标准化特征空间里找最近的 5 套房源，按距离加权投票得出价格档位。",
        "build": lambda: KNeighborsClassifier(k=5),
    },
    {
        "id": "layout-nb",
        "name": "朴素贝叶斯 · 户型识别",
        "task": "classification",
        "target": "layout",
        "unit": "",
        "features": "text",
        "description": "字符 1-2 元组 + 多项式朴素贝叶斯，从标题描述判断几室几厅。",
        "requires": "content",
        "build": CharNaiveBayes,
    },
]

MODEL_INDEX = {model["id"]: model for model in MODELS}

#: 交叉验证折数。在线数据只有几十条，折数再多每折样本就太少。
FOLDS = 5

#: 可选训练数据：键 → 人类可读说明
DATASETS = {
    "online": "在线采集落库（与数据管理页、大屏同一个快照）",
    "history": "历史成交样本 2017（与历史趋势图同一份文件）",
}
