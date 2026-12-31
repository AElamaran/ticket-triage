"""Train, evaluate and run the gate. Use --bad to see a failing model rejected."""
import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import joblib

from triage import data, gate, model

parser = argparse.ArgumentParser()
parser.add_argument("--bad", action="store_true", help="train on shuffled labels")
args = parser.parse_args()

train_rows, test_rows = data.split(data.generate())
if args.bad:
    labels = [r["team"] for r in train_rows]
    random.Random(0).shuffle(labels)
    train_rows = [{**r, "team": t} for r, t in zip(train_rows, labels)]

fitted = model.train(train_rows)
metrics = model.evaluate(fitted, train_rows, test_rows)
print(json.dumps(metrics, indent=2))


def save(passed_metrics):
    folder = Path("artifacts")
    folder.mkdir(exist_ok=True)
    joblib.dump(fitted, folder / "model.joblib")
    (folder / "metrics.json").write_text(json.dumps(passed_metrics, indent=2))


passed, reasons = gate.register_if_passed(metrics, gate.load_criteria(), save)
print("GATE PASSED: model saved" if passed else "GATE FAILED: model not saved")
for reason in reasons:
    print(" -", reason)
sys.exit(0 if passed else 1)
