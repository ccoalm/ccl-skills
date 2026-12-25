"""The one list of inherited Git variables that review and gate scripts scrub.

Git lets ambient variables replace a repository's refs, objects, index, worktree
and config even when every command also passes ``-C``. Scripts that must judge
one named repository remove these variables before running Git. Every script in
``GIT_ENV_TARGETS`` (``scripts/check-repo-hygiene.py``) calls ``scrub_git_env``
instead of keeping its own copy, and that checker holds this file to the
complete key set.

Callers load this file by its path, never through ``sys.path``: a module of
the same name in the caller's directory or on ``sys.path`` must not be able to
stand in for it. They compile and execute the source themselves instead of
importing it, so no ``__pycache__`` is written into an installed skill tree,
which installers inventory. Standard library only, no side effects on import.
"""

from __future__ import annotations

import os
from collections.abc import Mapping

GIT_REPOSITORY_ROUTING_ENV = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_IMPLICIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_COMMON_DIR",
    "GIT_NAMESPACE",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_CEILING_DIRECTORIES",
    "GIT_DISCOVERY_ACROSS_FILESYSTEM",
    "GIT_GRAFT_FILE",
    "GIT_SHALLOW_FILE",
    "GIT_NO_REPLACE_OBJECTS",
    "GIT_REPLACE_REF_BASE",
    "GIT_PREFIX",
    "GIT_INTERNAL_SUPER_PREFIX",
    "GIT_QUARANTINE_PATH",
    "GIT_GLOB_PATHSPECS",
    "GIT_NOGLOB_PATHSPECS",
    "GIT_LITERAL_PATHSPECS",
    "GIT_ICASE_PATHSPECS",
    # Diff helpers: building a review packet must never run an ambient program.
    "GIT_EXTERNAL_DIFF",
    "GIT_DIFF_OPTS",
)
GIT_CONFIG_ROUTING_ENV = (
    "GIT_TEMPLATE_DIR",
    "GIT_CONFIG",
    "GIT_CONFIG_COUNT",
    "GIT_CONFIG_GLOBAL",
    "GIT_CONFIG_SYSTEM",
    "GIT_CONFIG_NOSYSTEM",
    "GIT_CONFIG_PARAMETERS",
)
GIT_CONFIG_ROUTING_ENV_PREFIXES = ("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")


def scrub_git_env(
    base_env: Mapping[str, str] | None = None,
    *,
    isolate_config: bool = False,
    strip_trace: bool = False,
) -> dict[str, str]:
    """Return a copy of ``base_env`` (default ``os.environ``) without Git routing.

    ``isolate_config`` also points global and system config at the null device.
    ``strip_trace`` also drops ``GIT_TRACE`` and every ``GIT_TRACE_*`` /
    ``GIT_TRACE2*`` variable, so a caller that parses Git's stderr sees none.
    """
    source = os.environ if base_env is None else base_env
    environment = {
        key: value
        for key, value in source.items()
        if key not in GIT_REPOSITORY_ROUTING_ENV
        and key not in GIT_CONFIG_ROUTING_ENV
        and not key.startswith(GIT_CONFIG_ROUTING_ENV_PREFIXES)
        and not (
            strip_trace
            and (key == "GIT_TRACE" or key.startswith(("GIT_TRACE_", "GIT_TRACE2")))
        )
    }
    if isolate_config:
        environment["GIT_CONFIG_GLOBAL"] = os.devnull
        environment["GIT_CONFIG_SYSTEM"] = os.devnull
        environment["GIT_CONFIG_NOSYSTEM"] = "1"
    return environment
