# Technical decision note

**DRAFT: rewrite in your own words.**

**Use case.** IT support staff lose time reading and routing tickets. A classifier picks the team and a
foundation model drafts the handover note. A person always owns the ticket.

**Architecture.** Azure Machine Learning runs the pipeline, keeps the model versions and hosts the endpoint.
Training and serving use the same Microsoft environment, so library versions match. The training machine
starts only when needed. GitHub Actions signs in with short-lived tokens, so no Azure password is stored.
Japan East was chosen because it is allowed for student accounts and offers both the machines and the AI model.
gpt-oss-120b was chosen because it is a current model that a student account can use.

**Registration and release.** A model is registered only if macro F1 is at least 0.80 (every team counts
equally), recall is at least 0.65 for every team (no team is ignored) and it beats always guessing one
team by at least 0.30. Test issues never appear in training. The first model scored 0.79 and was rejected;
I added more varied tickets and kept the limits. The new model scored 0.97, but across 20 different splits
it ranged from 0.83 to 1.00 and 3 of the 20 failed the gate. The data is synthetic, so real results would
probably be lower. In Azure, version 1 scored 0.97 and was registered, and a
model trained on scrambled labels scored 0.27 and was rejected. Models that pass are marked pending until a person approves them. The deployment
identity cannot change models, so it cannot approve one. The training identity can write model tags, so its
code changes must be reviewed.

**Foundation model safety.** Emails, phone numbers, IDs, IP addresses and known names are masked before any
call, and the call is stopped if something suspicious remains. Azure's content filter is set stricter than
the default for replies. After that, our own checks require JSON with exact fields and the same team, and
block personal data, links, requests for passwords and advice to turn off security. Limits: masking can miss
names written in an unusual way, such as another person's first name alone, and rules cannot catch every unsafe sentence, so people
review every note.

**Failure handling.** Calls have short time limits and at most one retry. If the foundation model fails, the
user still gets the team plus a safe template marked for review. If the classifier fails, the ticket goes to
manual triage. Logs hold reason codes, never ticket text.

**Rollback.** Each version is a separate deployment behind one endpoint, and the previous one is kept. To roll
back, run the deployment workflow with the older approved version: it checks that version, moves the traffic,
then confirms that the live endpoint reports the expected version and answers four fixed tickets correctly.
If a new release fails the live check, the traffic moves back automatically.
