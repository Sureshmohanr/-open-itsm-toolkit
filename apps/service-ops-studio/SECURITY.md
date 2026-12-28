# Security boundaries

ServiceOps Studio v0.2.0 is a local, single-instance experiment. No confidential or employer data. Do not forward its port, expose it through a proxy, or deploy as public SaaS.

## Protected mode

First boot prompts for a unique administrator and password. No defaults. PBKDF2-SHA256 (600,000 iterations), random salts, hash-only session tokens, absolute expiration, login throttling, per-session CSRF, HttpOnly SameSite=Strict cookie, generic login failures and account disable/reset revocation. Since the service is local HTTP, cookie Secure is not enabled; TLS and remote deployments are unsupported. A previously protected DB cannot reopen anonymously. Demo DB and protected DB should be separate.

- Administrator manages users, gates, calendars, imports and registry. Operator edits records and submits CAB requests but cannot approve transitions. Approver votes and transitions review/approval but cannot edit records. Viewer reads. Requester sees only published catalogue data and own request status.
- CAB requires distinct authenticated requester/reviewer, distinct votes, revision/context checks and explicit state transition. It is not full maker/checker or organization-wide identity provisioning. Changes still pass original readiness checks.
- Local OS users with file access may read and modify plaintext data; audit is not tamper-proof. No tenant isolation, encryption or SSO. Use OS file permissions, stop server before backup and verify restores.

## HTTP and AI boundaries

Server listens on 127.0.0.1 and checks exact Host, same-origin requests and request tokens. Strict JSON framing/length, duplicate members, date/ID/text validation and static allowlist; CSP, no third-party UI scripts and text-only rendering. Write transactions and SQLite savepoints preserve atomic state/audit. Review reports execute within a read snapshot; rollback before return.

Chat retrieves approved/published local knowledge with exact record citations and bounded excerpts. Instruction-like article text is withheld by heuristic; not a guarantee against all injection. Fixed agents issue read-only findings and do not approve or call tools. Optional model is explicit-consent, loopback-only, no redirects/proxies, bounded request/response; live-model evaluation remains outstanding. Use only synthetic data. Manifest registry stores metadata, never executes or downloads plugins.

## Reporting

Open a GitHub issue for non-sensitive defects. For vulnerabilities use GitHub private vulnerability reporting if enabled; otherwise seek a private contact channel before providing details. Never attach actual credentials, operational records or customer data. Independent penetration testing, full SAST/dependency and container vulnerability assessment, TLS, load testing and production readiness remain outstanding.
