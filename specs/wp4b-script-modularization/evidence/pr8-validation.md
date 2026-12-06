# WP-4b PR 8 validation

Base `d8b130559deee9a6068ce3717fdd0f6f487cbf1a`. Source candidate
`a168e43a`, with the register row in `c17d6b8d`.

## Pre-review self-check

All 38 baseline function ASTs match the candidate, including moved
functions, CLI argument handling, result formatting, and failure precedence.
The runtime modules have no imports from each other. The entrypoint selects
them by physical path. Its path-loading facade still exposes each attribute
required by the controller and the Claude adapter. The only new runtime
failure path is installation admission. It refuses missing or broken modules
before inspecting the capture, and writes no verdict.

No new access, credentials, mutation, concurrency, or persistent business
state is introduced. The install needs the three files together. The npm
verifier now checks the required set even when the generated inventory
omits a file. The Claude calibration fingerprint binds that same set on
the bundled path. Rollback reinstalls the full previous snapshot.

The baseline/parser CLI replay (not committed) matched exit code and output
across 45 synthetic cases. Four baseline Python exceptions also matched
in class and message, excluding traceback locations. The standalone shell
suite failed four new assertions with the monolith (rc=1), then passed
with both modules (rc=0), including the alias and search-path decoy.

The slot is a maintenance change. It reduces the source that must be read
to inspect one policy, but does not claim measured agent performance or a
change to review behavior.
