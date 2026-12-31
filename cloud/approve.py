"""A person looks at a model version and approves or rejects it."""
import argparse
import datetime

from . import names

parser = argparse.ArgumentParser()
parser.add_argument("version")
parser.add_argument("--name", required=True, help="who is deciding")
parser.add_argument("--reject", action="store_true")
args = parser.parse_args()

client, _ = names.ml_client()
entry = client.models.get(names.MODEL, args.version)
decision = "rejected" if args.reject else "approved"
print(f"{names.MODEL} version {args.version}: {entry.tags}")
if input(f"Type '{decision}' to confirm: ").strip() != decision:
    raise SystemExit("Nothing was changed")
entry.tags = {**(entry.tags or {}), "approval": decision, "decided_by": args.name,
              "decided_on": datetime.date.today().isoformat()}
client.models.create_or_update(entry)
print("Saved:", decision)
