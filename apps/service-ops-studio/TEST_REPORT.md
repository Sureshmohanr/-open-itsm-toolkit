# Validation report — v0.1.1 · 28 December 2026

## Local pre-publication checks

56 Python unittest cases pass (37 prior tests, 19 additional regression cases). See TEST_RESULTS.txt. Python compile and Node JavaScript syntax checks pass.

New cases include malformed IDs, dates and Unicode, link removal/version invalidation, approved freeze link restrictions, invalid recovery dates, actual affected scope, scoped freezes, re-evaluation before implementation, closed-window exclusion, adviser scope and evidence citations, malformed JSON, and link/unlink HTTP behavior.

The server is still loopback-only, a single-user prototype. These are not a complete penetration test, calibrated risk model, accessibility certification or production readiness assessment.

## Browser acceptance

A real Playwright Chromium smoke script is supplied as browser_smoke.py. It covers actual desktop and mobile UI interaction, XSS-like input displayed as text, create/edit, transition, link/unlink, filtered export, calendar, readiness, adviser and audit. The local environment lacked Chromium; the attempted browser download was blocked by HTTP 403. Local real-browser execution was therefore unavailable. The GitHub-hosted Chromium test on the validation branch completed successfully before promotion; the job log explicitly confirms desktop/mobile workflow, XSS text rendering, edit, transition, link/unlink, filter/export, calendar, readiness, adviser and audit. The original application screenshot in docs/images/studio-overview.jpg was captured from the second passing validation run.

- [First validation run (unit/API and Chromium)](https://github.com/Sureshmohanr/-open-itsm-toolkit/actions/runs/52243936194)
- [Second validation run (actual synthetic-data screenshot captured)](https://github.com/Sureshmohanr/-open-itsm-toolkit/actions/runs/52244201850)
- Targeted static checks on runtime code: no dynamic execution or browser HTML-insertion primitives detected; README relative links and image integrity verified. Not a full SAST or penetration test.

## Remaining validation

Live inference with a trusted installed model (mock adapter checked), Windows/macOS independent real-world UAT, high-volume and crash recovery, accessibility review, independent security testing and multi-user identity/authorization remain unverified or out of scope. Do not use real data or deploy this prototype to a shared/public interface.
