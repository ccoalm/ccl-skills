# The check that an inline SVG is self-contained: evidence you can rerun

## Commands and expected results

| Command | Expected exit code | Expected lines |
| --- | --- | --- |
| `bash skills/tighten-doc/scripts/test_figure_and_doc_lint.sh` | 0 | `OK: figure-lint / doc-lint 逐谓词差分与契约五态全部符合预期` |
| `bash skills/tighten-doc/scripts/mutation_probe.sh` | 0 | `differential_sensitivity=38/38`, `mutation_probe_ok`, no `DERIVATION-GAP` |
| `CCL_SKILL_BASE_REF=origin/main make test` | 0 | `alias_audit_ok`, `r0_status=private-ok` |
| `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` | 0 | no `suite(s) failed` |

The success line of the first script was in Chinese at the time. It says that every check behaved as expected, and so did all five states of the figure contract. That is `figure-contract.json`, the file that declares the allowed canvas ratios, font sizes and colors; it can be missing, matched, not matched, corrupt, or spread over several directories.

`mutation_probe.sh` removes one check at a time and runs the first script again. `differential_sensitivity=38/38` means that the script failed for each of the 38. A `DERIVATION-GAP` line would name a check that the probe had left out of its list.

The first two depend only on files in the reviewed diff, so anyone can rerun them. The third needs the maintainer's private alias file, a list of private names that must not appear in the repository, so **a reviewer cannot verify it independently**. Its two expected lines mean that the search for those names ran and found none. The fourth does not use that file.

## Fixtures

The first script holds a table of these fixtures and the finding expected for each. For every finding, the files reported must be exactly the files in the table.

| Fixture | Expected | What it tests |
| --- | --- | --- |
| `unsafe-script.svg` | `SVG-NOT-SELF-CONTAINED` | A `<script>` becomes part of the host page and can run code there |
| `unsafe-external-ref.svg` | `SVG-NOT-SELF-CONTAINED` | An external `href` on `image` |
| `unsafe-noxmlns.svg` | `SVG-NOT-SELF-CONTAINED` | **Bare tags without a default `xmlns`** (found by the review) |
| `unsafe-css-url.svg` | `SVG-NOT-SELF-CONTAINED` | An external link in `@font-face` inside `<style>` (found by the challenge, a second review that tries to break the change) |
| `unsafe-css-import.svg` | `SVG-NOT-SELF-CONTAINED` | `@import "https://…"`, a way around the check because it **does not use url()** |
| `unsafe-event-handler.svg` | `SVG-NOT-SELF-CONTAINED` | An `onload=` handler, which can run code in the host page just like `<script>` |
| `foreign-ns-title.svg` | `C4-TITLE` | A `<dc:title>` (RDF metadata) must not count as the figure's title |
| `self-contained-ok.svg` | **0 ERROR** | Valid input that must pass: an inline `<style>`, an `<a>`, a `use` that points to a fragment of the same file, and a `data:` URI, all in one figure |

The challenge asked for the last one. Without it, a stricter treatment of `href` could break these valid inputs while every test stayed green.

## First review: each reviewer found a real gap

1. **Review:** the check matched only names with a namespace. An inline SVG without `xmlns` is valid in HTML, where the HTML parser adds the namespace and ElementTree does not, so it always passed. **All of `figure-lint.py` made the same assumption**, and `C4-TITLE` and `GROUPING` failed in the opposite direction by reporting a missing title or no groups. All 9 tag comparisons now go through `lname()` / `iter_local()`.
2. **Challenge:** external resources do not come only from `href`. `fill="url(https://…)"`, `filter=` and `@font-face src` in `<style>` are also fetched when the figure is rendered. The check now scans `url(...)` in every attribute value and in `<style>` text, and allows only `url(#id)` and `data:`.

## Real figures: 0 hits, and what that means

On 55 real SVGs by different authors, `SVG-NOT-SELF-CONTAINED` had **0** hits. This shows **no false positive and no true positive**: these files do not contain the problem. It does not show that the check works.

Comparing local names caused no regression on the same files: `C4-TITLE` 55→55, `GROUPING` 20→20. All 55 have an `xmlns`, so the change does not affect their verdict.

## Two things left out on purpose

- **`<style>` is allowed.** The external skill package `artifact-diagramming` forbids it, because its pages already have a CSS layer. The figures here legitimately define font sizes and semantic colors in an inline `<style>`.
- **`<a>` is allowed.** A hyperlink fetches nothing when the figure is rendered, so it has nothing to do with being self-contained.

We borrow principles from external packages and not their implementations. Copying another package's restriction also brings in the assumption behind it.

## Second review: four findings, two of them caused by going too far in the first fix

1. **`lname()` dropped the namespace unconditionally** (found by both the review and the challenge, from opposite angles). A `<dc:title>` in RDF metadata, very common in exports from Inkscape and Illustrator, then passed as the figure's title and hid a missing one, and an `<ext:script>` was blocked as a script. **Supporting a missing xmlns does not require accepting any foreign namespace.** Only the SVG namespace or none is accepted now.
2. **A title at any depth was accepted.** The original `root.find` saw only direct children. The change to `iter` let a `<title>` inside a `<g>`, which is only a tooltip for that element, satisfy C4. Only direct children count again.
3. **`@import` got around the check.** It is valid CSS and does not use `url()`. It now has its own pattern.
4. **Event handlers and `javascript:` URLs.** The check claimed to cover code injection but looked only at `<script>`: **once again, the claim and the implementation did not match**. It now covers every `on*` attribute and `javascript:` URLs.

A related fix: `parse_css` did not recognize at-rules. An `@import` or `@media` broke the parsing of the rule after it, so text lost its style, fell back to defaults, and produced contract errors that had nothing to do with this defect.

## No regression on the real figures

| Check | Before | After |
| --- | --- | --- |
| `SVG-NOT-SELF-CONTAINED` | 0 | 0 |
| `C4-TITLE` | 55 | 55 |
| `GROUPING` | 20 | 20 |
| `CONTRACT-FONT-SCALE` | 0 | 0 |
