# Practical ServiceOps Studio use cases

Start with the [seeded local workspace](../README.md#quick-start). Each example is fictional. The aim is to learn how records and evidence inform human decisions, not to recommend live actions or promise business savings.

## 1. Incident triage and problem investigation

**Audience:** Incident managers, problem managers and service delivery leads.

**Scenario:** A fictional portal times out repeatedly. Service requests and incidents have incomplete ownership or restoration evidence.

1. Open the seeded operations overview and inspect an active incident.
2. Review its impact, urgency, priority, due date and assignment. The illustrative matrix flags differences from recorded priority.
3. Run an operations review scoped to that incident or the supported portfolio.
4. Inspect directly linked and similarity-based incident candidates; these do not establish a common root cause.
5. Check related problem records for declared RCA, corrective actions and effectiveness evidence. Validate the findings independently.

**Output:** Record-referenced gaps and review findings. A human investigates and decides the response.

![Actual operations review with fictional data](images/studio-operations-review.jpg)

**Measure in a future pilot:** proportion of agreed mandatory evidence present before review; false-positive similarity findings.

## 2. Change and release readiness

**Audience:** Change, release, deployment and governance managers, CAB reviewers.

**Scenario:** Two fictional changes overlap and affect shared service context. One has missing declared recovery evidence.

1. Inspect the change calendar and the planned change details.
2. Run readiness checks for declared evidence, scope, overlaps, freeze windows and prerequisites.
3. Trace linked affected configuration items and services; verify impact independently.
4. In a protected synthetic workspace, configure appropriate reviewers and request CAB review if applicable. Reviewers vote separately on the record revision.
5. Resolve blockers and record the authorized human decision through the applicable transition.

**Output:** A traceable readiness report and, in protected mode with configured policy, separately recorded decisions. Checklist completeness alone is not operational approval.

![Actual governance review illustrating evidence gaps](images/studio-governance-review.jpg)

**Measure in a future pilot:** missing required fields identified per review and reviewers' agreement on findings.

## 3. Grounded service knowledge and specialist assistance

**Audience:** Service desk staff, knowledge managers and AI practitioners.

**Scenario:** A fictional user asks how to investigate a portal timeout.

1. Ask the chatbot a question about the published fictional knowledge article.
2. Read the exact source excerpt and open the referenced record.
3. Ask an out-of-scope question; do not treat a missing result as an answer.
4. Run the incident or knowledge agent goal. Review the bounded specialist plan and any source references.
5. Treat all findings as advice. Optional local-model explanations require consent; live model inference is not validated.

**Output:** Cited knowledge excerpts and suggested review tasks without autonomous changes.

![Actual local chatbot citing an article](images/studio-chatbot-v020.jpg)

**Measure in a future pilot:** answer-source consistency, proportion of unsupported questions correctly left unanswered, and usefulness of cited excerpts.

## 4. Asset and service context

**Audience:** Asset, configuration and service managers; developers exploring data quality.

**Scenario:** A small fictional asset inventory has overlapping identifiers and service dependency relationships.

1. In protected mode, sign in as the administrator and open the CMDB import workflow.
2. Prepare a bounded JSON payload using the [API guide](API.md), with fictional assets and linked configuration items.
3. Preview it. Inspect duplicate, reference and cycle validation.
4. Correct the payload before committing a valid preview with its digest.
5. Inspect linked asset and service records. Run the governance review to identify further gaps.

**Output:** Validated local records and directional service context, not automated discovery or reconciliation.

**Measure in a future pilot:** invalid records caught during preview and independently verified relationship accuracy.

## More workflows

See the [detailed user guide](USER_GUIDE.md), [adviser playbook](../ADVISER_PLAYBOOK.md), [security policy](../SECURITY.md) and [2027 roadmap](../ROADMAP.md). Please share a synthetic feature scenario if your workflow is not represented.
