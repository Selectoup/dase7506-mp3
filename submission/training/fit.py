"""Fit regularized binary classifiers for SQL shape using training supervision only."""

import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

EXPORT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPORT))
from intent_prior import IMPORTANCE, attributes, text_features
from repair_sql import read_query


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    package = args.package.resolve()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    train = package / "mp3_sql" / "data"
    records = work / "train-observations.json"
    command = [
        sys.executable,
        "-m",
        "mp3_sql.predict",
        "--split",
        "train",
        "--workers",
        "4",
        "--method",
        str(EXPORT / "training/observe.py"),
        "--output",
        str(records),
    ]
    subprocess.run(
        command, cwd=package, check=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    )
    tasks = list(map(json.loads, (train / "train.jsonl").read_text().splitlines()))
    memory = {
        r["id"]: r for r in map(json.loads, (train / "train_memory.jsonl").read_text().splitlines())
    }
    observations = json.loads(records.read_text())
    assert observations["split"] == "train" and len(memory) == len(tasks) == 480
    targets = sorted(IMPORTANCE)
    features, responses, schemas, sources = [], [], [], defaultdict(set)
    for row, traj in zip(tasks, observations["predictions"], strict=True):
        assert row["id"] == traj["id"] and row["id"].startswith("train-")
        hint_event = next(e for e in traj["trace"] if e["tool"] == "repair_hint")
        hints = [read_query(s) for s in hint_event["observation"]]
        draft = read_query(row["issue_sql"])
        gold = read_query(memory[row["id"]]["gold_sql"])
        if gold is None:
            raise ValueError("Unparseable training target")
        flags = attributes(gold)
        for condition in (hints, []):
            x = text_features(row["question"], row["example"], row["ordered"], draft, condition)
            for word in x:
                sources[word].add(row["db_id"])
            features.append(x)
            responses.append([float(t in flags) for t in targets])
            schemas.append(row["db_id"])
    vocab = sorted(
        word for word, dbs in sources.items() if not word.startswith(("w/", "b/")) or len(dbs) >= 4
    )
    data = np.array([[x.get(word, 0.0) for word in vocab] for x in features], dtype=np.float64)
    truth = np.array(responses, dtype=np.float64)
    # Full-batch Adam with L2 shrinkage. There is no random initialization or sampling.
    weights = np.zeros((len(vocab) + 1, len(targets)))
    data = np.column_stack((np.ones(len(data)), data))
    first = np.zeros_like(weights)
    second = np.zeros_like(weights)
    for epoch in range(1, 251):
        logits = np.clip(data @ weights, -25.0, 25.0)
        pred = 1.0 / (1.0 + np.exp(-logits))
        grad = data.T @ (pred - truth) / len(data)
        grad[1:] += 0.008 * weights[1:]
        first = 0.9 * first + 0.1 * grad
        second = 0.999 * second + 0.001 * grad**2
        weights -= 0.04 * (first / (1 - 0.9**epoch)) / (np.sqrt(second / (1 - 0.999**epoch)) + 1e-8)
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    weights = np.round(weights, 6)
    model = {
        "targets": targets,
        "intercepts": weights[0].tolist(),
        "weights": {word: w.tolist() for word, w in zip(vocab, weights[1:])},
    }
    path = out / "structure-weights.json"
    path.write_text(json.dumps(model, separators=(",", ":")) + "\n")
    activity = {
        "split": "train",
        "tasks": len(tasks),
        "schemas": len(set(schemas)),
        "training_rows_with_and_without_hints": len(features),
        "feature_count": len(vocab),
        "targets": len(targets),
        "coefficient_count": int(weights.size),
        "epochs": epoch,
        "l2": 0.008,
        "initial_step": 0.04,
        "df_rule": "lexical features in >=4 training schemas",
        "numpy": np.__version__,
        "precision": "float64; exported rounded to six decimals",
        "train_jsonl_sha256": digest(train / "train.jsonl"),
        "train_memory_sha256": digest(train / "train_memory.jsonl"),
        "weights_sha256": digest(path),
    }
    (out / "training-log.json").write_text(json.dumps(activity, indent=2) + "\n")
    print(json.dumps(activity))


if __name__ == "__main__":
    main()
