# Technical decision note

**Use case.** IT support staff lose time reading tickets and sending them to the right team. In my prototype, a
classifier picks the team and a foundation model drafts the handover note. An engineer always reviews the note.

**Architecture.** I used Azure because my student account gives free credit without a bank card. Azure Machine
Learning runs the pipeline, stores the model versions and hosts the endpoint. Training and serving use the same
Microsoft environment, so the library versions match. The training machine starts only when it is needed, which
saves credit. GitHub Actions signs in with short-lived tokens, so no Azure password is stored. I used Japan East
because student accounts can use it and it has the services I needed. The foundation model is gpt-oss-120b, because
the first model I tried to use was closed to new customers.

**Registration and release.** A model is registered only if it passes three checks: macro F1 of at least 0.80, so
every team counts equally; recall of at least 0.65 for every team, so no team is ignored; and a score at least 0.30
better than always guessing one team. The test tickets describe problems that are not in the training data. The first
model scored 0.79 and failed, so more varied tickets were added and the limits stayed the same. Version 1 then scored
0.97 in Azure. A model trained on scrambled labels scored 0.27 and was not registered. Across 20 different data splits
the score ranged from 0.83 to 1.00, and 3 of the 20 failed the gate. The tickets are synthetic, so I expect lower
scores on real ones. A passing model stays pending until a person approves it. I approved version 1 for this
prototype only. The deployment identity cannot change models, so it cannot approve one. The training identity can
edit model tags, so changes to its code need review.

**Foundation model safety.** Emails, phone numbers, IDs, IP addresses and known names are masked before any call. If
something suspicious remains, the call is stopped. Azure's content filter is stricter than the default for replies.
Our own checks then require JSON with the exact fields and the same team. They block personal data, links, requests
for passwords and advice to turn off security. These rules are not perfect: masking can miss a plain-word password or
another person's first name, and some unsafe sentences could get through. That is why a person reviews every note.

**Failure handling.** Calls have a time limit and at most one retry. If the foundation model fails, the user still
sees the team and a safe template marked for review. If the classifier fails, the ticket goes to manual triage. Logs
keep reason codes, never the ticket text.

**Rollback.** Each version has its own deployment behind one endpoint, and the previous one is kept. To roll back, I
would run the deployment workflow with the older approved version number. It checks that version, moves the traffic,
then confirms that the live endpoint reports the right version and answers four fixed tickets correctly. If a new
release fails this live check, the traffic moves back automatically. I tested this logic locally, not in Azure,
because only one version has been approved.
