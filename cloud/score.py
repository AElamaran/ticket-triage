"""Azure ML runs this file inside the endpoint: init() once, then run() for each request."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import joblib

from triage import model
from triage.pii import contains_pii

fitted = None


def _refuse(message):
    try:
        from azureml.contrib.services.aml_response import AMLResponse
    except ImportError:  # not in every version; the client treats a reply without a team as an error
        return {"error": message}
    return AMLResponse({"error": message}, 400, json_str=True)


def init():
    global fitted
    fitted = joblib.load(next(Path(os.environ["AZUREML_MODEL_DIR"]).rglob("model.joblib")))


def run(raw):
    try:
        text = json.loads(raw)["text"]
        if not isinstance(text, str) or not 0 < len(text.strip()) <= 10_000:
            raise ValueError
    except (ValueError, KeyError, TypeError):
        return _refuse("send JSON with a non-empty 'text'")
    if contains_pii(text):  # second line of defence: callers must mask first
        return _refuse("personal data must be masked first")
    team, confidence = model.predict(fitted, text)
    return {"team": team, "confidence": confidence, "model_version": os.environ.get("MODEL_VERSION")}
