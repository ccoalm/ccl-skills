# Project Structure And Tooling

Use this for Python package layout, dependency management, imports, linting, and type checking.

## Discovery

- Find `pyproject.toml`, `uv.lock`, `poetry.lock`, `requirements.txt`, `setup.py`, and workspace configuration.
- Identify package mode: app package, `src/` layout, namespace package, Django project, generated client, or script-only project.
- Use the repo's configured commands before inventing new ones.

## Tooling Defaults

- Prefer `pyproject.toml` for pytest, ruff, mypy/pyright, and package metadata.
- Keep runtime and dev dependency groups separate.
- Use lockfiles for deployable services.
- Use `pytest --import-mode=importlib` when the repo standard sets it.
- Do not rely on developer-local absolute paths or implicit `PYTHONPATH` in durable commands.
- **`uv` (Astral, Rust-based) is the current default recommendation for most pure-Python service workflows: a single-tool stack**. One static binary covers the use cases of pip, pip-tools, virtualenv, pipx, (most of) poetry, and pyenv. Per Astral docs, it is ~10-100x faster than pip on resolve/install, manages Python versions itself (`uv python install`), has Cargo-style workspaces, and gives reproducible builds with a cross-platform `uv.lock`. For migration, `uv pip` offers a drop-in pip-compatible interface.
  - **Validate per-project edge cases before declaring full replacement**:
    - editable installs in deeply nested monorepos: workspace path resolution rules differ from poetry / pip;
    - auth for a private PyPI index: precedence among `.netrc`, keyring, and index-url environment variables;
    - post-install hooks: `pip install` script-execution semantics;
    - conda-managed environments: uv does not replace conda's binary-package channel;
    - vendored wheel directories used as offline indexes;
    - Debian/RHEL system-Python policies: Python installed by uv lives next to the system Python, which can confuse system service managers that expect `/usr/bin/python3`.
  - When you pick up an existing project, keep its established stack (poetry / pip-tools / pdm / rye / hatch) rather than force a migration during normal feature work. Schedule the switch to uv as its own slice, with lockfile parity verified.
  - When a single tool replaces N tools, CI pipelines, Dockerfiles, dev-onboarding docs, and CI cache configs all need to switch together, not piecemeal.
- **PEP 723 inline script metadata + `uv run script.py`** is the choice for one-off scripts, batch tools, ad-hoc data jobs, repair scripts, and report generators. It replaces "create a venv just to run this" and a `requirements.txt` next to the script. Declare `requires-python` and `dependencies = [...]` in a `# /// script` block at the top of the file; `uv run script.py` then creates the ephemeral environment automatically per PEP 723.
  - **Reproducibility is NOT automatic**: without an explicit lock, `uv run` re-resolves dependencies on each run against the latest matching versions. That is fine for ad-hoc local use, NOT for CI or production replay. To pin a script, run `uv lock --script script.py`, which writes `script.py.lock` next to it, AND commit that lock file to source control. CI should run `uv run --script script.py` against the committed lock.
  - **Scope**: single-file scripts where the cost of a project skeleton (pyproject.toml + venv + install) outweighs the script's value. Anything that grows past one file or gets imported by other code must be promoted to a proper project.
  - PEP 723 scripts CANNOT import internal first-party packages unless those packages are published to a private index (declared in `[tool.uv.sources]` inline) or referenced via `--with-editable` workspace paths. Promote a script that needs internal packages to a proper project rather than fighting the inline format.

## Generated And Vendored Code

- Exclude generated clients, vendored libraries, migration output, and typings from strict lint/type rules when the repo already does so.
- Do not edit vendored third-party code to satisfy project style checks.

## Service Shape, Wrapper Mining, Config Guards, and Dependency Bumps

- For internal service-to-service calls, use RPC/gRPC by default and HTTP when the service contract chooses it. Do not treat HTTP as a local shortcut: use the repository/platform HTTP client wrappers for discovery, auth, deadlines, retries, logging, metrics, tracing, and contract tests.
- For new backend products, implement a separate microservice slice only when ownership, scaling, data ownership, runtime isolation, deployment cadence, or rollback needs justify a separate deployable unit. Otherwise keep the slice inside the existing modular monolith, worker, package, or script shape and preserve clean contracts, config, observability, and tests.
- When you mine a local/internal reference tree for Python implementation patterns, first look for nested git repositories, submodules, and non-default branches or tags that contain implementation code. Only then judge whether the tree is empty. Prefer read-only tree inspection over switching branches, and record the reusable mechanism rather than the source branch, module, or path.
- Avoid import-time client creation and hidden global mutable state. When a library reads config only from process globals (env vars) and the mutation is unavoidable, confine it to a snapshot/restore context manager that covers the minimal window and runs under any existing lock. To restore, `pop` the value if it was unset before, and reassign it if it had a value.
- If a mature internal reference has stronger wrappers than the target repo, reuse existing target-repo wrappers first. When no wrapper exists, add the smallest local adapter that the current task justifies, or route platform-wide wrapper extraction to architecture/platform skills before implementation.
  - Do not paste reference business code or private package layout. Preserve only the generic contract, such as a unit-of-work transaction helper, typed config client, queue producer/consumer wrapper, context injector, error mapper, or query-safety hook.
  - Safety-critical fragments (exception-firewall wrappers, timeout enforcement, untrusted-input parsing) must be a single shared implementation, even if it is only a dozen lines long. When a per-call-site copy drifts, the result is a dead worker or a silent no-op, not slowness.
- If the implementation task directly mines an internal checkout, private repository, local path, or organization project, apply the same sanitization gate before you land any artifact. Keep only mechanisms and generic contracts; remove source-identifying domains, paths, repository/module names, people, tickets, and business nouns.
- Do not hard-code registry endpoints, provider URLs, secrets, or production fallbacks. Missing production config for high-risk capabilities should keep the capability disabled or fail startup, not silently switch to a local/test default.
- For high-risk config, add typed settings, production-safe defaults, tests for disabled/missing config, and explicit enablement checks before the behavior can run.
- Comments state invariants and reasons, not status snapshots that rot ("X is the only implementation", line counts, "temporary tool"). A comment claiming a guarantee the code does not provide (e.g. a per-attempt timeout that is never actually set) is worse than no comment; in review, treat every guarantee a comment claims as an assertion to verify against the code.
- Code that will live in production must not have a name that implies it is temporary (spike/minimal/temp). Transitional scaffolding must state its retirement condition and expected retirement point explicitly, or it is not transitional.
- When you bump a shared dependency's version, change it across **every** consuming package/module, not only the obviously affected ones. That includes indirect consumers that reach the dependency through a local/editable path install or that independently pin the same transitive dependency.
  - Keep the version consistent everywhere it is declared (e.g. `pyproject.toml`, lockfile, and package `__version__` when present). Then run the **full** test suite, not just the directly related extra/subset, and update any test that hard-asserts the dependency pin/version.
  - A consumer left on the old pin fails only later, often masked as a CI dependency-resolution error.
- For Python package releases, this skill owns package internals and tests; route registry upload, duplicate-publish recovery, simple-index metadata checks, and registry-only install verification through `platform-release-engineering/references/python-package-registry-release.md`.
