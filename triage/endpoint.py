"""Call the deployed classifier with a short-lived Microsoft Entra token (no stored key)."""
import json
import urllib.request

from .data import TEAMS


def entra_token(scope: str):
    from azure.identity import AzureCliCredential, get_bearer_token_provider
    return get_bearer_token_provider(AzureCliCredential(process_timeout=60), scope)


class EndpointClassifier:
    def __init__(self, url, get_token=None, deployment=None, timeout=20):
        self.url, self.deployment, self.timeout = url, deployment, timeout
        self.get_token = get_token or entra_token("https://ml.azure.com/.default")
        self.model_version = None

    def __call__(self, masked_text: str) -> tuple[str, float]:
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {self.get_token()}"}
        if self.deployment:
            headers["azureml-model-deployment"] = self.deployment
        request = urllib.request.Request(
            self.url, data=json.dumps({"text": masked_text}).encode(), headers=headers)
        with urllib.request.urlopen(request, timeout=self.timeout) as reply:
            answer = json.loads(reply.read())
        team, confidence = answer["team"], float(answer["confidence"])
        if team not in TEAMS or not 0 <= confidence <= 1:
            raise ValueError("unexpected classifier reply")
        self.model_version = answer.get("model_version")
        return team, confidence
