<p align="center">
  <img src="docs/images/serviceops-banner.jpg" alt="ServiceOps Studio — evidence-driven service operations" width="100%">
</p>

<h1 align="center">ServiceOps Studio</h1>
<p align="center"><strong>Move from reactive ticket handling to evidence-backed service decisions.</strong></p>

<p align="center">
  <img alt="Version 0.2.0" src="https://img.shields.io/badge/version-0.2.0-0E7490?style=for-the-badge">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-2563EB?style=for-the-badge&logo=python&logoColor=white">
  <img alt="MIT license" src="https://img.shields.io/badge/license-MIT-16A34A?style=for-the-badge">
  <img alt="Local-first" src="https://img.shields.io/badge/local--first-no%20paid%20API-7C3AED?style=for-the-badge">
</p>

<p align="center">
  <a href="https://github.com/Sureshmohanr/-open-itsm-toolkit/actions/workflows/test.yml"><img alt="Repository tests" src="https://github.com/Sureshmohanr/-open-itsm-toolkit/actions/workflows/test.yml/badge.svg"></a>
  <a href="https://github.com/Sureshmohanr/-open-itsm-toolkit/actions/runs/52272795318"><img alt="Source release verified" src="https://img.shields.io/badge/source%20release-244%20Studio%20tests%20passed-16A34A"></a>
</p>

**ServiceOps Studio is an independent, MIT-licensed, local-first workbench for IT service management (ITSM) and responsible AI experimentation.** It links service records, helps uncover missing evidence, and produces traceable specialist findings without a required cloud service or AI subscription.

