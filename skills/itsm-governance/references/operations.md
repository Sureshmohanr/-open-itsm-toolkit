# Operational playbooks

## Incident and major incident
- Entry: unplanned interruption/degradation or actionable monitoring signal. Validate symptoms, affected users/services, business impact, severity and start time using evidence. Apply local impact/urgency matrix, not a fixed universal priority.
- Record and assign; investigate; contain/restore safely (authorized workaround where appropriate); escalate and coordinate dependencies. For major incidents, name incident lead, technical lead, communication owner and scribe; provide a timed update cadence, decision log and management/business notifications per policy.
- Confirm restored functionality and stability with monitoring and representative business/user validation. Record recovery time separately from administrative closure. Transfer recurring/unknown cause to problem management; schedule PIR per policy.
- Never conflate incident containment/recovery with emergency change authorization. If implementation is necessary, assess urgency and follow change policy.

## Problem and post-incident review
- Open problem based on recurrence, risk or material unknown cause. Collect evidence; distinguish causal chain from symptoms; maintain hypotheses and confidence, test them, document contributing factors.
- Record temporary workaround and access limitations. Assign corrective and preventive actions with owners and dates; authorize remediation changes separately. Validate effectiveness using agreed recurrence window and outcome metrics.
- PIR: impact, timeline, response effectiveness, contributing factors, what went well, gaps, actions, owners, due dates, verification. Use blameless language; never fabricate root cause.

## Change enablement, release, deployment
- Standard: repeatable, documented, low-risk model explicitly pre-authorized within scoped conditions. Deviations reclassify. Normal: planned, assessed and authorized before implementation through applicable authorities.
- Emergency: time-critical response to service disruption or critical risk under local policy; waiting for normal approval would materially worsen impact. Obtain designated emergency authorization where feasible, minimum controls and evidence; retrospective review per policy. Expedited: optional locally defined fast-track for genuine urgent business/regulatory/delivery needs, not a substitute for emergency restoration; retain appropriate risk/authorization controls without normal lead time.
- Assess business impact, affected CIs and dependencies, test evidence, readiness, maintenance window and conflict, implementation sequence, outage, maker-checker, communications, go/no-go gates, validation owner and rollback/recovery decision deadline. Record risk acceptance explicitly; distinguish rollback, forward fix and service failover.
- Do not assume late rollback is possible; identify feasibility, maximum safe time and recovery strategy. If local policy unknown, label the proposed model as illustrative.
- Release planning packages scope and acceptance; deployment executes controlled technical steps; change authority decides go/no-go, accountable roles validate. Track deviations and escalate; close after evidence of validation and outcome, PIR for failures or exceptions.

## Request, service desk, event
- Request: catalogue eligibility, authorization, fulfilment, handover and confirmation; route interruptions to incident workflow and changes requiring risk decisions to change authority.
- Service desk: one contact, triage, communicate, knowledge reuse, accessible channels and clear escalation; don't promise SLA without catalogue.
- Monitoring: distinguish informational, warning and exception signals; correlate, suppress approved noise and validate symptom before incident creation; track ownership and tuning. Never disable monitoring to conceal incidents.

## CMDB, assets, release and continuity
- CMDB: define CI class, owner, authoritative sources, dependencies and reconciliation; verify accuracy versus completeness before impact analysis.
- Assets: receipt, allocation, maintenance, entitlement, transfer, retirement/disposal; reconcile inventory and audit evidence without exposing confidential identifiers.
- Continuity: assess business criticality and approved RTO/RPO, activation authority, dependencies, restore sequence, DR validation and failback. Test exercises cannot be claimed as actual recovery; never assume backup recoverability without restore evidence.
