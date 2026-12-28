# Validation report · v0.1.2 · 28 December 2026

## Local integrated regression tests

137 Python tests passed after integrating all specialist modules:

| Suite | Tests | Focus |
| --- | ---: | --- |
| Existing engine/API | 56 | Records, change controls, dates, links, adviser and HTTP behavior |
| Operations specialist | 30 | Matrix, incident and problem evidence, correlation, due-date cohort including reopened records, read-only scope |
| Governance specialist | 24 | Change class/context, delivery and project evidence, prerequisites, graph cycles, duplicate asset IDs and source citations |
| Independent QA/security | 15 | SQLite concurrency/rollback, seed atomicity, framing/JSON/member validation, malformed GET and bounded local model calls |
| Integration API | 12 | Real HTTP routes, metadata, scoped reports, evidence, invalid routes, origin, rollback and continued writes |
| **Total** | **137** | All passed locally |

Python compilation and Node syntax checks pass. Exact test output in TEST_RESULTS.txt. No real operational data.

## Browser acceptance and visuals

The Playwright Chromium test is expanded to exercise existing workflows plus the real specialist review API and UI: all-record and selected-record review, export, filtering, evidence expansion, source navigation, structured incident fields, and desktop/mobile viewport overflow. Local Chromium executable is unavailable; hosted GitHub Actions validation is used before promoting main. The first hosted run caught an accessible-name issue in the review scope select control ([initial run](https://github.com/Sureshmohanr/-open-itsm-toolkit/actions/runs/52249682844)). Explicit accessible names were added to the shared form-label helper. The [second hosted run](https://github.com/Sureshmohanr/-open-itsm-toolkit/actions/runs/52250118782) passed the unittest and real Chromium desktop/mobile jobs. The browser run also generated three 1440 × 900 screenshots of the actual synthetic demo; the images were verified and added to the README. The temporary screenshot-log export was removed from the final workflow; no application or customer data is transferred.

## Limits

No independent penetration test, full SAST, real device/OS matrix, live local-model inference, enterprise authentication, accessibility certification, high-volume/load testing or production-readiness certification. Read-only rules check declared data rather than verify artifacts or authorize activity. Portfolio due-date measurement is not a contractual SLA. No promise of all bugs eliminated.
