# Capability and development roadmap — 2027

The product direction is evidence-driven service governance, explainable operational assistance, controlled automation and privacy-first deployment. This is a staged plan, not a claim of parity with mature enterprise products.

| Area | Working in 0.1 | Next improvements / acceptance criteria |
|---|---|---|
| Service desk | Typed incident/request/event/task records, assignment text, priority, due date, workflow | Portal, service fulfillment forms, multichannel ingestion, assignment groups, routing, notification & SLA calendars; end-to-end request and ticket tests |
| Major incidents | P1 filter, timeline via audit, triage adviser | Dedicated command room, communications drafts, stakeholder map, incident chronology, MTTR and PIR; fault injection |
| Change governance | Evidence readiness, declaration-level class criteria, windows, dependency and freeze conflicts, heuristic attention score | Configurable policies, maker/checker role enforcement, CAB agenda, blackout exceptions, scenario planning, supporting evidence checks, implementation evidence, rollback triggers, post-implementation review |
| Problem management | Problem and incident records, keyword/duplicate-title review | RCA workbench, known-error linking, incident clustering, action tracking and repeat-incident evaluation |
| Release & deployment | Typed records, calendar, related records and adviser | CI/CD ingest, release trains, environment promotion, artifact provenance and deployment gates |
| Asset & CMDB | Assets, CIs, services, typed directed links, downstream impact | Inventory/discovery agents, reconciliation, ownership, data quality, service maps, topology visualization, endpoint integrations and hardware/software lifecycle |
| Service levels & performance | Due dates, active/overdue and critical counts | Business-hour timers, pause and escalation policies, SLO/error budgets, incident metrics, change failure rate and SLA attainment with tested denominators |
| Knowledge | Article fields and deterministic keyword retrieval | Versioned authoring/review, full text search, scoped retrieval with source excerpts, multilingual self-service and evaluation |
| Supplier / ITAM / finance | Supplier, contract, license, budget records | Renewals, purchase orders, entitlement reconciliation, depreciation, cost allocations, forecasts, audit and procurement controls |
| Security and resilience | Security, risk, continuity records; audit history; local restrictions | Vulnerability import, control mapping, response workflow, DR exercises, immutable external audit and data retention |
| AI and automation | 12 read-only specialists, evidence IDs, optional local explanation | Permission-aware retrieval, evaluation, prompt-injection tests, agent scopes, approval queue, tool registry, explicit policy engine and sandboxed execution; no autonomous production changes |
| Integrations | Internal local HTTP JSON endpoints and JSON exports | Versioned REST/OpenAPI, token scopes, signed webhooks, import/validation, OIDC/SAML, documented connectors, MCP read-only resources, retries/idempotency |
| Experience | Responsive web stylesheet, rule-driven forms | Accessibility and device UAT, role-specific workspaces, self-service, localization, keyboard tests |
| Platform | Single-user loopback Python/SQLite | Multi-user API service, PostgreSQL with migrations, tenant isolation, RBAC, backup/restore, encryption, rate limiting, observability, load tests, HA and hardened deployment |

## Delivered experimental foundations in v0.2.0

Five local roles and session controls, configurable evidence/CAB policy, cited chatbot, fixed advisory agents, published catalogue/request submission, bounded CMDB imports, fixed-offset working calendar, risk signals, declarative manifests, local REST documentation and container packaging. These are foundational, not full enterprise implementations. The roadmap below refers to expanding and hardening those capabilities.

## 2027 milestones

- **Q1: usable governance pilot.** Validate browser UAT, evidence requirements, data model, metrics, workflows, accessible UI and independent public contributors. Add migrations and automated UI tests. Pilot with 5 fictional workflows. No confidential data.
- **Q2: service operations depth.** Expand local access control, catalog/forms, business-calendar SLA policies, import reconciliation, CMDB graph, configurable change policies, knowledge lifecycle and release controls. Verify each role boundary and import failure.
- **Q3: safe intelligence.** Evaluate and expand grounded search with scoped sources, alert/incident clustering, cost/performance metrics, model evaluation set with known answers and injection adversarial cases, permissioned tool registry, review queue. Introduce versioned integrations only after auth is ready.
- **Q4: deployment readiness.** PostgreSQL migration, SSO, tenant isolation, external immutable logs, backups and restoration drills, monitoring, OWASP review, independent penetration test, capacity benchmarks and governance documentation. Publish measured outcomes.

## Proposed value metrics

Measure baselines and pilot outcomes before claiming benefits: time to triage, proportion of changes completing evidence before review, conflict detection precision, false-block rates, repeated incidents, SLA attainment, operator effort, knowledge answer citation accuracy, unsafe model action rate (target zero), cost per assisted workflow. No numerical savings or benchmark superiority claimed yet.

## Intelligent operating model

Keep recommendations separate from authoritative data and explicit human decisions. Agents propose, policy checks constraints, an authorized human approves, and controlled services execute only validated, auditable actions. The current implementation stops at recommendation and an independent manual workflow; it has no automated agent actions or production integration.
