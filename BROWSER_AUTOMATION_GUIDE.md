# TunaSwarm local integration boundary

TunaSwarm is verified as an offline workflow simulator. Browser automation is
not enabled by this repository and must not be used to submit proposals, send
messages, make purchases, execute trades, collect payments, or deploy code.

## What is safe to automate locally

- Start and stop the loopback API.
- Read workflow runs, token totals, allocation rules, and local history.
- Generate proposal drafts from fixture jobs.
- Generate paper-market signals and domain candidates.
- Export local reports for human review.

## Human confirmation boundary

Any future connector must stop at a reviewable draft and require explicit,
per-action confirmation before contacting a third-party service. Credentials
must stay in an OS secret store or an explicitly managed environment; never put
passwords, API keys, cookies, or payment details in this repository.

## Local API example

```powershell
python -m api.server
```

Then use a local client against `http://127.0.0.1:4123`. The API is loopback
first, validates JSON bodies, limits request size, and stores only local state.

## Adding a future connector safely

1. Implement a platform adapter behind `platforms/base.py`.
2. Return `draft` or `requires_confirmation` until a human approves the action.
3. Add tests proving no external action occurs in default mode.
4. Add a separate opt-in configuration and audit log for any external call.
5. Keep paper/sandbox credentials separate from production credentials.

Do not change the default local mode into an autonomous browser or financial
agent.
