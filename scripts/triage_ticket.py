"""The real workflow: deployed classifier + Azure AI model. Run 'az login' first."""
import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cloud import names
from triage.endpoint import EndpointClassifier
from triage.foundation import AzureModel, ProviderError
from triage.pii import mask
from triage.workflow import triage

parser = argparse.ArgumentParser()
parser.add_argument("--text", default="The VPN keeps disconnecting when I work from home. Call me on "
                    "071 555 1234 or email kavya.silva@example.com. Regards, Kavya Silva")
parser.add_argument("--requester", default="Kavya Silva")
parser.add_argument("--simulate-outage", action="store_true", help="pretend the AI model is down")
parser.add_argument("--no-login", action="store_true", help="show that a call without a token is refused")
args = parser.parse_args()
subscription = names.subscription()

if args.no_login:
    request = urllib.request.Request(names.scoring_url(subscription), data=b'{"text": "VPN is down"}',
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=20) as reply:
            sys.exit(f"PROBLEM: accepted without a token ({reply.status})")
    except urllib.error.HTTPError as error:
        print(f"Refused without a token: HTTP {error.code}")
        sys.exit(0 if error.code in (401, 403) else 1)


class Outage:
    def generate(self, _prompt):
        raise ProviderError("simulated_outage")


classifier = EndpointClassifier(names.scoring_url(subscription))
notes = Outage() if args.simulate_outage else AzureModel(names.ai_url(subscription), names.AI_DEPLOYMENT)
print("Text sent to the models:", mask(args.text, args.requester).text)
result = triage(args.text, args.requester, classifier, notes)
print("Classifier model version:", classifier.model_version)
print(json.dumps(result, indent=2))
