# Evidence

All runs used the code in this repository on 31 December 2026. Text files are the real output of each command.

| Criterion | Evidence |
|---|---|
| Cloud pipeline | [Training run #1](https://github.com/AElamaran/ticket-triage/actions/runs/52947117312), four Azure ML steps completed: [gate.txt](gate.txt) |
| Gate and failure test | Local test: [bad.txt](bad.txt). Cloud: [training run #2](https://github.com/AElamaran/ticket-triage/actions/runs/52949540911) is red on purpose, because the gate rejected a bad model: [gate.txt](gate.txt) |
| Registry, versions, approval | Version 1 approved, no version from the rejected run: [registry.txt](registry.txt) |
| Separate CI/CD deployment | [Deployment run #1](https://github.com/AElamaran/ticket-triage/actions/runs/52949613886) |
| Authenticated inference | With sign-in, model version 1 answers: [live.txt](live.txt). Without sign-in, HTTP 401: [nologin.txt](nologin.txt) |
| Rollback | Explained in the [technical note](../TECHNICAL_NOTE.md); tested in `tests/test_cloud.py` |
| Foundation model | Real note from gpt-oss-120b on Azure: [live.txt](live.txt) |
| Validation, PII, guardrails | Masked ticket: [live.txt](live.txt). Azure filter: [content_filter.txt](content_filter.txt). 120 tests: [tests.txt](tests.txt) |
| Failure handling | [outage.txt](outage.txt) |
| Demo video | TODO: add the link |
