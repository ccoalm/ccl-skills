# Stop feedback and edit advisories

Batch 1b covers four gaps in [the evolution plan](../oss-evolution-plan/plan.md).
The goal is to surface an incomplete handoff or a risky edit before it costs a retry.
No new authorization, persistence of assistant text, or automatic approval is involved.

* OpenCode uses the session context at idle. Only a completed final assistant message
  can supply the Stop text. Keep its tail and report missing evidence without resuming.
* The edit checkpoint uses fixed cards and per-context hints. Package metadata is
  untrusted. Walk from the repository directory by descriptor, reject links and
  special files and read at most 32 KiB. A swapped directory must never redirect a
  read outside the repository. Reuse the extension fallback on uncertainty.
* A shell advisory warns about hidden test failures across four hosts. Skip parsing
  simple commands and preserve command text and exit behavior on every path.
* Doctor derives recovery advice from the verified Codex inventory and lists review
  clients on PATH. Executable presence proves neither authentication nor model identity.

Python owns hooks, TypeScript owns the host bridge and Node CLI. Local checks cover
two turns, truncation, missing text, package races and FIFO, duplicate hints, shell
controls and isolated doctor states. Measure card p95 against 2 ms. Run repository,
heavy and package lanes, leakage audit and independent review before CI. No deployment.
