# Evaluation report template for algorithm services

Companion to the [launch gate SOP for algorithm capabilities](algorithm-launch-sop.md). Write the report in the user's language.

When the requester is the only person accountable, every owner in this document is the requester. Write it the way the last paragraph of section 4 of the [SOP](algorithm-launch-sop.md) says: no list of roles and no joint confirmation steps.

| Section | Required content |
|---|---|
| Basic information | Project, capability type, new version, old version/baseline, product owner, algorithm/engineering owner, launch-decision owner, evaluation date |
| Three questions of the product definition | Who it is for and which task gets better; which business result improves and what must not get worse; why build, buy or iterate now |
| Product definition | Users, scenario, entry point, complete flow, capability boundary, fallback on failure |
| Business goal | User problem to solve, business goal, business baseline, measurement window and data source |
| Solution | Algorithm change, service chain, affected scope, data dependencies |
| Verification of the real chain | Chain diagram, entry points, upstream and downstream modules, evidence source; mark unconfirmed nodes as to be confirmed, never as part of the existing chain |
| Metric baselines | Minimum launch standard of the algorithm, business and engineering metrics, what each threshold is based on, and who approved it |
| Metric comparison | New version vs. old version/third party/industry baseline, with the same definitions |
| Dataset description | Source, date, sample size, scenarios covered, labeling method, bias risk |
| Version traceability | Versions of the model, prompt, retrieval, index, knowledge base, tools, post-processing, third-party services and configuration |
| Acceptance of the combined chain | Module-level evaluation, interface contract tests, end-to-end regression, whether any downstream business metric got worse |
| Evaluation-set governance | Version, owner, contamination statement and change record of the fixed benchmark set, the regression set of failure cases and the rollout observation set |
| Experiment or gradual rollout | Traffic split, sample size, observation period, expansion rule, stop rule, guardrail metrics |
| Failure cases | Samples where the new version is worse, high-risk errors, long-tail problems |
| Risk control | Experiment or gradual rollout, monitoring, drift observation, alert thresholds, response times, rollback time limit, fallback, human review |
| Cost-benefit and compliance | Cost-benefit of building in-house vs. a third party, third-party comparison, security/compliance confirmation |
| Exceptions and residual risk | Missing items, scope of the exception, effect of the risk, owner, follow-up date; write "none" if there is no exception |
| Operation after full launch | How often monitoring continues, what triggers a rerun of the evaluation, owner |
| Launch recommendation | Full launch allowed, experiment or gradual rollout allowed, launch postponed, or launch forbidden |
