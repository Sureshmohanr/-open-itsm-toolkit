# Assurance, metrics and process design

## Governance controls
- Map accountable service and process owners, requester, technical implementer, reviewer, authorizer and validation owner; preserve segregation of duties and independent evidence where required.
- Record minimum entry/exit criteria, decision authority, evidence links, exception reason/risk acceptance, timestamps, jurisdiction-specific requirements, closure and audit history.
- Separate mandatory local controls from recommended good practice. If evidence is missing, mark not verified; do not call a missing file compliant. For readiness review, examine evidence quality as well as presence.
- For supplier issues, distinguish contracted service commitments from internal targets; confirm escalation and service dependencies. For security, route vulnerabilities through approved security policy; do not disclose exploit details/credentials or override authorization.

## Metrics (illustrative)
| Metric | Calculation / caveats |
|---|---|
| Incident restoration time | Recovery timestamp minus validated start, aggregate median and percentiles; use elapsed or contract business-clock consistently. |
| SLA attainment | Eligible events meeting target / eligible events × 100; define exclusions and denominator; no events = N/A. |
| Change success rate | Successful completed changes / all completed changes × 100; define partial, reverted and cancelled records. |
| Emergency change rate | Emergency implemented changes / all implemented changes × 100; define expedited separately if applicable. |
| Change-caused incident rate | Changes linked to attributable incidents / eligible implemented changes × 100; link evidence and no double counting. |
| Reopen rate | Reopened closed records / applicable closed records × 100; define cohort and observation period. |
| Availability | (Agreed service time − attributable downtime) / agreed service time × 100; disclose exclusion rules. |
| Backlog aging | Age since defined entry; group by status, severity, owner and threshold. |
| Problem actions | Done actions / due actions × 100, supplemented by recurrence and independent effectiveness validation. |
| Asset/CI accuracy | Verified matching records / sampled records × 100; disclose sample method and unresolved discrepancies. |

Report baseline, target, period, sample size, trend, data quality, owner, action and decision. Define all terms locally first. Avoid comparing groups without comparable denominator and time window.

## Continuous improvement
Define problem/outcome; observe baseline; prioritize risk/value/effort; propose a reversible intervention; agree owner/target and test; measure outcome; adjust; document decisions and close only after verified effectiveness.

## Fictional examples
- Checkout is unavailable: incident coordination first; if remedial change is needed, use approved emergency criteria and designated authority.
- Vendor patch due urgently while service is stable: expedited only if a local fast-track policy and objective deadline/risk justify it; otherwise normal planned change.
- Repeated latency after successful restores: investigate through problem management and route approved permanent fix through change enablement.
