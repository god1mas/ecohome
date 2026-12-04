"""Train one interpretable Decision Tree with grouped held-out evaluation."""

import hashlib
import json
import sys
from pathlib import Path

import joblib
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.tree import DecisionTreeClassifier, export_graphviz, export_text

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.ml.features import FEATURES  # noqa: E402
from generate import FIELDS, OUTPUT, label  # noqa: E402

MODEL_DIR = ROOT / "ml/models"
SEED = 606


def scores(actual, predicted) -> dict:
    precision, recall, f1, support = precision_recall_fscore_support(actual, predicted, labels=[0, 1], zero_division=0)
    return {"accuracy": float(accuracy_score(actual, predicted)),
            "precision": {str(k): float(v) for k, v in enumerate(precision)},
            "recall": {str(k): float(v) for k, v in enumerate(recall)},
            "f1": {str(k): float(v) for k, v in enumerate(f1)},
            "support": {str(k): int(v) for k, v in enumerate(support)},
            "confusion_matrix": confusion_matrix(actual, predicted, labels=[0, 1]).tolist()}


def main() -> None:
    data = pd.read_csv(OUTPUT)
    if tuple(data.columns) != FIELDS or len(data) != 10_000 or set(data.source) != {"synthetic"}:
        raise ValueError("Expected exact reproducible synthetic dataset schema")
    train_index, test_index = next(GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=SEED).split(
        data, data.label, groups=data.scenario_id))
    train, test = data.iloc[train_index], data.iloc[test_index]
    if set(train.scenario_id) & set(test.scenario_id):
        raise ValueError("Scenario leakage")
    fingerprint = lambda frame: set(map(tuple, frame[list(FEATURES)].itertuples(index=False, name=None)))
    if fingerprint(train) & fingerprint(test):
        raise ValueError("Duplicate feature observation across split")
    preprocess = ColumnTransformer([
        ("kind", OneHotEncoder(categories=[["lamp", "ac", "fan"]], handle_unknown="error", sparse_output=False), ["device_kind"]),
        ("numeric", "passthrough", list(FEATURES[1:])),
    ])
    model = Pipeline([("preprocess", preprocess),
                      ("tree", DecisionTreeClassifier(max_depth=6, min_samples_leaf=30, random_state=SEED))])
    model.fit(train[list(FEATURES)], train.label)
    predictions = model.predict(test[list(FEATURES)])
    majority = int(train.label.value_counts().idxmax())
    majority_predictions = [majority] * len(test)
    rule_predictions = [label(row.device_kind, row.is_on, row.temperature_c, row.humidity_pct, row.light_lux)
                        for row in test.itertuples()]
    names = list(model.named_steps["preprocess"].get_feature_names_out())
    tree = model.named_steps["tree"]
    importance = {name: float(value) for name, value in zip(names, tree.feature_importances_)}
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    artifact = MODEL_DIR / "decision-tree.joblib"
    joblib.dump(model, artifact, compress=3)
    export_graphviz(tree, out_file=str(MODEL_DIR / "decision-tree.dot"), feature_names=names,
                    class_names=["normal", "potential_waste"], filled=True, rounded=True)
    (MODEL_DIR / "decision-tree.txt").write_text(export_text(tree, feature_names=names), encoding="utf-8")
    metadata = {"schema_version": 1, "model_type": "DecisionTreeClassifier", "source": "synthetic",
                "seed": SEED, "features": list(FEATURES), "train_rows": len(train), "test_rows": len(test),
                "train_scenarios": int(train.scenario_id.nunique()), "test_scenarios": int(test.scenario_id.nunique()),
                "class_distribution": {str(key): int(value) for key, value in data.label.value_counts().sort_index().items()},
                "metrics": scores(test.label, predictions), "majority_baseline": scores(test.label, majority_predictions),
                "label_rule_baseline": scores(test.label, rule_predictions), "feature_importance": importance,
                "tree_depth": int(tree.get_depth()), "tree_leaves": int(tree.get_n_leaves()),
                "sklearn_version": sklearn.__version__, "artifact_sha256": hashlib.sha256(artifact.read_bytes()).hexdigest()}
    (MODEL_DIR / "metadata.json").write_text(json.dumps(metadata, indent=2, sort_keys=True, allow_nan=False), encoding="utf-8")
    print(json.dumps({key: metadata[key] for key in ("train_rows", "test_rows", "class_distribution", "metrics",
                                                  "majority_baseline", "label_rule_baseline", "tree_depth", "tree_leaves")}, indent=2))


if __name__ == "__main__":
    main()
