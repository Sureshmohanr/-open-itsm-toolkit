![ServiceOps Studio — evidence-driven service operations](docs/images/serviceops-banner.jpg)

# ServiceOps Studio

**Turn service records into actionable, evidence-backed operational decisions.**

ServiceOps Studio is an independent, MIT-licensed, local-first IT service operations workbench. It connects incident, change, asset, configuration and service records; surfaces incomplete evidence and schedule conflicts; and provides read-only specialist advice. Designed for service managers, ITSM practitioners, operational governance teams and developers exploring responsible AI.

[Quick start](#quick-start) · [Try a real workflow](#try-a-real-workflow) · [Capabilities](#what-you-can-do-today) · [Specialist review center](#specialist-review-center) · [Architecture](#architecture) · [Roadmap](ROADMAP.md) · [Contribute](#contribute)

**v0.2.0 · 25 record types · 12 deterministic advisers · 2 specialist review engines · Python standard library runtime · MIT**

[![Repository tests](https://github.com/Sureshmohanr/-open-itsm-toolkit/actions/workflows/test.yml/badge.svg)](https://github.com/Sureshmohanr/-open-itsm-toolkit/actions/workflows/test.yml)

> **Start here:** This is a working local demonstration with optional protected multi-account mode for fictional or synthetic data, not a production ITSM replacement. No sign-up, API key or cloud service is required. Optional local AI explanation is separate from the rule engine. No AI can approve or execute operational changes.

## v0.2.0 — protected local workspace and intelligent service operations

- **Protected workspace:** administrator bootstrap, five roles, session isolation, CSRF and requester-only portal. Anonymous local demo remains available with a separate database.
- **Workflow designer:** configure required evidence and CAB quorum; votes bound to record/version/context. Existing change controls remain mandatory.
- **Grounded chatbot and agent coordinator:** retrieve published knowledge with citations and assemble fixed read-only specialist plans; optional local-model suggestions require consent.
- **Service portal:** browse published offerings, preview and explicitly submit open requests; requester sees only own request status.
- **CMDB/asset import:** validated bounded JSON import, preview digest, duplicate/reference/cycle checks, atomic commit. No live asset discovery.
- **Service levels and risk:** working-hour calendar, declared targets, escalation candidates, transparent exposure scores and trend counts; not predictive AI or contractual SLA measurement.
- **Integration and packaging:** local REST API, declarative manifest registry without execution, Dockerfile for Linux host-network deployment.

### Actual screenshots from the verified Chromium run

**Cited ITSM chatbot** — exact knowledge record and excerpt with source navigation.

![Chatbot retrieving a fictional troubleshooting article with evidence citation](docs/images/studio-chatbot-v020.jpg)

**Human-controlled agent workspace** — fixed specialist steps, record-backed findings, no autonomous action.

![Agent workspace showing the incident response plan and cited source records](docs/images/studio-agent-workspace-v020.jpg)

**Self-service portal** — requester sees a published offering and their own submitted request.

![Requester portal with confirmed synthetic service request and status](docs/images/studio-service-portal-v020.jpg)

All three images are actual 1440 × 900 screenshots of the synthetic test workspace, not mockups.

See [API and role boundaries](docs/API.md), [local deployment](docs/DEPLOYMENT.md), [security](SECURITY.md) and [release assurance](RELEASE_ASSURANCE.md). This remains an experimental local-first project, not a full enterprise ITSM replacement.

## See the workspace

![Actual seeded operations overview showing 26 fictional records, one overdue item, one critical item and two blocked changes](docs/images/studio-overview-v012.jpg)

*Actual screenshot from the Chromium validation run using synthetic demo data. Counts are examples, not customer outcomes.*

## Why this project exists

Good service governance requires more than creating tickets. A change may have incomplete recovery evidence, dependencies across services, overlapping work or an active freeze. An incident may not have a named owner or an overdue action may get lost in a queue.

Studio brings the relevant records, checks and operational context into one local workspace. It is built to make decisions inspectable, rather than asking users to trust an opaque score or AI answer.

| If you need to… | Studio helps you… |
| --- | --- |
| Review a change before implementation | Find declared evidence gaps, check planned windows and trace downstream impact. |
| See what requires attention | Surface critical records, overdue work and blocked changes. |
| Understand service dependencies | Follow directed asset, CI and service relationships. |
| Prepare a service review | Retrieve record-backed findings and export advisory reports. |
| Explore AI without a subscription | Use deterministic specialists offline; optionally enable a trusted local model. |
| Learn or extend ITSM workflows | Use a small, inspectable codebase, synthetic data and automated tests. |

## Quick start

**Requirements:** Python 3.10+ and a modern browser on the same computer. Git is needed only for cloning. The runtime uses the Python standard library; no pip install is required.

```bash
git clone https://github.com/Sureshmohanr/-open-itsm-toolkit.git open-itsm-toolkit
cd open-itsm-toolkit/apps/service-ops-studio
python app.py --seed
```

Open **http://127.0.0.1:8765**. To start an empty workspace on first run, omit `--seed`. Choose a separate database with `--db path/to/demo.sqlite3`. Stop the server with Ctrl+C.

**Using a phone?** Browse the source and documentation from GitHub mobile. To run the application, use a computer with Python and a browser; it does not provide a hosted mobile service.

## Try a real workflow

![Change assurance workflow: record evidence, link scope, check readiness, revise blockers or proceed to human review](docs/images/change-assurance.png)

1. Start the seeded application and inspect the overdue synthetic incident on the overview.
2. Open **Change calendar** and review two fictional changes with overlapping windows and common impact.
3. Open a change and choose **Check readiness**. The report explains missing/invalid evidence, overlaps, freezes and an attention score.
4. Add or remove a relationship while the change is open or in review. Use an `affects` link to an asset, configuration item or service; trace downstream impact. Enter required evidence and valid timestamps, then resolve the overlap.
5. Move the change to review and apply the next transition with a rationale. Approval and implementation transitions recheck the rules. Review the contents and authorization independently.
6. Open **Review center**, choose Operations or Governance, select all supported records or one record, and run a review. Inspect source records and export the findings.
7. Run a specialist adviser for keyword-based guidance. Inspect the operational audit history.

The synthetic workspace intentionally contains incomplete data and conflicts. This is a teaching example, not an operational procedure or calibrated risk model.

## What you can do today

| Domain | Working record types |
| --- | --- |
| Service operations | Incident, service request, problem, event, operational task |
| Governance and delivery | Change, change freeze, release, deployment |
| Asset and configuration | Asset, configuration item, license |
| Service performance | Service catalog, service level, capacity and availability |
| Supplier and finance | Supplier, contract, budget |
| Security and resilience | Security issue, risk, access request, continuity |
| Improvement and knowledge | Improvement, knowledge, project |

All 25 types share create, view, search, controlled edit, status transitions, relationship management, rationale and JSON export. They are foundational typed registers, not full implementations of every ITSM practice.

### Specialist review center

![Specialist review center workflow: record evidence, operations and governance checks, findings and human validation](docs/images/specialist-review-flow.png)

Two independent, read-only review engines provide structured evidence gaps, suggested actions and record IDs, with a record-scoped view and JSON export.

| Review area | Implemented checks |
| --- | --- |
| Incident and major incident | Illustrative 3×3 impact/urgency matrix, recorded-priority mismatch, major-incident review candidate, restoration evidence and directly linked or similar incident candidates. |
| Problem management | Declared RCA evidence, known error, correction and effectiveness gaps; directly linked incidents versus similarity candidates. |
| Service operations | Active incident priority and assignment, repeated title groups, measured eligible incident/request due-date cohort, completed met/breached counts, active exceptions and unmeasurable records. |
| Change assurance | Declared class guidance, incident restoration context, existing readiness and calendar blockers, prerequisite cycles and unfinished dependencies. |
| Release, deployment and project | Declared evidence, planned boundaries, explicit prerequisites versus loose associations, unfinished prerequisites and linked changes with existing engine blockers. |
| IT asset and configuration | Duplicate normalized asset tags, missing lifecycle/configuration fields and directional downstream service paths. |

**Actual application screens (fictional data only):**

![Operations review highlighting evidence gaps and suggested actions for a fictional incident](docs/images/studio-operations-review.jpg)

![Governance review showing declared readiness gaps for a fictional change](docs/images/studio-governance-review.jpg)

**How to use:** Open Review center, select a review area and optional record, run the review, filter by name or evidence gap, expand evidence details, open cited source records, or export the structured JSON. The operations review is scoped to incidents, requests and problems; the portfolio measurements are available for all supported records. Governance review covers changes, releases, deployments, projects, assets and CIs.

Incident records accept optional impact/urgency (high, medium, low), impact evidence and restoration validation; problem records accept optional RCA evidence, corrective-action owner and effectiveness validation. The matrix and due-date measurements are illustrative, not organizational priority policy or contractual SLA. Correlation is not causation, and a clear checklist is not approval. The operations report returns up to 50 prioritized detail rows, while portfolio metrics include all eligible records.

See [release review and defect register](RELEASE_ASSURANCE.md) for multidisciplinary ownership, resolved bugs and outstanding product controls.

### Change assurance and operational intelligence

- Seven declared evidence inputs, a named owner, planned window, relevant affected scope and a timezone-aware recovery deadline.
- Optional change class with additional emergency/expedited criteria.
- Checks for overlapping non-terminal changes with shared affected assets, CIs or services; approved/in-progress freeze windows (unscoped freezes are global in this demo).
- Directed dependency paths, cycle protection and transparent, uncalibrated attention factors.
- Recheck before approval and implementation; protected change and freeze links require return to review.
- Dashboard counts, priority and due-date exceptions, calendar, record-linked findings and recent audit history.

These checks validate declared values, not evidence artifacts, operational impact completeness, role identity or organizational approval authority. They do not infer a change is safe.

### Twelve specialist advisers

Incident triage · Change assurance · Dependency impact · Service levels · Problem investigation · Knowledge retrieval · Asset/CI quality · Leadership briefing · Security review · Continual improvement · Release readiness · Supplier review.

Advisers work with the current stored records and cite record IDs. They use deterministic keyword retrieval, rules and simple counts; they never execute changes. See [the adviser playbook](ADVISER_PLAYBOOK.md).

### Optional local AI

Install and run a trusted local Ollama instance separately, with a locally installed model whose license permits your use. Then:

```bash
python app.py --seed --local-model YOUR_INSTALLED_LOCAL_MODEL
```

Explicitly opt in in the advisers view before sharing the generated findings with the configured loopback model. Ensure the model service cannot forward data to external providers. No weights or AI subscriptions are bundled; the adapter is mock-tested, not live-inference validated. See [security restrictions](SECURITY.md).

## Architecture

![Local-first architecture: browser, loopback HTTP API, rules engine, SQLite, read-only findings and optional local model](docs/images/architecture.png)

| Component | Implementation |
| --- | --- |
| Interface | Original HTML/CSS/JavaScript, responsive stylesheet |
| API | Python loopback HTTP JSON endpoints |
| Rules | Deterministic validation, state transitions, graph traversal and findings |
| Specialist review | Read-only operations and governance reports, evidence IDs and structured findings |
| Storage | Single local SQLite database; operational audit history |
| AI | Optional local model explanation with explicit opt-in, no model tools |
| Development | Python unittest, Node syntax check, optional real Chromium smoke test |

The browser does not load a CDN, remote UI libraries or model weights. Data is stored locally in plaintext. The server is intentionally a single-instance, loopback-only workspace. See [SECURITY.md](SECURITY.md) before running.

## Project maturity and roadmap

| Available now | In development / planned |
| --- | --- |
| Typed registers, controls, published catalogue and request submission | Full service desk, routing, fulfillment workflows and notifications |
| Linked scope, CMDB import preview/commit, local manifest registry | Live inventory discovery, reconciliation, external connectors, versioned API |
| Rule-based advisers, cited retrieval, bounded read-only agent plans | Evaluated model-based retrieval, permissioned tools, approval queue for agent actions, MCP |
| Local SQLite demo and protected five-role accounts | SSO, tenant isolation, encryption, hardened remote deployment |
| Due-date cohort, fixed-offset work calendar, correlation and RCA evidence | Contractual SLA pause/exclusion, DST, calibrated risk models |
| Advisory delivery and asset/CI checks, configurable evidence gates and CAB | Verified evidence, full release/deployment workflow, reconciliation and impact |

The [2027 roadmap](ROADMAP.md) defines acceptance criteria and proposed business-value metrics. We welcome specific use cases and reproducible issues instead of promising unmeasured savings.

## Development and verification

```bash
python -m unittest -v
python -m compileall -q .
node --check web/app.js
```

Optional browser acceptance test for contributors (requires Playwright and its Chromium download):

```bash
python -m pip install playwright
python -m playwright install chromium
python browser_smoke.py
```

See [test report](TEST_REPORT.md), [local test output](TEST_RESULTS.txt) and [GitHub Actions](https://github.com/Sureshmohanr/-open-itsm-toolkit/actions). Runtime dependencies remain standard-library only.

## Contribute

New contributors are welcome. Start with [contributor guidance](https://github.com/Sureshmohanr/-open-itsm-toolkit/blob/main/CONTRIBUTING.md) or a small test, documentation or issue reproduction. To propose a feature, describe the operational problem, expected behavior, synthetic example and acceptance tests. See [the capability roadmap](ROADMAP.md) for prioritized work.

- [Report a bug or suggest a feature](https://github.com/Sureshmohanr/-open-itsm-toolkit/issues)
- [Code of conduct](https://github.com/Sureshmohanr/-open-itsm-toolkit/blob/main/CODE_OF_CONDUCT.md)
- [Security policy](SECURITY.md). Report sensitive vulnerabilities privately.
- [Companion ITSM governance skill](https://github.com/Sureshmohanr/-open-itsm-toolkit/blob/main/skills/itsm-governance/SKILL.md)

Maintained by **[Suresh Mohan](https://github.com/Sureshmohanr)**. Source and independently authored images are included under the [MIT license](LICENSE). No third-party product code, proprietary material, employer-owned information or confidential customer data. This repository is not an official ITIL publication or certified product.