[Problem & value](#the-problem) · [Who it helps](#who-is-it-for) · [Quick start](#quick-start) · [Visual tour](#product-tour) · [Capabilities](#capabilities) · [Support & contribute](#support-this-project)

> [!IMPORTANT]
> Working early-stage learning project, not a production ITSM replacement. Use fictional or synthetic data only. No adviser, chatbot or agent independently authorizes or executes changes.

## The problem

Operational decisions often depend on information scattered across tickets, knowledge articles, change schedules and asset inventories. A service manager may need to find out **what is affected, what is missing, who should review it, and what needs attention** before an action can be considered.

A chatbot that supplies a confident answer without evidence can make this problem worse. More tickets alone don't give a team a reliable, accountable decision.

Studio explores a different approach: **connect operational context, surface review gaps, and keep people in control.**

![Original explanatory graphic: collect linked records, review evidence and decide with human accountability](docs/images/value-map-v020.png)

### What value will I get?

| Common challenge | What you can do in Studio | Practical output |
| :--- | :--- | :--- |
| Incident queue is difficult to prioritize | Review impact, urgency, due dates and assignments | Structured triage findings |
| Change readiness takes repeated manual checks | Assess declared evidence, overlap, freeze and dependency conflicts | Readiness report and review blockers |
| Problem records lack follow-through | Inspect recurring incidents, RCA and corrective-action evidence | Traceable investigation gaps |
| Knowledge is hard to find | Ask the local chatbot about published guidance | Source-backed excerpts with record references |
| Asset and service relationships are unclear | Preview validated CMDB imports and trace affected scope | Import validation and linked impact paths |
| Unreviewed AI advice is risky | Use fixed, read-only agent plans and explicit human decisions | Inspectable recommendations, not automated approvals |

These are intended practical benefits, not measured time or cost savings. Future pilots should measure review completeness, reproducibility and time needed for synthetic tasks.

## Who is it for?

![Original audience infographic for service managers, incident and problem managers, change governance, asset and CMDB staff, developers and learners](docs/images/audience-map-v020.png)

- **IT service managers and service delivery leads:** prioritize active work and support service reviews.
- **Incident, major incident and problem managers:** explore triage, restoration evidence and recurring-incident candidates.
- **Change, release and governance managers:** inspect readiness, conflicts, dependencies and CAB evidence.
- **Asset and configuration managers:** explore import quality and asset-to-service relationships.
- **Developers, automation engineers and AI practitioners:** extend a small, testable local codebase.
- **ITIL learners, educators and students:** practice evidence-driven scenarios with synthetic examples.

**Not sure where to begin?** Read the [four practical use cases](docs/USE_CASES.md) or start with the seeded demo below.

## Quick start

**Requirements:** Python 3.10+ and a browser on the same computer. The application uses the Python standard library; no runtime package install or paid AI API is required.

```bash
git clone https://github.com/Sureshmohanr/-open-itsm-toolkit.git open-itsm-toolkit
cd open-itsm-toolkit/apps/service-ops-studio
python app.py --seed
```

Open **http://127.0.0.1:8765**. The local demo contains intentionally incomplete synthetic records and overlapping fictional change windows. Stop with Ctrl+C.

> [!TIP]
> In your first 10 minutes, inspect the seeded incident, run an operations review, open a change readiness report, then ask the chatbot about the demo portal timeout. Try the incident agent goal. This is a suggested exploration sequence, not a measured completion time.

On a phone? Browse the documentation and screenshots on GitHub mobile. The application runs locally on a computer with Python and a browser; it is not a hosted mobile service.

### Protected mode

```bash
python app.py --protected --db studio-protected.sqlite3 --seed
```

First boot prompts you to create an administrator username and password. There are no default credentials. Choose a separate protected database; it cannot be reopened as anonymous demo mode.

| Role | Access |
| :--- | :--- |
| Administrator | User management, policies, calendar, imports and approved controls |
| Operator | Records, relationships and review requests; no approval transition |
| Approver | Review decisions and allowed review/approval transitions; no record edits |
| Viewer | Staff read-only access |
| Requester | Published catalogue and own request status only |

### Docker (Linux local-only)

```bash
docker build -t serviceops-studio:0.2.0 .
docker volume create studio-data
docker run --rm -it --network host -v studio-data:/data serviceops-studio:0.2.0 --protected --seed
```

Linux image build, non-root UID and anonymous demo container smoke were verified. Protected mode was separately verified using host Python/Chromium; protected container bootstrap and Docker Desktop host networking remain untested. [Deployment guide](docs/DEPLOYMENT.md).

## Product tour

Explore the real interface before installing. Each screenshot below was captured from the synthetic validation workspace; none is a generated UI mockup.

### Operations dashboard

![Actual seeded operations dashboard](docs/images/studio-overview-v012.jpg)

**See what needs attention**: active records, overdue work, critical incidents and blocked changes. The overview uses the same operational data as the specialist review engines.

### Grounded ITSM chatbot

![Actual chatbot with a fictional knowledge record and cited source](docs/images/studio-chatbot-v020.jpg)

Ask a question and retrieve excerpts from published local knowledge. The source record is visible; uncertain or missing evidence is not invented. Optional, separately configured local language model explanations require explicit consent.

### Human-controlled agent workspace

![Actual incident-response agent plan with source references](docs/images/studio-agent-workspace-v020.jpg)

Six fixed specialist workflows organize review for **incident**, **problem**, **change**, **service**, **portfolio** and **knowledge** goals. Agents return findings and suggested checks, not operational commands.

### Change and governance review

![Original change assurance diagram: check evidence and scope, then review blockers before human decisions](docs/images/change-assurance.png)

![Actual change governance report showing missing declared controls](docs/images/studio-governance-review.jpg)

Review evidence, assess readiness and identify dependency or calendar conflicts. In protected mode, configurable CAB decisions use distinct reviewers, revision-bound votes and explicit state transitions.

### Self-service portal

![Actual requester view with submitted fictional service request](docs/images/studio-service-portal-v020.jpg)

Browse published offerings, preview a request, explicitly confirm submission, and track your own request status. Requesters cannot access internal staff records.

<details>
<summary><strong>See the service operations review and specialist decision flow</strong></summary>

![Actual incident and service operations review](docs/images/studio-operations-review.jpg)

![Specialist review and human validation flow](docs/images/specialist-review-flow.png)

</details>

*All application screenshots are from verified Chromium runs with synthetic records. They are not customer data or generated product mockups.*

## Capabilities

### 🟦 Service operations

Incident, service request, problem, event and operational task records; priority and due-date exceptions, illustrative triage, RCA evidence, linked incident candidates, review reports and audit history.

### 🟩 Change, release and delivery governance

Change, change freeze, release, deployment and project records; configurable workflow evidence, readiness and calendar conflict analysis, dependency checks, CAB separation and version-bound decisions.

### 🟨 Asset, configuration and service context

Asset, configuration item, license and service records with published catalogue offerings; validated bounded CMDB import, preview digest and all-or-nothing commit, normalized identity checks and linked impact paths.

### 🟪 Knowledge, service management and improvement

Knowledge, service level, capacity and availability, continual improvement; published article retrieval, deterministic agents, business-hours calendar with fixed UTC offset and escalation candidates.

### 🟥 Risk, resilience and commercial oversight

Security, risk, continuity, access request, vendor, contract and budget registers; transparent risk signals, review and evidence tracking.

**25 record types · 12 deterministic advisers · 2 structured review engines · 6 agent goals · 5 protected roles.** These are typed foundational registers, not complete implementations of every ITSM practice. See the [detailed user guide](docs/USER_GUIDE.md) and [adviser playbook](ADVISER_PLAYBOOK.md) for exact scope.

## Responsible AI and security

| Implemented | Deliberate limits |
| :--- | :--- |
| Scoped knowledge retrieval with record IDs and excerpts | No guarantee against all prompt injection; validate every source |
| Fixed specialist agents and transparent heuristics | No autonomous production changes or calibrated prediction |
| Optional local-model explanation with consent | Live model inference not validated; no cloud model required |
| Local authentication, session CSRF, role authorization and CAB gates | No SSO, TLS, tenant isolation, encryption at rest or internet exposure |
| Local REST API and declarative plugin manifest registry | No downloaded or executed plugins, live discovery, external integrations or notifications |

The server listens only on loopback and rejects foreign origins. SQLite records are plaintext. Read the [security boundaries](SECURITY.md) before operating; do not use real employer or customer records.

## Architecture

![Local-first architecture diagram](docs/images/architecture.png)

```mermaid
flowchart LR
    U[Browser] --> H[Local HTTP API]
    H --> R[Role and session checks]
    R --> P[Workflow and CAB policy]
    R --> I[Knowledge and specialist reviews]
    P --> D[(SQLite records and audit)]
    I --> D
    I -. explicit consent .-> M[Optional loopback model]
    I --> A[Evidence and advisory report]
    A --> U
    classDef user fill:#dbeafe,stroke:#2563eb,color:#172554
    classDef gov fill:#d1fae5,stroke:#059669,color:#064e3b
    classDef ai fill:#ede9fe,stroke:#7c3aed,color:#2e1065
    class U,H user
    class R,P,D gov
    class I,M,A ai
```

| Layer | Components |
| :--- | :--- |
| Application | `app.py`, browser UI under `web/` |
| Operational engine | `engine.py`, `ops.py`, `governance.py` |
| Governance and intelligence | `governance_next.py`, `intelligence.py`, `service_levels.py` |
| Security | `auth.py`, role-aware HTTP routes |
| Verification | `test_*.py`, `browser_smoke.py`, `browser_next.py`, GitHub Actions |
| Deployment | `Dockerfile`, [REST API guide](docs/API.md), [local deployment guide](docs/DEPLOYMENT.md) |

## Quality and testing

The independently verified source release at [commit c84a6cf](https://github.com/Sureshmohanr/-open-itsm-toolkit/commit/c84a6cf7d933a2f59b34a14b72f74555a479ebde) passed **244 Studio tests plus 7 separate toolkit tests (251 total)**, real desktop/mobile Chromium and Linux non-root container smoke. The 244 Studio tests can be run from the application directory; the 7 toolkit tests run from the repository root.

```bash
python -m unittest discover -v
python -m compileall -q .
node --check web/app.js
```

Browser acceptance additionally requires Playwright and an installed Chromium browser; CI installs them. See [test report](TEST_REPORT.md), [raw test output](TEST_RESULTS.txt) and [multidisciplinary release assurance](RELEASE_ASSURANCE.md). See the current workflow status above for subsequent commits.

## Roadmap

| Stage | Direction |
| :--- | :--- |
| 🟢 Working foundations | Typed service records, local roles, structured reviews, CAB, chatbot, agents, service portal, CMDB import |
| 🟡 Next | Expanded request fulfillment, service-level clock policies, evaluated grounded AI, improved accessibility, inventory reconciliation |
| 🔵 Future | External connectors, live discovery, calibrated analytics, SSO, tenant isolation and hardened deployment |

The [2027 roadmap](ROADMAP.md) includes acceptance criteria and suggested value measurements. Contributions addressing specific reproducible gaps are welcome. See the [detailed user guide](docs/USER_GUIDE.md) for step-by-step operational workflows.

## Support this project

![Original contribution infographic: try the demo, report issues, improve the project and share with peers](docs/images/community-map-v020.png)

**Let's build a better evidence-driven service operations workbench together.** You don't have to be a programmer to make a useful contribution.

| How to help | Your next step |
| :--- | :--- |
| ⭐ Support discovery | Star the repository if it helps you, or share it with an ITSM or developer colleague. |
| 🧪 Try and give feedback | Run the fictional demo and tell us what worked or what needs improvement. |
| 🐛 Report a bug | Include reproducible steps, expected behavior and a synthetic example. |
| 📝 Contribute expertise | Improve an ITSM scenario, review criterion, accessibility or documentation. |
| 💻 Contribute code | Pick a bounded feature, add tests and submit a focused pull request. |

[Open an issue](https://github.com/Sureshmohanr/-open-itsm-toolkit/issues/new) · [Contributor guide](../../CONTRIBUTING.md) · [Community guide](docs/COMMUNITY.md) · [Roadmap](ROADMAP.md) · [Code of conduct](../../CODE_OF_CONDUCT.md) · [Security policy](SECURITY.md)

Never share employer-owned code, customer records, credentials or confidential information. Only original contributions and fictional examples are welcome.

Created and maintained by **[Suresh Mohan](https://github.com/Sureshmohanr)**. Independent project, not affiliated with any commercial ITSM vendor or ITIL certification body. Source and original illustrations are provided under the [MIT license](LICENSE).
