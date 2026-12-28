# Security and safe use

**Experimental local demonstration only.** Do not run on a public interface, expose through a tunnel, reverse proxy, or shared computer, use production credentials, or store confidential, personal, banking, employer or regulated data. There is no multi-user authentication, authorization, SSO, tenant segregation, TLS or production hardening.

Implemented protections: loopback listener; exact host and origin check; per-process high-entropy request token for mutating API calls; same-origin browser policy; header-level CSP, framing defense, no-sniff, no-store; static-file allowlist; JSON size limit; parameterized SQL; bounded text; controlled workflow transitions and stale-write checks; no HTML insertion from user data; no dynamic command execution or external network in default mode.

The local database contents and audit logs are plaintext. Local processes/users with filesystem access may read or change them. Protect your computer, stop server before backups, verify backup restores, and do not commit databases or credentials. Audit is operational history, not a validated identity or evidentiary trail. Change checklist verifies only that required values are present. Attention scores are uncalibrated rules, not probabilities. Links may be incomplete. Any approval in this demo is a single-user simulation, not segregation of duties.

AI opt-in uses a fixed loopback model endpoint with proxies and redirects disabled, timeout and response-size bounds. Model output is untrusted text and cannot issue tool calls or modify records. Prompt instructions are not a security boundary. External provider selection, secrets storage, autonomous execution, RAG ingestion, sensitive-data detection, output policy evaluation and live model testing are deferred. Verify the local model service is offline and approved before running. Never send real records.

Report vulnerabilities privately to the project maintainer using the parent repository security policy. Avoid posting secrets or sensitive reproduction data in public issues.
