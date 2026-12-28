![ServiceOps Studio — evidence-driven service operations](apps/service-ops-studio/docs/images/serviceops-banner.jpg)

# Open ITSM Toolkit

**Independent tools for evidence-driven IT service operations, governance and responsible AI.**

This repository is maintained by Suresh Mohan. It combines a local service operations workbench, reusable Python metric utilities and an ITSM governance skill so practitioners and developers can explore service management without subscriptions or proprietary data.

[![Tests](https://github.com/Sureshmohanr/-open-itsm-toolkit/actions/workflows/test.yml/badge.svg)](https://github.com/Sureshmohanr/-open-itsm-toolkit/actions/workflows/test.yml)

## The problem we are solving

Service operations teams often have to piece together tickets, change windows, asset context and knowledge before they can decide what requires attention. This toolkit explores how transparent review rules and source-backed assistance can make that process easier to inspect, without requiring a paid AI API.

![Collect linked context, review evidence and decide with human accountability](apps/service-ops-studio/docs/images/value-map-v020.png)

**Who can benefit?** Service delivery leads, incident and problem managers, change and release reviewers, asset and configuration managers, AI developers and ITSM learners.

[See the target audiences](apps/service-ops-studio/README.md#who-is-it-for) · [Explore four practical use cases](apps/service-ops-studio/docs/USE_CASES.md)

## Explore the projects

| Project | What to expect | Start here |
| --- | --- | --- |
| **ServiceOps Studio** | Local workspace with 25 typed registers, change readiness, freeze checks, dependency impact, calendar, 12 deterministic advisers, operations and governance review engines, protected local roles, CAB votes, cited chatbot, read-only agent plans, service portal, working-hours targets, CMDB import and optional local AI. | [Quick start and visual guide](apps/service-ops-studio/README.md) |
| **ITSM Toolkit** | Dependency-free Python utilities for incident priority, change-risk examples, elapsed SLA checks and change success rates. | [Python usage](#python-metric-utilities) |
| **ITSM Governance skill** | Independent ITIL 4-aligned operational guidance across all 34 practices, with playbooks, metrics and assurance references. | [Skill instructions](skills/itsm-governance/SKILL.md) |

> **Status:** Working early-stage learning and experimentation project. Synthetic data only. Not a production platform, certified ITIL product or approval authority.

## Try ServiceOps Studio

```bash
git clone https://github.com/Sureshmohanr/-open-itsm-toolkit.git open-itsm-toolkit
cd open-itsm-toolkit/apps/service-ops-studio
python app.py --seed
```

Open http://127.0.0.1:8765 on the same computer. Python 3.10+; no API key, cloud service or third-party runtime libraries required.

![Actual operations overview populated with fictional examples](apps/service-ops-studio/docs/images/studio-overview-v012.jpg)

*Actual application screenshot using synthetic demo records.*

### New in v0.2.0: cited chatbot and protected workflows

![Actual cited local chatbot screen](apps/service-ops-studio/docs/images/studio-chatbot-v020.jpg)

[Agent workspace and service portal screenshots](apps/service-ops-studio/README.md#product-tour) · [Protected local deployment](apps/service-ops-studio/docs/DEPLOYMENT.md) · [API and role boundaries](apps/service-ops-studio/docs/API.md)

[Explore Studio's architecture, features and walkthrough](apps/service-ops-studio/README.md) · [Specialist review center](apps/service-ops-studio/README.md#capabilities) · [Roadmap](apps/service-ops-studio/ROADMAP.md) · [Validation](apps/service-ops-studio/TEST_REPORT.md)

## Python metric utilities

From the repository root, use Python 3.10+.

```python
from itsm_toolkit import incident_priority, change_risk, sla_met, change_success_rate

print(incident_priority(3, 3))           # P1
print(change_risk(2, 2, 3))             # medium
print(sla_met(45, 60))                   # True
print(change_success_rate(8, 10))        # 80.0
```

Impact, urgency and risk inputs use 1=low, 2=medium, 3=high. Incident priority combines scores 2–3 P4, 4 P3, 5 P2, 6 P1. Change risk is illustrative, with equally weighted factors (3–4 low, 5–7 medium, 8–9 high; reversibility risk 3 is hardest to reverse). SLA measures elapsed minutes, not business calendars or contractual exclusions. Change success rate is successful completed changes / all completed changes × 100; zero denominator returns None. Validate any rule against your own authorized processes before use.

## Support the project

![Four ways to support: try, report, improve and share](apps/service-ops-studio/docs/images/community-map-v020.png)

If you find this repository useful, please consider starring it, sharing it with an ITSM colleague, trying a synthetic use case, reporting a reproducible issue or submitting an original contribution. Practitioners and non-coders are equally welcome.

[Community guide](apps/service-ops-studio/docs/COMMUNITY.md) · [Report an issue or suggest an improvement](https://github.com/Sureshmohanr/-open-itsm-toolkit/issues/new)

## Quality and participation

```bash
python -m unittest discover -s tests -v
cd apps/service-ops-studio
python -m unittest -v
```

- [Contribution guide](CONTRIBUTING.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Security](SECURITY.md)
- [Issues and feature proposals](https://github.com/Sureshmohanr/-open-itsm-toolkit/issues) · [Project roadmap](ROADMAP.md)
- [MIT license](LICENSE) · [Maintainer profile](https://github.com/Sureshmohanr)

Use fictional examples and reproducible test cases. Do not contribute employer-owned code, confidential operational information, credentials or proprietary documents.
