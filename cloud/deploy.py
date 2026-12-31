"""Deploy an APPROVED model version next to the current one, check it, then move the traffic."""
import argparse
import sys
from pathlib import Path

from azure.ai.ml.entities import CodeConfiguration, ManagedOnlineDeployment, ManagedOnlineEndpoint
from azure.core.exceptions import ResourceNotFoundError

from triage.endpoint import EndpointClassifier, entra_token

from . import names
from .run_pipeline import versions

ROOT = Path(__file__).resolve().parent.parent
SMOKE_TESTS = [
    ("The VPN disconnects every ten minutes", "Network"),
    ("I forgot my password and my account is locked", "Access"),
    ("Excel crashes when I open a large file", "Software"),
    ("My laptop screen is flickering", "Hardware"),
]


class DeployError(Exception):
    pass


def pick_version(client, wanted=None) -> int:
    approved = [v for v, m in versions(client).items() if (m.tags or {}).get("approval") == "approved"]
    version = wanted or max(approved, default=None)
    if version not in approved:
        raise DeployError(f"Version {version} is not approved" if version else "No approved version")
    return version


def smoke_test(classify, version):
    for text, team in SMOKE_TESTS:
        answer, confidence = classify(text)
        print(f"  {text!r} -> {answer} ({confidence:.2f}), model version {classify.model_version}")
        if answer != team or classify.model_version != str(version):
            raise DeployError(f"Expected {team} from version {version}, "
                              f"got {answer} from version {classify.model_version}")


def get_endpoint(client, name):
    try:
        return client.online_endpoints.get(name)
    except ResourceNotFoundError:
        print("Creating the endpoint")
        return client.online_endpoints.begin_create_or_update(
            ManagedOnlineEndpoint(name=name, auth_mode="aad_token")).result()


def set_traffic(client, name, traffic):
    endpoint = client.online_endpoints.get(name)
    endpoint.traffic = traffic
    client.online_endpoints.begin_create_or_update(endpoint).result()


def deploy(client, name, connect, wanted=None):
    """connect(deployment) returns a classifier; None means 'whatever has the traffic'."""
    version = pick_version(client, wanted)
    before = {d: share for d, share in (get_endpoint(client, name).traffic or {}).items() if share}
    target = f"model-v{version}"
    existing = {d.name: d.provisioning_state for d in client.online_deployments.list(endpoint_name=name)}
    if target in existing and existing[target] != "Succeeded":
        print("Removing", target, "because its last deployment failed")
        client.online_deployments.begin_delete(name=target, endpoint_name=name).result()
        del existing[target]
    if target not in existing:
        for old in set(existing) - set(before):  # make room: keep only the live one
            print("Removing unused", old)
            client.online_deployments.begin_delete(name=old, endpoint_name=name).result()
        print("Creating", target, "(this takes several minutes)")
        client.online_deployments.begin_create_or_update(ManagedOnlineDeployment(
            name=target, endpoint_name=name, model=f"azureml:{names.MODEL}:{version}",
            environment=names.ENVIRONMENT, instance_type="Standard_F2s_v2", instance_count=1,
            code_configuration=CodeConfiguration(code=str(ROOT), scoring_script="cloud/score.py"),
            environment_variables={"MODEL_VERSION": str(version)})).result()
    print("Checking", target, "before it gets any traffic")
    smoke_test(connect(target), version)
    try:
        set_traffic(client, name, {target: 100})
        print("Checking the live endpoint")
        smoke_test(connect(None), version)
    except Exception:
        if before != {target: 100}:
            print("The check failed. Moving the traffic back to", before or "nothing")
            set_traffic(client, name, before)
        raise
    print(f"Version {version} is live and verified. Previous: {before or 'none'}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", type=int, help="default: the newest approved version")
    args = parser.parse_args()
    client, sub = names.ml_client()
    # Get the token first: creating a deployment takes longer than the GitHub sign-in stays valid.
    token = entra_token("https://ml.azure.com/.default")
    token()
    try:
        deploy(client, names.endpoint(sub),
               lambda target: EndpointClassifier(names.scoring_url(sub), token, target), args.version)
    except DeployError as error:
        sys.exit(f"DEPLOY FAILED: {error}")


if __name__ == "__main__":
    main()
