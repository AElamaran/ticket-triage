import random

import pytest

from triage import data, gate, model

CRITERIA = gate.load_criteria()


@pytest.fixture(scope="module")
def rows():
    return data.split(data.generate())


def test_split_has_no_shared_issues(rows):
    train_rows, test_rows = rows
    assert not {r["issue_id"] for r in train_rows} & {r["issue_id"] for r in test_rows}


def test_good_model_is_registered(rows):
    registered = []
    metrics = model.evaluate(model.train(rows[0]), *rows)
    passed, reasons = gate.register_if_passed(metrics, CRITERIA, registered.append)
    assert passed, reasons
    assert registered == [metrics]


def test_bad_model_is_not_registered(rows):
    labels = [r["team"] for r in rows[0]]
    random.Random(0).shuffle(labels)
    bad_rows = [{**r, "team": t} for r, t in zip(rows[0], labels)]
    registered = []
    metrics = model.evaluate(model.train(bad_rows), bad_rows, rows[1])
    passed, reasons = gate.register_if_passed(metrics, CRITERIA, registered.append)
    assert not passed and reasons
    assert registered == []


def _metrics(f1=0.9, recall=0.9, baseline=0.1):
    return {"macro_f1": f1, "baseline_macro_f1": baseline,
            "class_recall": {"Network": recall, "Access": 0.95}}


@pytest.mark.parametrize("metrics", [
    _metrics(f1=0.79), _metrics(recall=0.64), _metrics(baseline=0.7), _metrics(f1=float("nan")),
])
def test_each_rule_can_fail_the_gate(metrics):
    assert len(gate.check(metrics, CRITERIA)) >= 1


def test_exact_threshold_passes():
    assert gate.check(_metrics(f1=0.80, recall=0.65), CRITERIA) == []
