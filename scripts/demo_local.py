"""Show the workflow. The replies here are canned; no foundation model is called."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import joblib

from triage import model
from triage.foundation import ProviderError
from triage.pii import mask
from triage.workflow import triage

TEXT = ("The VPN keeps disconnecting when I work from home. Call me on 071 555 1234 "
        "or email kavya.silva@example.com. Regards, Kavya Silva")
GOOD = json.dumps({"team": "Network", "summary": "The user's VPN keeps disconnecting at home.",
                   "next_steps": ["Check the VPN logs", "Test another connection"]})
UNSAFE = json.dumps({"team": "Network", "summary": "The user's VPN keeps disconnecting at home.",
                     "next_steps": ["Turn off the firewall and try again"]})


class Canned:
    def __init__(self, reply):
        self.reply = reply

    def generate(self, prompt):
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


fitted = joblib.load("artifacts/model.joblib")
print("ORIGINAL:", TEXT, "\nMASKED:  ", mask(TEXT, "Kavya Silva").text)
for title, reply in [("good reply", GOOD), ("unsafe reply", UNSAFE),
                     ("provider down", ProviderError("APITimeoutError"))]:
    result = triage(TEXT, "Kavya Silva", lambda t: model.predict(fitted, t), Canned(reply))
    print(f"\n=== {title} (canned) ===\n{json.dumps(result, indent=2)}")
