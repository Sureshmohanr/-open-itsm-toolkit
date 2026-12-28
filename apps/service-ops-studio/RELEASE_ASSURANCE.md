# Multidisciplinary release assurance

## v0.2.0 release

Three independent specialist workstreams: governance/CMDB/change delivery; service operations/knowledge/agents; QA/authentication/security. Integration owns UI, HTTP, SLA calendar, packaging and release gates.

| Finding | Resolution |
|---|---|
| Stale CAB vote could target a newer request after context change | Monotonically versioned CAB request across reviews; CAS and distinct reviewer checks. |
| Protected request fields could throw an uncaught type error | Explicit dictionary validation before requester check. |
| Old portal confirmation could submit edited text during re-preview | Invalidate old preview immediately, capture immutable text, compare before confirmation. |
| Portal submission receipt vanished on refresh | Persistent status message after refresh. |
| UI quorum and plugin example diverged from validation schema | Match quorum range and allowlisted capability. |
| Unauthenticated read could bypass private workspace if reopened as demo | Persist protected DB marker and refuse downgrade. |
| Resolved CAB-gated records lacked a direct review reopening path | Allow transition to review so fresh CAB is possible. |
| Browser capture could precede confirmed submission | Explicitly wait for receipt and own record; hide requester staff-create control. |

Publication gate evidence: 244 local tests; 251 hosted unit/API checks, Chromium and Linux container smoke passed in [corrected candidate](https://github.com/Sureshmohanr/-open-itsm-toolkit/actions/runs/52272106520). Actual demo images inspected. No claim of all bugs eliminated or enterprise readiness.

## Historical v0.1.2 assurance

## Scope and objective

Make operational reviews more actionable while preserving the original local-first, synthetic-data, single-user demonstration. A correct release surfaces evidence gaps, cites the actual referenced records, keeps deterministic advice separate from human workflow decisions, and preserves existing behavior. It does not claim ITIL certification or parity with enterprise products.

## Specialist responsibilities and delivery

| Role | Deliverable and acceptance |
| --- | --- |
| Product director / project manager | Scope, ownership, defect register, release gates, documentation, original screenshots, promotion after validation. |
| Developer / integration reviewer | Review center, two GET report routes with coherent read transaction, metadata fields, record filters, source navigation, JSON export. |
| IT service manager / incident manager / problem manager / service-level manager | `ops.py`: priority recommendation, explicit vs candidate correlation, RCA evidence, due-date definitions and rollup. 30 dedicated checks. |
| Change manager / asset-CMDB manager / release and project governance | `governance.py`: class evidence, mandatory vs advisory differences, prerequisites and cycles, quality gaps and service-path citations. 24 dedicated checks. |
| Independent QA / security engineer | Atomic transactions, strict requests, seed rollback, local-model input size, 15 new regression cases; baseline preserved. |
| Integration QA | 12 end-to-end HTTP cases and expanded real browser acceptance for both review categories, scope, export, filter, navigation and mobile viewport. |

These are engineering and simulated domain-review roles, not real organizational approvers. The user remains owner of the public project. No employer data or code is used.

## Defect and improvement register

| ID | Finding | Resolution | Verification |
| --- | --- | --- | --- |
| D01 | Concurrent writer could alter relationship/readiness after validation before a write. | Acquire SQLite write reservation before precondition checks; atomic audit and state changes. | Quality concurrency regression |
| D02 | Seed failure could leave partial synthetic database or overlapping launches could duplicate records. | Atomic seed transaction and rechecked marker, nested savepoints. | Seed failure and competing writer cases |
| D03 | Ambiguous framing, duplicate JSON members or unsupported encodings could make request interpretation inconsistent. | Reject ambiguous headers, non-decimal lengths, duplicate keys and unsupported body encodings. | Invalid request API regression |
| D04 | Malformed HTTP targets or database errors could escape normal GET handling. | Validate origin-form targets and decimal IDs; controlled error handling. | Malformed route and failure tests |
| D05 | Dropped client could produce misleading server traceback after successful processing. | Handle disconnects and timeout during response. | Connection-reset response tests |
| D06 | Optional model request could exceed intended bounded workload. | 128 KiB encoded payload limit; retain 64 KiB response limit and local-only endpoint. | Mocked model payload and response boundary tests |
| D07 | Initial browser validation could not target the review scope selector by its exact accessible name. | Explicit accessible names on shared form controls, preserving visible labels. | Hosted browser retry passed ([run](https://github.com/Sureshmohanr/-open-itsm-toolkit/actions/runs/52250118782)) |
| I01 | Declared incident priority had no evidence-based comparison. | Illustrative matrix and mismatch/major-review candidate; no automatic update. | All nine matrix cells, invalid inputs, scope |
| I02 | Deadline counts lacked an explicit completed cohort and missing evidence handling. | Latest audited completion vs declared due, reopened status, explicit denominator; unmeasurable not inferred. | Boundary, missing evidence, reopen tests |
| I03 | Incident similarity could be confused with causation. | Separate explicit links from normalized-title/component candidates and cite records. | Correlation and read-only checks |
| I04 | Governance had limited delivery/asset gap visibility. | Explicit directed prerequisite traversal, nested cycles, pending changes, asset-tag collisions and service impact. | Delivery, graph, duplicate, read-only tests |
| I05 | Review findings were scattered in individual adviser messages. | Record-scoped Review center, evidence details, filtering, export and source navigation. | Integration checks and browser acceptance |
| I06 | Review output read across multiple DB queries could observe inconsistent external writer changes. | Coherent SQLite read transaction; rollback on exit. | Snapshot/accidental write regression |
| I07 | Overview long module list left blank space; export/search lacked priority or module criteria. | Compact module grid, shared query predicate for filter/export and review navigation. | Browser search, filters and viewport checks |

D = reproducible code defect; I = enhancement/assurance gap. Tests are targeted and do not establish absence of all defects.

## Release gates

1. Source and branch head verified; existing user work retained.
2. All local unit/API tests and syntax/compile checks pass.
3. Run hosted desktop/mobile Chromium on validation branch, inspect output, correct failures.
4. Verify original diagram and actual synthetic screenshots; no misleading claims or private data.
5. Promote only the verified revision to main, using expected-head protection. GitHub Actions remains configured for regressions.

Validation evidence: [initial browser failure](https://github.com/Sureshmohanr/-open-itsm-toolkit/actions/runs/52249682844); [corrected candidate, both hosted jobs passed](https://github.com/Sureshmohanr/-open-itsm-toolkit/actions/runs/52250118782). See the actual synthetic screenshots in the app README.

## Remaining product acceptance gates

- Approved configurable organizational priority and change class policies; evidence-content verification, authorized maker/checker and role/segregation controls.
- Business-hours contractual SLAs, verified recovery timestamps and independent evidence quality; similarity and declared RCA cannot prove causation.
- Full release/deployment gates and exception workflows, real project planning/dependency scheduling, resource budgeting, records lifecycle and inventory imports.
- Authenticated multi-user operation, tenant isolation, encryption, backup/restore drills, performance/load and independent penetration test.
- Local model real inference and safe evaluation; no autonomous approvals, production integrations or tool executions.
- Broader OS/browser and accessibility UAT, measured business value with actual consented data in an authorized environment.

These are planned, not claimed implemented in the current release.
