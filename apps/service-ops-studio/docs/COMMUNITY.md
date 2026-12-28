# Community and contribution guide

ServiceOps Studio is an independent project maintained by [Suresh Mohan](https://github.com/Sureshmohanr). We welcome ITSM expertise, testing, design, documentation and original code.

![Four ways to contribute: try, report, improve and share](images/community-map-v020.png)

## Start where you are

| Time or experience | Useful contribution |
| --- | --- |
| Just discovering the project | Read the problem and [use cases](USE_CASES.md); star or share if useful. |
| Service management practitioner | Propose a generic scenario and explain the decision, required evidence and expected findings. |
| Tester | Reproduce a bug with a fresh fictional database, steps and expected behavior. |
| Writer or designer | Improve an instruction, diagram, image description or accessibility gap. |
| Developer | Choose a bounded issue, discuss the design, add a regression test and open a pull request. |

## Before you open an issue

Search [existing issues](https://github.com/Sureshmohanr/-open-itsm-toolkit/issues), then describe:

- The problem and who experiences it.
- Exact steps, version and environment.
- Expected versus actual behavior, using only synthetic records.
- Suggested acceptance checks and trade-offs for a feature.
- Any workaround, if known.

Do not post actual credentials, access tokens, private logs, screenshots of employer systems, proprietary code, confidential operational processes or customer data. For sensitive vulnerabilities, follow the [security policy](../SECURITY.md) rather than opening a public issue.

## First pull request

1. Read the repository's [contribution instructions](../../../CONTRIBUTING.md) and [code of conduct](../../../CODE_OF_CONDUCT.md).
2. Fork or branch from the current version and keep the change focused.
3. Run the test suite from the Studio directory: `python -m unittest discover -v`. For JavaScript changes also run `node --check web/app.js`.
4. Document the use case and changed behavior, add tests, and submit the pull request.
5. Be respectful during review and address feedback. Acceptance is not guaranteed; maintainability and scope matter.

## Support beyond code

A genuine star, a thoughtful issue, a link to a peer who needs the project, or sharing a reproducible test scenario is appreciated. No paid plan or donation is required to use ServiceOps Studio. This project does not advertise a financial sponsorship account.

The [roadmap](../ROADMAP.md) describes proposed work and acceptance checks. Do not promise enterprise-ready capabilities, certifications, security guarantees, performance results or cost savings without evidence.
