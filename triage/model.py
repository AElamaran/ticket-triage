"""Train, evaluate and use the ticket classifier."""
from collections import Counter

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, recall_score
from sklearn.pipeline import make_pipeline

from .data import TEAMS
from .pii import mask


def _texts(rows):
    # Same masking as at inference time, so the model never learns from personal data.
    return [mask(r["text"], r["requester"]).text for r in rows]


def train(rows):
    model = make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True),
        LogisticRegression(C=10, max_iter=1000),
    )
    return model.fit(_texts(rows), [r["team"] for r in rows])


def evaluate(model, train_rows, test_rows) -> dict:
    truth = [r["team"] for r in test_rows]
    predicted = list(model.predict(_texts(test_rows)))
    majority = Counter(r["team"] for r in train_rows).most_common(1)[0][0]

    def macro_f1(guess):
        return float(f1_score(truth, guess, labels=TEAMS, average="macro", zero_division=0))

    recalls = recall_score(truth, predicted, labels=TEAMS, average=None, zero_division=0)
    return {
        "test_tickets": len(truth),
        "accuracy": float(accuracy_score(truth, predicted)),
        "macro_f1": macro_f1(predicted),
        "baseline_macro_f1": macro_f1([majority] * len(truth)),
        "class_recall": {t: float(v) for t, v in zip(TEAMS, recalls)},
    }


def predict(model, masked_text: str) -> tuple[str, float]:
    probabilities = model.predict_proba([masked_text])[0]
    best = probabilities.argmax()
    return str(model.classes_[best]), float(probabilities[best])
