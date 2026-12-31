# Technical Decision Note: IT support ticket triage

## 1. Use case

In an organisation, IT support staff lose time reading tickets and sending them to the right team. My prototype uses two models, and an engineer always reviews the result.

**Flow:** Ticket → hide personal data → my model picks the team → foundation model writes a note → safety checks → engineer reviews

## 2. Architecture decisions

| Decision | Reason |
|---|---|
| Microsoft Azure, Japan East | Free student credit without a bank card, and the region has the services I needed |
| Azure Machine Learning | One place for the pipeline, model versions and live endpoint |
| Same environment for training and serving | Library versions always match |
| GitHub Actions with short-lived tokens | No Azure password is stored |
| gpt-oss-120b as the foundation model | The first model I tried to use was closed to new customers |

## 3. Model registration and release

A model is registered only if it passes all three checks. The test tickets describe problems that are not in the training data.

| Check | Why | Needed | Version 1 | Bad model |
|---|---|---|---|---|
| Macro F1 | Every team counts equally | 0.80 | 0.97 | 0.27 |
| Lowest recall for a team | No team is ignored | 0.65 | 0.93 | 0.23 |
| Gain over always guessing one team | The model must be useful | 0.30 | 0.87 | 0.17 |
| **Result** | | | **Registered** | **Rejected** |

- **Approval:** a passing model stays pending until a person approves it. I approved version 1 for this prototype only. The deployment identity cannot approve models.
- **Early failure:** the first model scored 0.79 and failed. More varied tickets were added, and the limits stayed the same.
- **Limits:** across 20 data splits the score ranged from 0.83 to 1.00, and 3 of the 20 failed the gate. The tickets are synthetic, so I expect lower scores on real ones.

## 4. Foundation model safety

- **Before the call:** emails, phone numbers, IDs, IP addresses and known names are masked. If something suspicious remains, the call is stopped.
- **After the call:** Azure's filter is stricter than the default. My checks then require the exact JSON fields and the same team, and block personal data, links, password requests and advice to turn off security.
- **Limits:** a plain-word password, another person's first name or an unusual unsafe sentence could be missed, so a person reviews every note.

## 5. Failure handling

- **Foundation model fails:** the user still sees the team, with a safe template marked for review.
- **Classifier fails:** the ticket goes to manual triage.
- Calls have a time limit and at most one retry. Logs keep reason codes, never the ticket text.

## 6. Rollback

1. Run the deployment workflow with the older approved version number. The previous deployment is kept.
2. The workflow checks that version before moving the traffic to it.
3. It confirms that the live endpoint reports the right version and answers four fixed tickets correctly.

If a new release fails the live check, traffic moves back automatically. I tested this logic locally, not in Azure, because only one version has been approved.
