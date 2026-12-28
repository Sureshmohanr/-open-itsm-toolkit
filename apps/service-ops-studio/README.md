# ServiceOps Studio

**Independent, local-first service operations and assurance workbench**

Version 0.1.0 · Maintainer: Suresh Mohan · Experimental, single-user demonstration.

ServiceOps Studio connects service operations records, evidence completeness, dependency impact, schedule conflicts and advisory findings in one workspace. It is newly authored and uses fictional examples. It is not a production ITSM platform or an ITIL-certified product.

## Quick start

Python 3.10+ recommended. No third-party runtime packages, API key, or internet connection required.

```sh
python app.py --seed
```

Open http://127.0.0.1:8765 in a modern browser **on the same computer**. Use `python app.py` without `--seed` for an empty first-run database. `--db path/to/demo.sqlite3` selects a different database. Stop with Ctrl+C. The persistent SQLite file is local; back it up while the server is stopped. Never publish database files.

## Working workflows

- 25 typed record modules: incidents, requests, problems, changes, releases, deployments, assets, configuration items, service catalog, knowledge, events, security issues, risks, suppliers, contracts, licenses, budgets, continuity, improvements, projects, capacity/availability, service levels, access, tasks, and freezes.
- Create, view, search, edit eligible records, record lifecycle transitions and rationale; optimistic version check on edits/transitions.
- Change readiness: seven evidence inputs, named owner, valid planned window, at least one linked impact record, timezone-aware recovery deadline, optional class-specific evidence, overlapping affected scope and approved freezes. Approval and implementation transitions block on missing inputs/conflicts. This checks declared evidence, not actual artifacts or reviewer authority.
- Directed dependency/impact exploration with paths and cycle protection; change calendar and auditable record linking.
- Dashboard counts, overdue items, critical priorities and blocked changes; filtered JSON export.
- Twelve read-only specialist advisers: triage, change, impact, SLA, problem, knowledge, asset, leadership, security, improvement, release, vendor. They use deterministic records/findings; keyword match, completeness checks, paths and exact-title counts are not trained prediction models.
- Optional local model explanation, explicitly enabled per run. No writes or tool execution from model output.
- 200 most recent operational audit events in UI and JSON export. SQLite history is not immutable or tamper-proof.

## Demonstration walkthrough

1. Seed the app and open Operations overview. Inspect a deliberately overdue incident.
2. Open the two scheduled sample changes. Click Check readiness and observe missing evidence and overlapping impact. Open Trace impact to see connected downstream service.
3. Create an approved freeze with owner, reason and a window; a matching change will be blocked. A freeze with no linked scope is global in this demonstration. For scoped freezes, link affected records before approval.
4. Enter change readiness fields and recovery deadline (ISO date-time with timezone), move conflicting planned windows, attach an affected service or CI with an affects link, and record review rationale. Recheck until all blockers are cleared. Human reviewers still validate contents.
5. In Advisers, choose Change readiness and conflicts, run the read-only check, export the findings. Other specialists use records, not external sources.
6. Inspect Audit history.

## Optional local AI

Install and start a trusted, locally hosted Ollama service separately, download an appropriate **local** model according to its license, then:

```sh
python app.py --seed --local-model YOUR_INSTALLED_LOCAL_MODEL
```

The local adapter sends only the generated findings report to a fixed localhost endpoint, after explicit checkbox consent. It disables proxy use and redirects; it is not a guarantee that an incorrectly configured local model service will never forward data. Verify local-only inference and network policy. Use fictional data. Model text is displayed as unverified advice, cannot approve or modify anything, and has no tools. Default is disabled; no model weights or external services are bundled. Adapter tested with a simulated response, not live inference. Documented reference: https://docs.ollama.com/api/chat.

## Tests

```sh
python -m unittest -v
node --check web/app.js
python -m py_compile app.py engine.py test_studio.py
```

Node is optional and used only for syntax checking. See TEST_REPORT.md for confirmed checks and remaining UAT. See ROADMAP.md for capability and acceptance gates, and SECURITY.md for deployment restrictions. The companion independent ITSM governance skill is in the parent project's `skills/itsm-governance` directory.

## Architecture and ownership

Browser HTML/CSS/JavaScript → loopback HTTP JSON API → Python rules engine → SQLite. Optional local model receives read-only findings. Source is independently written for this project under the parent project's MIT license, included in standalone bundles. No third-party product code, artwork, branding, screenshots, confidential information, or employer-owned materials are included. No claims of certification, compatibility, or superiority over another product are made.
