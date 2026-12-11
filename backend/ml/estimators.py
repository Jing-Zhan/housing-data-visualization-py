"""纯 numpy/标准库实现的估计器。

项目环境里 scikit-learn 装不上（numpy 2.x 与旧 scipy 的 ABI 不兼容），
而这里要用的算法本身只有几十行，所以直接实现，顺带让"预测过程"可解释：
线性模型的系数直接就是"每㎡多少钱"，树模型能画出分段边界。
"""

from __future__ import annotations

from collections import Counter
from math import log, sqrt
from typing import Any, Dict, List, Sequence

import numpy as np


class LinearRegressor:
    """最小二乘线性回归。系数保持原单位，便于直接解释。"""

    def fit(self, X: np.ndarray, y: np.ndarray) -> "LinearRegressor":
        design = np.column_stack([np.ones(len(X)), np.asarray(X, dtype=float)])
        solution, *_ = np.linalg.lstsq(design, np.asarray(y, dtype=float), rcond=None)
        self.intercept_ = float(solution[0])
        self.coef_ = [float(value) for value in solution[1:]]
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.intercept_ + X @ np.asarray(self.coef_)


class DecisionTreeRegressor:
    """CART 回归树：每次选使左右子集平方误差下降最多的切分点。"""

    def __init__(self, max_depth: int = 4, min_samples_leaf: int = 3) -> None:
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf

    def fit(self, X: np.ndarray, y: np.ndarray) -> "DecisionTreeRegressor":
        self.tree_ = self._build(np.asarray(X, dtype=float), np.asarray(y, dtype=float), 0)
        return self

    def _build(self, X: np.ndarray, y: np.ndarray, depth: int) -> Dict[str, Any]:
        node = {"value": float(y.mean()), "samples": int(len(y))}
        if depth >= self.max_depth or len(y) < 2 * self.min_samples_leaf:
            return node
        best = self._best_split(X, y)
        if best is None:
            return node
        feature, threshold = best
        mask = X[:, feature] <= threshold
        node.update({
            "feature": feature,
            "threshold": threshold,
            "left": self._build(X[mask], y[mask], depth + 1),
            "right": self._build(X[~mask], y[~mask], depth + 1),
        })
        return node

    def _best_split(self, X: np.ndarray, y: np.ndarray):
        """对每个特征排序后一次算出所有切分点的 SSE，取下降最多的一处。

        逐点重算左右子集会因为 5,000 行样本退化成 O(n²)；用前缀和把每个特征
        压到 O(n log n)（排序主导），整套交叉验证才能在一秒内跑完。
        """
        count = len(y)
        parent = float((y * y).sum()) - float(y.sum()) ** 2 / count
        best_gain, best = 0.0, None
        lowest, highest = self.min_samples_leaf - 1, count - self.min_samples_leaf
        for feature in range(X.shape[1]):
            order = np.argsort(X[:, feature], kind="stable")
            values, target = X[order, feature], y[order]
            positions = np.arange(lowest, highest)
            if not len(positions):
                continue
            positions = positions[values[positions] < values[positions + 1]]
            if not len(positions):
                continue
            left_sum = np.cumsum(target)[positions]
            left_square = np.cumsum(target * target)[positions]
            left_count = positions + 1
            right_sum, right_square = target.sum() - left_sum, (target * target).sum() - left_square
            sse = (left_square - left_sum**2 / left_count) + (
                right_square - right_sum**2 / (count - left_count)
            )
            winner = int(np.argmin(sse))
            gain = parent - float(sse[winner])
            if gain > best_gain:
                split = positions[winner]
                best_gain = gain
                best = (feature, float((values[split] + values[split + 1]) / 2))
        return best

    def predict(self, X: np.ndarray) -> np.ndarray:
        return np.array([self._walk(node, row) for node, row in zip([self.tree_] * len(X), X)])

    def _walk(self, node: Dict[str, Any], row: np.ndarray) -> float:
        while "feature" in node:
            node = node["left"] if row[node["feature"]] <= node["threshold"] else node["right"]
        return node["value"]

    def rules(self, names: Sequence[str]) -> List[Dict[str, Any]]:
        """把树展开成 ``如果 … 则 均价 X 万`` 的规则列表，供前端展示。"""
        leaves: List[Dict[str, Any]] = []
        self._collect(self.tree_, names, [], leaves)
        return leaves

    def _collect(self, node: Dict[str, Any], names: Sequence[str], path: List[str], out: List[Dict[str, Any]]) -> None:
        if "feature" not in node:
            out.append({
                "rule": " 且 ".join(path) or "全部样本",
                "value": round(node["value"], 1),
                "samples": node["samples"],
            })
            return
        feature = names[node["feature"]]
        self._collect(node["left"], names, [*path, f"{feature} ≤ {node['threshold']:.1f}"], out)
        self._collect(node["right"], names, [*path, f"{feature} > {node['threshold']:.1f}"], out)


class RandomForestRegressor:
    """自助采样 + 多棵回归树取平均，降低单棵树的方差。"""

    def __init__(self, n_estimators: int = 25, max_depth: int = 5, min_samples_leaf: int = 3, seed: int = 42) -> None:
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self.seed = seed

    def fit(self, X: np.ndarray, y: np.ndarray) -> "RandomForestRegressor":
        X, y = np.asarray(X, dtype=float), np.asarray(y, dtype=float)
        rng = np.random.default_rng(self.seed)
        self.trees_ = []
        for _ in range(self.n_estimators):
            index = rng.integers(0, len(X), len(X))
            self.trees_.append(DecisionTreeRegressor(self.max_depth, self.min_samples_leaf).fit(X[index], y[index]))
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        return np.mean([tree.predict(X) for tree in self.trees_], axis=0)


