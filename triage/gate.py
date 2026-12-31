"""Quality gate: only a model that passes every check may be registered."""
import json
import math
from pathlib import Path

CONFIG = Path(__file__).resolve().parent.parent / "config" / "gate.json"


def load_criteria(path=CONFIG) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def check(metrics: dict, criteria: dict) -> list[str]:
    """Return the reasons for failing. An empty list means the model passed."""
    weakest = min(metrics["class_recall"], key=metrics["class_recall"].get)
    checks = [
        ("macro_f1", metrics["macro_f1"], criteria["min_macro_f1"]),
        (f"recall for {weakest}", metrics["class_recall"][weakest], criteria["min_class_recall"]),
        ("gain over baseline", metrics["macro_f1"] - metrics["baseline_macro_f1"],
         criteria["min_gain_over_baseline"]),
    ]
    # NaN must fail, so test for "is good" and not for "is bad".
    return [f"{name} is {value:.2f}, needs at least {limit:.2f}"
            for name, value, limit in checks
            if not (math.isfinite(value) and value >= limit)]


def register_if_passed(metrics: dict, criteria: dict, register) -> tuple[bool, list[str]]:
    failures = check(metrics, criteria)
    if failures:
        return False, failures
    register(metrics)
    return True, []
