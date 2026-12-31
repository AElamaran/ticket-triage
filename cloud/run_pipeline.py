"""Start the Azure ML pipeline, wait for it, and mark a new model version as pending approval."""
import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

from azure.ai.ml import load_job
from azure.core.exceptions import ResourceNotFoundError

from . import names

FINISHED = {"Completed", "Failed", "Canceled"}


def versions(client) -> dict:
    try:
        return {int(m.version): m for m in client.models.list(name=names.MODEL)}
    except ResourceNotFoundError:
        return {}


def build_job(labels: str, version: str):
    return load_job(Path(__file__).with_name("pipeline.yml"), params_override=[
        {"inputs.labels": labels},
        {"jobs.gate.outputs.approved_candidate.version": version}])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bad-model", action="store_true", help="show the gate rejecting a model")
    parser.add_argument("--commit", default="local")
    args = parser.parse_args()

    client, _ = names.ml_client()
    version = str(max(versions(client), default=0) + 1)
    job = build_job("shuffled" if args.bad_model else "correct", version)
    job.tags = {"commit": args.commit}
    run = client.jobs.create_or_update(job)
    print("Started", run.name, "\n", run.studio_url)

    deadline = time.time() + 40 * 60
    while (status := client.jobs.get(run.name).status) not in FINISHED:
        if time.time() > deadline:
            sys.exit("Timed out waiting for the pipeline")
        time.sleep(15)
    for step in client.jobs.list(parent_job_name=run.name):
        print(f"{step.display_name:12} {step.status}")
    print("Pipeline", status)
    registered = int(version) in versions(client)
    if status != "Completed":
        print("PROBLEM: a model was registered" if registered else "No model was registered.")
        sys.exit(1)
    if not registered:
        sys.exit("The pipeline finished but the model is not in the registry")

    with tempfile.TemporaryDirectory() as folder:
        client.models.download(names.MODEL, version, download_path=folder)
        metrics = json.loads(next(Path(folder).rglob("metrics.json")).read_text(encoding="utf-8"))
    entry = client.models.get(names.MODEL, version)
    entry.tags = {**(entry.tags or {}), "approval": "pending", "commit": args.commit,
                  "macro_f1": f"{metrics['macro_f1']:.3f}",
                  "lowest_class_recall": f"{min(metrics['class_recall'].values()):.3f}"}
    client.models.create_or_update(entry)
    print(f"Version {version} is registered and waiting for a person to approve it.")


if __name__ == "__main__":
    main()
