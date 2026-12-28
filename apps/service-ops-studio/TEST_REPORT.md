# Validation report — 28 December 2026

Environment: Python 3.12.16 and Node 24.24.0. All 37 local unittest cases passed. Python byte-compilation and JavaScript syntax check passed. See TEST_RESULTS.txt for exact run. Coverage includes all 25 typed modules, 12 deterministic advisers, lifecycle, stale versions, protected edits, duplicate/self links, graph cycles, readiness, class evidence, overlapping changes, approved freeze blocking, SQL injection input, overdue counts, seed behavior, read-only advisers, mocked local model, API state and creation, request token, host/origin validation, path whitelist, security headers, request bounds and disabled model. These tests are not an independent penetration test or code-coverage measurement.

## Pending browser UAT

Attempted to launch Chromium through Playwright, but the installed launcher points to a missing browser executable. No real browser screenshots, visual acceptance or mobile interaction tests completed here. Optional reproducible steps:
- Open the local seeded app in desktop browser. Verify overview, all modules, create/edit, search/filter, transitions, link direction, adviser export, audit export, calendar.
- At 390px viewport check nav horizontal scroll, no page overflow, keyboard access, form labels, focus, dialogs, readable tables.
- Create two overlapping changes against the same CI; verify blocking, then move one window and check. Approve a freeze and verify it blocks affected change.
- Try HTML/script-like input and confirm it renders as text. Use browser developer tools to verify no external requests when model off.
- Verify optional local inference with a trusted installed model; test unavailable/model invalid responses, malicious record instructions and no execution.
- Run Windows/macOS/Linux checks on actual platforms. No claims of live model inference, multi-user auth, concurrency, penetration testing, or production readiness.
