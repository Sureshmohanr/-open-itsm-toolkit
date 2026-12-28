# Validation report · v0.2.0 · 28 December 2026

## Integrated local test evidence

244 Python unit and HTTP integration tests passed in the full integrated run. Python compilation and Node syntax checks passed. Exact output: [TEST_RESULTS.txt](TEST_RESULTS.txt).

| Suite | Tests |
|---|---:|
| Previous integrated release | 137 |
| Governance policy, CAB, import and manifest | 30 |
| Intelligence, catalogue and signals | 28 |
| Authentication and roles | 16 |
| Business calendar | 7 |
| Protected HTTP API | 8 |
| Governance HTTP API | 9 |
| Intelligence HTTP API | 9 |
| **Total** | **244** |

## Hosted validation

The [first hosted candidate run](https://github.com/Sureshmohanr/-open-itsm-toolkit/actions/runs/52271745669) passed all three jobs. Inspection showed the portal screenshot could be captured before the asynchronous request confirmation, so the browser test was strengthened to wait for the actual submitted receipt and the requester's own record; the requester-only screen also hides the staff record-create control.

The [corrected candidate run](https://github.com/Sureshmohanr/-open-itsm-toolkit/actions/runs/52272106520) passed all three jobs:

- 244 Studio unit/API tests and 7 root toolkit tests (**251 total**).
- Real Chromium baseline and protected UI tests: login/logout, citations, advisory plan, workflow designer, CMDB preview/commit, SLA calendar, manifest registry, confirmed requester receipt, viewer restriction, mobile overflow and zero external UI requests.
- Docker Linux build and anonymous synthetic smoke under host networking, confirmed non-root UID 10001. Protected container bootstrap was not tested; protected mode was separately exercised in host Python/Chromium. Docker Desktop was not tested.

Three actual screenshot images were visually checked and embedded in README. The final workflow removes temporary synthetic screenshot logging. Local runtime lacks a working Chromium executable and Docker daemon; the hosted tests are the evidence for these capabilities.

## Limits

No live AI inference, predictive model calibration, third-party connector execution, live asset discovery, external notifications, full marketplace, DST calendar, SSO/TLS, multi-tenant segregation, independent penetration testing, full SAST or high-volume benchmark was verified. Screenshots are fictional data only. No operational approval or autonomous tool execution via AI. This release is not production certified.
