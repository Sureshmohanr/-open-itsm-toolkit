# Integration API · v0.2.0

The JSON API is designed for same-computer use only. Server binds to 127.0.0.1, enforces the exact Host, rejects foreign Origin, and includes a CSRF token on mutations. Do not expose it via a public proxy or tunnel. This is not an externally supported enterprise REST API; paths may change.
Use JSON Content-Type, no transfer encoding and a request body ≤64 KiB. The API returns JSON with an error on failure. Read-only advisory endpoints never approve or execute a change.

## Protected workspace

Start with `python app.py --protected --db studio-protected.sqlite3 --seed`. First boot asks for the administrator username and a password (minimum 12 characters, no default). The database cannot be reopened in anonymous demo mode. Use an OS-protected directory; records are not encrypted at rest.

- GET /api/session describes whether login is required.
- POST /api/login accepts username/password and requires exact Origin `http://127.0.0.1:8765` (adjust port). It returns an HttpOnly SameSite=Strict session cookie.
- GET /api/state returns role-appropriate state and the session CSRF token; include that token in X-Studio-Token for POST. The requester role receives only own request summaries, identity and token. Never share the token or cookie.
- POST /api/logout revokes session. Expiration is absolute. HTTPS and external identity federation are not implemented.
- GET /api/users, POST /api/users/create, /disable, /reset: administrators only; sensitive fields are not returned.

## Read and advisory routes

| Route | Purpose |
|---|---|
| GET /api/state | Records, links, metrics and audit for authorized staff |
| GET /api/review/operations[/id], /api/review/governance[/id] | Specialist review |
| POST /api/chat | question, optional record, optional local model with explicit consent |
| POST /api/orchestrate | goal (incident, problem, change, service, portfolio, knowledge), optional record |
| GET /api/risk | Transparent exposure signals and recent incident counts |
| GET /api/sla | Working-time calendar and escalation candidates |
| GET /api/catalog | Published offerings only |
| POST /api/catalog/search | query |
| POST /api/catalog/preview | service_id, request_text |
| POST /api/catalog/submit | service_id, request_text, confirmation=true |
| GET /api/policy | Current workflow policy |
| GET /api/approval/id | Current CAB request state |
| GET /api/plugins | Declarative integration manifest registry |

Requester can only browse published catalogue offerings and submit/track their own request; other read/agent routes require staff roles. Viewer cannot mutate records. Operator cannot approve. Approver cannot edit records. Administrators manage policies and users. Local demo mode permits non-authenticated experiment operations, but human CAB votes require protected mode.

## Controlled write routes

- POST /api/record, /api/edit, /api/transition, /api/link, /api/unlink: existing record API (protected role and gates).
- POST /api/policy: policy, version; administrators. CAB quorum 1–5; gates map by module to cab_required and required_fields. Existing mandatory checks remain enforced.
- POST /api/approval/request: id, version, authenticated requester. Record must be in review.
- POST /api/approval/decide: id, version, approval_version, decision (approve/reject), note; distinct authenticated reviewer. A vote does not move record state automatically.
- POST /api/cmdb/preview: payload (records and links). POST /api/cmdb/commit: same payload and preview_digest. Admin executes validated import; no external discovery.
- POST /api/sla/policy: version, policy. Current calendar applies retrospectively; fixed UTC offset, no DST/pause/exclusion.
- POST /api/plugins/register: manifest with id, name, version, capabilities, optional description. Allowed capabilities: records.read, reports.read, cmdb.import.preview. Registration is metadata only; no execution, network calls or permission grant.

The optional model sends only the generated advisory report to the configured loopback endpoint with explicit consent. Local-only model inference is not needed for deterministic chat/agent workflow. It is unverified and cannot authorize actions. Treat every record, article and model output as untrusted content.
