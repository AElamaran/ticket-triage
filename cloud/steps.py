"""The four steps of the Azure ML pipeline (see cloud/pipeline.yml)."""
import argparse
import json
import random
import shutil
import sys
from pathlib import Path

import joblib

from triage import data, gate, model


def _save(folder, name, content):
    Path(folder).mkdir(parents=True, exist_ok=True)
    (Path(folder) / name).write_text(json.dumps(content, indent=2), encoding="utf-8")


def _load(folder, name):
    return json.loads((Path(folder) / name).read_text(encoding="utf-8"))


def prepare(labels, output):
    train_rows, test_rows = data.split(data.generate())
    if labels == "shuffled":  # makes a bad model on purpose, to show the gate working
        teams = [r["team"] for r in train_rows]
        random.Random(0).shuffle(teams)
        train_rows = [{**r, "team": t} for r, t in zip(train_rows, teams)]
    _save(output, "train.json", train_rows)
    _save(output, "test.json", test_rows)


def train(data_folder, output):
    Path(output).mkdir(parents=True, exist_ok=True)
    joblib.dump(model.train(_load(data_folder, "train.json")), Path(output) / "model.joblib")


def evaluate(data_folder, model_folder, output):
    fitted = joblib.load(Path(model_folder) / "model.joblib")
    metrics = model.evaluate(fitted, _load(data_folder, "train.json"), _load(data_folder, "test.json"))
    print(json.dumps(metrics, indent=2))
    _save(output, "metrics.json", metrics)


def quality_gate(model_folder, metrics_folder, output):
    """Azure registers 'output' as a model only if this step succeeds."""
    def release(metrics):
        _save(output, "metrics.json", metrics)
        shutil.copyfile(Path(model_folder) / "model.joblib", Path(output) / "model.joblib")

    passed, reasons = gate.register_if_passed(
        _load(metrics_folder, "metrics.json"), gate.load_criteria(), release)
    if not passed:
        sys.exit("GATE FAILED, model not registered: " + "; ".join(reasons))
    print("GATE PASSED, model will be registered")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=["prepare", "train", "evaluate", "gate"])
    for name in ["labels", "data", "model", "metrics", "output"]:
        parser.add_argument(f"--{name}")
    a = parser.parse_args()
    if a.step == "prepare":
        prepare(a.labels, a.output)
    elif a.step == "train":
        train(a.data, a.output)
    elif a.step == "evaluate":
        evaluate(a.data, a.model, a.output)
    else:
        quality_gate(a.model, a.metrics, a.output)
