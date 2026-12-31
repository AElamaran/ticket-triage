# IT support ticket triage

A ticket comes in. A custom ML model picks the team (Network, Hardware, Software or Access), and a
managed foundation model writes a short handover note. Personal data is masked first, and every
reply is checked before anyone sees it. Everything runs on Microsoft Azure.

## Architecture

```mermaid
flowchart TB
  subgraph Train["GitHub Actions: Train and register"]
    T[Tests] --> P1
    subgraph Pipeline["Azure ML pipeline"]
      P1[Prepare] --> P2[Train] --> P3[Evaluate] --> G{Quality gate}
      G -- fail --> X[Stop: not registered]
    end
  end
  G -- pass --> R[(Model registry: pending)]
  R --> H[Person approves]
  subgraph Deploy["GitHub Actions: Deploy approved model"]
    D[Pick approved version] --> S[Check it with no traffic] --> W[Move traffic]
    W -- live check fails --> O[Move traffic back]
  end
  H --> D
  W --> E[Azure ML online endpoint]
  U[Ticket] --> M[Mask personal data] --> A[Application]
  A -- "1. Entra token, masked text" --> E
  E -- team --> A
  A -- "2. Team, masked text" --> F[gpt-oss-120b on Azure + strict content filter] --> V{Check reply}
  M -- masking fails --> Y[Manual triage]
  A -- classifier down --> Y
  V -- safe --> N[Handover note]
  V -- unsafe or service down --> K[Safe template + human review]
```

## Run it on your computer (no Azure needed)

Use Python 3.12.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest -q
.venv\Scripts\python scripts\train_local.py
.venv\Scripts\python scripts\train_local.py --bad
.venv\Scripts\python scripts\demo_local.py
```

`--bad` must end with `GATE FAILED`. `demo_local.py` uses canned replies, not a real foundation model.

## Run it on Azure (Japan East)

You need the [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli) and `az login`.

1. Create the resources. New GitHub repositories identify themselves with ID numbers as well as names. Find
   them with `gh api repos/OWNER/REPO --jq '.owner.id, .id'`. Older repositories use
   `repo:OWNER/REPO:ref:refs/heads/main`.
   ```powershell
   .venv\Scripts\Activate.ps1
   $suffix = python -m cloud.names
   $me = az ad signed-in-user show --query id -o tsv
   az group create -n ticket-triage-rg -l japaneast
   az deployment group create -g ticket-triage-rg -f infra/main.bicep -p suffix=$suffix userObjectId=$me githubSubject=repo:OWNER@OWNER_ID/REPO@REPO_ID:ref:refs/heads/main --query properties.outputs
   ```
2. In GitHub, open Settings > Secrets and variables > Actions > Variables and add
   `AZURE_TRAIN_CLIENT_ID`, `AZURE_DEPLOY_CLIENT_ID`, `AZURE_TENANT_ID` and `AZURE_SUBSCRIPTION_ID`.
   These are IDs, not passwords. No Azure password or key is stored in GitHub.
3. Run the workflow **Train and register**. Run it again with `bad_model` ticked to see the gate reject a model.
4. Look at the metrics, then decide: `python -m cloud.approve 1 --name "Your name"` (add `--reject` to refuse).
5. Run the workflow **Deploy approved model**.
6. Use it:
   ```powershell
   python scripts/triage_ticket.py
   python scripts/triage_ticket.py --no-login
   python scripts/triage_ticket.py --simulate-outage
   ```

**Rollback:** run **Deploy approved model** with the older approved version number. The previous version is
kept running, so only the traffic moves. The workflow then checks that the live endpoint reports that
version and gives the right answers to four fixed tickets.

## Clean up (after saving your evidence)

The endpoint costs credit for every hour it exists. This deletes the whole project from Azure:

```powershell
az group delete -n ticket-triage-rg
```

Azure keeps the deleted key vault and AI account recoverable for a while. To create the project again with the
same names, purge those two first.

## Data, reuse and contributions

- All tickets are synthetic and made by `triage/data.py`. A sample is in `data/synthetic_tickets.json`. Names and contact details are invented.
- Libraries: scikit-learn, openai, azure-ai-ml, azure-identity, pytest. No workshop code was used.
- AI assistance: I used Claude Code, an AI coding assistant. It wrote most of the code, tests and configuration, ran the setup and checks, drafted the documents, and recorded the screens and drafted the script for the demo video.
- My contributions: I chose the use case and the cloud platform, set up the Azure and GitHub accounts, decided to build and deploy, approved model version 1 after seeing its scores, and narrated the demonstration.

## Evidence

See the [proposal](docs/PROPOSAL.md), [docs/evidence](docs/evidence/README.md) and the [technical note](docs/TECHNICAL_NOTE.md).
