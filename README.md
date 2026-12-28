# Open ITSM Toolkit

Independent, dependency-free Python utilities for learning and experimenting with IT service management metrics. This is an early prototype, not a policy engine or production approval system.

## Quick start
Use Python 3.10 or newer. Clone the repository, change into its directory and run:

```python
from itsm_toolkit import incident_priority, change_risk, sla_met, change_success_rate
print(incident_priority(3, 3))  # P1
print(change_risk(2, 2, 3))      # medium
print(sla_met(45, 60))          # True
print(change_success_rate(8, 10)) # 80.0
```

Run tests from the repository root:
```sh
python -m unittest discover -s tests -v
```

## Definitions and limitations
- Impact, urgency and risk inputs use 1=low, 2=medium, 3=high.
- Incident priority maps combined scores 2–3 to P4, 4 to P3, 5 to P2, 6 to P1.
- Illustrative change risk: 3–4 low, 5–7 medium, 8–9 high. Each factor is weighted equally; reversibility risk 3 means hardest to reverse.
- SLA measures elapsed minutes, not business calendars, exclusions or contractual rules.
- Change success rate is successful completed changes / all completed changes × 100; zero denominator returns None.
- All examples are fictional. Organisations must validate and adapt any rules before operational use.

## Contributing
See CONTRIBUTING.md and SECURITY.md. No internal customer data, employer IP, credentials or proprietary documentation may be included.

## AI assistant skill

The [ITSM Governance skill](skills/itsm-governance/SKILL.md) provides independent ITIL 4-aligned guidance across all 34 practices, with operational playbooks and assurance/metrics references. Copy the `skills/itsm-governance` folder into your assistant's supported skills directory or open the SKILL.md and follow the reference links. It is educational guidance, not an official ITIL practice guide or an approval authority.

## ServiceOps Studio

Explore the [independent local service operations workbench](apps/service-ops-studio/README.md): 25 typed operational record modules, change assurance and freeze checks, linked impact paths, calendar, audit history, and 12 read-only advisers with optional local-model explanations. Experimental single-user demonstration with synthetic data only.
