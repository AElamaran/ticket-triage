# Evidence checklist

Hide subscription IDs and emails before you add a screenshot.

| Criterion | What to capture | Link |
|---|---|---|
| Cloud pipeline | Azure ML pipeline run with every step green | TODO |
| Gate | Local `--bad` run, and the rejected cloud run | TODO |
| Registry and approval | Model versions with their `approval` tags | TODO |
| CI/CD | Both GitHub Actions runs | TODO |
| Authenticated inference | Call with a token works, `--no-login` gets 401 | TODO |
| Rollback | Deploy workflow with its version input, and the rollback tests | TODO |
| Foundation model | Real reply with `"source": "foundation_model"` | TODO |
| Validation, PII, guardrails | Test output, a masked ticket, and the content filter in Azure | TODO |
| Failure handling | `--simulate-outage` result | TODO |
| Demo video | Five minutes or less | TODO |
