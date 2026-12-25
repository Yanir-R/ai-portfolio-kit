# Security policy

AI Portfolio Kit runs a public, unauthenticated API that spends model quota and sends mail, so
security reports are taken seriously.

## Reporting a vulnerability

Please do not open a public issue. Use GitHub's private vulnerability reporting:
**Security tab -> Report a vulnerability**.

Include what you found, how to reproduce it, and what it lets a caller do or see. You can expect
an acknowledgement within a few days. This project is maintained by one person, so fixes are
best-effort, but anything that exposes non-public data or lets a caller spend the owner's quota
is prioritised.

## Scope

In scope:

- Bypassing the edge shared secret: reaching a guarded backend endpoint without it while
  enforcement is on, or making the edge Worker forward a caller-controlled value.
- Bypassing or resetting the rate limits on the chat or contact endpoints.
- Abuse of the contact endpoint or the in-chat email path: sending mail to a recipient other
  than the configured inbox, injecting mail headers, or skipping validation.
- Prompt injection that makes the chat reveal non-public data (configuration, secrets,
  server details) or act outside the published corpus.
- Path traversal in `/api/content/`, or any way to read a file outside the profile folder.
- Error responses that reflect internal paths, configuration or credentials.

Not a vulnerability: reading anything under `backend/docs/`. That content is published by
design, as [docs/PRIVACY.md](docs/PRIVACY.md) states.

## Known vulnerabilities in dependencies

CI audits the dependencies on every pull request and push: `pip-audit` on the backend's runtime
lock, `npm audit` on the frontend. `scripts/audit_gate.py` reads each report and fails the build
on every backend finding and every critical or high frontend finding, unless
`security-exceptions.json` at the repository root lists it with an expiry date:

```json
{"exceptions": [{"id": "GHSA-xxxx-xxxx-xxxx", "package": "name", "severity": "high",
                 "reason": "why it cannot be reached or fixed yet", "expires": "YYYY-MM-DD"}]}
```

An exception applies until the end of its `expires` day, which must be at most 30 days ahead.
After that the build fails again until the dependency is fixed or someone renews the exception
with a reason. Fix first; record an exception only when no fix exists, the fix is younger than
14 days, or it needs a major upgrade that is not yet safe. Dependabot (`.github/dependabot.yml`)
proposes grouped version updates once a month, for releases at least 14 days old.

## Supported versions

Only `main`.
