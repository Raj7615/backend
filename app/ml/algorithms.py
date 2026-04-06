from __future__ import annotations

import math
from dataclasses import dataclass


def _safe_exp(value: float) -> float:
    return math.exp(max(-60.0, min(60.0, value)))


@dataclass
class FeatureScaler:
    means: list[float]
    stds: list[float]

    @classmethod
    def fit(cls, rows: list[list[float]]) -> "FeatureScaler":
        if not rows:
            raise ValueError("Cannot fit scaler without rows")
        column_count = len(rows[0])
        means: list[float] = []
        stds: list[float] = []
        for index in range(column_count):
            column = [row[index] for row in rows]
            mean = sum(column) / len(column)
            variance = sum((value - mean) ** 2 for value in column) / len(column)
            means.append(mean)
            stds.append(math.sqrt(variance) or 1.0)
        return cls(means=means, stds=stds)

    def transform_row(self, row: list[float]) -> list[float]:
        return [
            (value - mean) / std
            for value, mean, std in zip(row, self.means, self.stds, strict=True)
        ]

    def transform(self, rows: list[list[float]]) -> list[list[float]]:
        return [self.transform_row(row) for row in rows]

    def to_dict(self) -> dict:
        return {"means": self.means, "stds": self.stds}

    @classmethod
    def from_dict(cls, payload: dict) -> "FeatureScaler":
        return cls(
            means=[float(value) for value in payload["means"]],
            stds=[max(float(value), 1e-9) for value in payload["stds"]],
        )


@dataclass
class LinearRegressor:
    feature_names: list[str]
    scaler: FeatureScaler
    weights: list[float]
    bias: float
    target_min: float | None = None
    target_max: float | None = None

    @classmethod
    def fit(
        cls,
        feature_names: list[str],
        rows: list[list[float]],
        targets: list[float],
        *,
        epochs: int = 450,
        learning_rate: float = 0.03,
        l2: float = 0.0005,
        target_min: float | None = None,
        target_max: float | None = None,
    ) -> "LinearRegressor":
        if not rows or not targets:
            raise ValueError("Cannot fit regressor without data")

        scaler = FeatureScaler.fit(rows)
        normalized_rows = scaler.transform(rows)
        weights = [0.0 for _ in feature_names]
        bias = 0.0
        row_count = len(normalized_rows)

        for _ in range(epochs):
            grad_w = [0.0 for _ in weights]
            grad_b = 0.0

            for row, target in zip(normalized_rows, targets, strict=True):
                prediction = sum(weight * value for weight, value in zip(weights, row, strict=True)) + bias
                error = prediction - target
                for index, value in enumerate(row):
                    grad_w[index] += error * value
                grad_b += error

            scale = 2.0 / row_count
            for index in range(len(weights)):
                grad = scale * grad_w[index] + (l2 * weights[index])
                weights[index] -= learning_rate * grad
            bias -= learning_rate * (scale * grad_b)

        return cls(
            feature_names=list(feature_names),
            scaler=scaler,
            weights=weights,
            bias=bias,
            target_min=target_min,
            target_max=target_max,
        )

    def predict_row(self, row: list[float]) -> float:
        normalized = self.scaler.transform_row(row)
        prediction = sum(weight * value for weight, value in zip(self.weights, normalized, strict=True)) + self.bias
        if self.target_min is not None:
            prediction = max(self.target_min, prediction)
        if self.target_max is not None:
            prediction = min(self.target_max, prediction)
        return prediction

    def to_dict(self) -> dict:
        return {
            "feature_names": self.feature_names,
            "scaler": self.scaler.to_dict(),
            "weights": self.weights,
            "bias": self.bias,
            "target_min": self.target_min,
            "target_max": self.target_max,
        }

    @classmethod
    def from_dict(cls, payload: dict) -> "LinearRegressor":
        return cls(
            feature_names=list(payload["feature_names"]),
            scaler=FeatureScaler.from_dict(payload["scaler"]),
            weights=[float(value) for value in payload["weights"]],
            bias=float(payload["bias"]),
            target_min=payload.get("target_min"),
            target_max=payload.get("target_max"),
        )


@dataclass
class GaussianNaiveBayesClassifier:
    feature_names: list[str]
    labels: list[str]
    priors: dict[str, float]
    means: dict[str, list[float]]
    variances: dict[str, list[float]]

    @classmethod
    def fit(
        cls,
        feature_names: list[str],
        rows: list[list[float]],
        labels: list[str],
    ) -> "GaussianNaiveBayesClassifier":
        if not rows or not labels:
            raise ValueError("Cannot fit classifier without data")

        label_order: list[str] = []
        grouped_rows: dict[str, list[list[float]]] = {}
        for row, label in zip(rows, labels, strict=True):
            if label not in grouped_rows:
                grouped_rows[label] = []
                label_order.append(label)
            grouped_rows[label].append(row)

        priors: dict[str, float] = {}
        means: dict[str, list[float]] = {}
        variances: dict[str, list[float]] = {}
        row_count = len(rows)
        feature_count = len(feature_names)

        for label in label_order:
            class_rows = grouped_rows[label]
            priors[label] = len(class_rows) / row_count
            class_means: list[float] = []
            class_variances: list[float] = []
            for index in range(feature_count):
                column = [row[index] for row in class_rows]
                mean = sum(column) / len(column)
                variance = sum((value - mean) ** 2 for value in column) / len(column)
                class_means.append(mean)
                class_variances.append(max(variance, 1e-6))
            means[label] = class_means
            variances[label] = class_variances

        return cls(
            feature_names=list(feature_names),
            labels=label_order,
            priors=priors,
            means=means,
            variances=variances,
        )

    def predict_proba_row(self, row: list[float]) -> dict[str, float]:
        log_scores: dict[str, float] = {}
        for label in self.labels:
            log_score = math.log(max(self.priors.get(label, 1e-9), 1e-9))
            for value, mean, variance in zip(
                row,
                self.means[label],
                self.variances[label],
                strict=True,
            ):
                log_score += -0.5 * math.log(2.0 * math.pi * variance)
                log_score += -((value - mean) ** 2) / (2.0 * variance)
            log_scores[label] = log_score

        max_log_score = max(log_scores.values())
        exponentials = {
            label: _safe_exp(score - max_log_score)
            for label, score in log_scores.items()
        }
        total = sum(exponentials.values()) or 1.0
        return {label: value / total for label, value in exponentials.items()}

    def predict_label(self, row: list[float]) -> str:
        probabilities = self.predict_proba_row(row)
        return max(probabilities.items(), key=lambda item: item[1])[0]

    def to_dict(self) -> dict:
        return {
            "feature_names": self.feature_names,
            "labels": self.labels,
            "priors": self.priors,
            "means": self.means,
            "variances": self.variances,
        }

    @classmethod
    def from_dict(cls, payload: dict) -> "GaussianNaiveBayesClassifier":
        return cls(
            feature_names=list(payload["feature_names"]),
            labels=list(payload["labels"]),
            priors={key: float(value) for key, value in payload["priors"].items()},
            means={
                key: [float(item) for item in values]
                for key, values in payload["means"].items()
            },
            variances={
                key: [max(float(item), 1e-6) for item in values]
                for key, values in payload["variances"].items()
            },
        )
