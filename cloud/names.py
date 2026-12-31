"""Names shared by the scripts and infra/main.bicep. Run 'python -m cloud.names' to print the suffix."""
import hashlib
import json
import shutil
import subprocess

REGION = "japaneast"
RESOURCE_GROUP = "ticket-triage-rg"
WORKSPACE = "ticket-triage-ws"
MODEL = "ticket-triage"
AI_DEPLOYMENT = "handover-notes"
ENVIRONMENT = "azureml://registries/azureml/environments/sklearn-1.5/labels/latest"


def subscription() -> str:
    """Read the subscription from the Azure CLI, so it is never written in the repository."""
    result = subprocess.run([shutil.which("az") or "az", "account", "show", "-o", "json"],
                            capture_output=True, text=True, check=True)
    return json.loads(result.stdout)["id"]


def suffix(subscription_id: str) -> str:
    """Some Azure names must be unique in the world, so add a short code made from the subscription."""
    return hashlib.sha256(subscription_id.encode()).hexdigest()[:8]


def endpoint(subscription_id: str) -> str:
    return f"ticket-triage-{suffix(subscription_id)}"


def scoring_url(subscription_id: str) -> str:
    return f"https://{endpoint(subscription_id)}.{REGION}.inference.ml.azure.com/score"


def ai_url(subscription_id: str) -> str:
    return f"https://ticket-ai-{suffix(subscription_id)}.openai.azure.com/openai/v1/"


def ml_client():
    from azure.ai.ml import MLClient
    from azure.identity import AzureCliCredential
    sub = subscription()
    return MLClient(AzureCliCredential(process_timeout=60), sub, RESOURCE_GROUP, WORKSPACE), sub


if __name__ == "__main__":
    print(suffix(subscription()))