class KNeighborsClassifier:
    """标准化后的欧氏距离 k 近邻，距离加权投票。"""

    def __init__(self, k: int = 5) -> None:
        self.k = k

    def fit(self, X: np.ndarray, labels: Sequence[str]) -> "KNeighborsClassifier":
        self.X = np.asarray(X, dtype=float)
        self.mean = self.X.mean(axis=0)
        self.std = np.where(self.X.std(axis=0) == 0, 1.0, self.X.std(axis=0))
        self.Z = (self.X - self.mean) / self.std
        self.labels = list(labels)
        self.classes_ = sorted(set(labels))
        return self

    def neighbours(self, row: Sequence[float]) -> List[tuple]:
        z = (np.asarray(row, dtype=float) - self.mean) / self.std
        distance = np.sqrt(((self.Z - z) ** 2).sum(axis=1))
        order = np.argsort(distance)[: self.k]
        return [(self.labels[i], float(distance[i])) for i in order]

    def predict_proba(self, row: Sequence[float]) -> Dict[str, float]:
        votes = Counter()
        for label, distance in self.neighbours(row):
            votes[label] += 1.0 / (distance + 1e-6)
        total = sum(votes.values())
        return {name: votes.get(name, 0.0) / total for name in self.classes_}


class CharNaiveBayes:
    """字符 n-gram + 多项式朴素贝叶斯，用于中文短文本分类。

    中文标题不需要分词器：字符 1-2 元组在几十条样本上比词粒度更稳，
    也不用引入 jieba 这类额外依赖。
    """

    def __init__(self, ngram: int = 2, alpha: float = 1.0) -> None:
        self.ngram = ngram
        self.alpha = alpha

    def _grams(self, text: str) -> List[str]:
        text = "".join(str(text).split())
        grams = [text[i : i + self.ngram] for i in range(max(0, len(text) - self.ngram + 1))] if len(text) >= self.ngram else []
        return grams or ([text] if text else [])

    def fit(self, texts: Sequence[str], labels: Sequence[str]) -> "CharNaiveBayes":
        self.classes_ = sorted(set(labels))
        self.counts = {label: Counter() for label in self.classes_}
        self.totals = Counter()
        self.docs = Counter(labels)
        for text, label in zip(texts, labels):
            grams = self._grams(text)
            self.counts[label].update(grams)
            self.totals[label] += len(grams)
        self.vocabulary = set()
        for counter in self.counts.values():
            self.vocabulary.update(counter)
        return self

    def predict_proba(self, text: str) -> Dict[str, float]:
        size = max(1, len(self.vocabulary))
        documents = sum(self.docs.values())
        scores = {}
        for label, counter in self.counts.items():
            denominator = self.totals[label] + self.alpha * size
            score = log(self.docs[label] / documents)
            for gram in self._grams(text):
                score += log((counter.get(gram, 0) + self.alpha) / denominator)
            scores[label] = score
        peak = max(scores.values())
        weights = {label: np.exp(value - peak) for label, value in scores.items()}
        total = sum(weights.values())
        return {label: float(weight / total) for label, weight in weights.items()}

    def evidence(self, text: str) -> List[Dict[str, Any]]:
        """哪些字符片段把结果推向了某一类——朴素贝叶斯里唯一可解释的部分。"""
        size = max(1, len(self.vocabulary))
        weight: Dict[str, float] = {}
        for label, counter in self.counts.items():
            denominator = self.totals[label] + self.alpha * size
            for gram in set(self._grams(text)):
                weight[gram] = weight.get(gram, 0.0) + counter.get(gram, 0) / denominator
        top = sorted(weight.items(), key=lambda item: -item[1])[:8]
        return [{"gram": gram, "weight": round(value * 1000, 3)} for gram, value in top]


def regression_metrics(predicted: np.ndarray, actual: np.ndarray) -> Dict[str, float]:
    residual = np.asarray(actual) - np.asarray(predicted)
    sse = float((residual**2).sum())
    sst = float(((actual - np.mean(actual)) ** 2).sum())
    return {
        "r2": round(1 - sse / sst, 4) if sst else 0.0,
        "mae": round(float(np.abs(residual).mean()), 2),
        "rmse": round(sqrt(sse / len(residual)), 2),
    }


def classification_metrics(labels: Sequence[str], predicted: Sequence[str], classes: Sequence[str]) -> Dict[str, Any]:
    """加权 F1 + 宏平均 F1 + 混淆矩阵。"""
    matrix = [[0] * len(classes) for _ in classes]
    index = {name: i for i, name in enumerate(classes)}
    for truth, guess in zip(labels, predicted):
        matrix[index[truth]][index[guess]] += 1
    accuracy = sum(matrix[i][i] for i in range(len(classes))) / max(1, len(labels))
    per_class, macro = [], []
    for i, name in enumerate(classes):
        true_positive = matrix[i][i]
        precision = true_positive / max(1, sum(row[i] for row in matrix))
        recall = true_positive / max(1, sum(matrix[i]))
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        macro.append(f1)
        per_class.append({
            "label": name,
            "precision": round(precision, 3),
            "recall": round(recall, 3),
            "f1": round(f1, 3),
            "support": sum(matrix[i]),
        })
    return {
        "accuracy": round(accuracy, 4),
        "f1": round(float(np.mean(macro)), 4),
        "labels": list(classes),
        "confusionMatrix": matrix,
        "perClass": per_class,
    }
