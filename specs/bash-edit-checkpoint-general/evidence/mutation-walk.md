# Applied mutation walk

Each mutation was applied to a disposable copy of the working tree (tracked
files copied outside the repository), one at a time, with the file restored
after each run. Suite: `python3 -m unittest -k GeneralShellLaneTests -k bash
hooks.test_skill_loading` (the new class plus every existing shell-lane test).
The unmutated control passes before and after the walk.

| Mutation | Tests that turn red |
| --- | --- |
| M1 drop the general lane (`project = []`) | project write reaches the checkpoint; reads/scratch keep the attempt (final qualifying write); host command directory; non-ccl skill does not count; Codex/Antigravity payload shape |
| M2 drop the loaded-skill skip | a loaded ccl skill keeps the write unchecked |
| M3 drop the in-project test | reads/scratch keep the attempt; host command directory |
| M4 drop the temp-directory rule | host command directory (Antigravity scratch `cwd`) |
| M5 ignore `workdir` | host command directory (OpenCode `workdir`) |
| M6 fire on an incomplete summary | incomplete transcript keeps the write unchecked |
| M7 earliest literal binding instead of nearest | parser bound paths; reads/scratch keep the attempt |
| M8 no literal binding required (identifier itself is the target) | parser bound paths; project write; Codex/Antigravity payload shape |
| M9 keep the old directory after an unresolvable `cd` | parser directory tracking; reads/scratch keep the attempt |
| M10 drop `cd --` | parser directory tracking; project write |
| M11 drop `command -v` | parser directory tracking; reads/scratch keep the attempt |
| M12 `p.write_text` without a `Path` binding | parser bound paths (after adding the `str` case: the first walk let it survive) |
| M13 filesystem root may be a project | filesystem root is not a project |
| M14 bare skill names never count | a loaded ccl skill keeps the write unchecked (bare-name subtest) |

Every failure is in a test that owns the mutated rule; no existing shell-lane
test failed under any mutant. M12 survived the first walk; the parser case
`p = 'src/x.tsx'; p.write_text('x')` → `[]` was added and M12 then failed only
that test.

## After the review and challenge fixes

Same procedure on fresh copies of commits `0c33845` (M15–M19) and `c9ff1c0`
(M20–M24); the unmutated control passes on both.

| Mutation | Tests that turn red |
| --- | --- |
| M15 on `0c33845`: drop its deeper-binding filter (`if indent <= depth` → `if True`), so a binding at any depth reaches the call | parser bound paths |
| M16 a bare name need not be the whole argument | parser bound paths |
| M17 a write method need not be called (`p.write_text`) | parser bound paths |
| M18 `cd` ignores shell variables | parser directory tracking; shared-surface write list (`D=.; cd "$D"`) |
| M19 prefix assignments (`D=x cd "$D"`) persist | parser directory tracking |
| M20 a deeper binding is skipped instead of making the name unknown | parser bound paths |
| M21 pipeline members share variables with the parent | parser directory tracking |
| M22 `( ... )` groups do not restore variables | parser directory tracking |
| M23 `cd -P`/`-L` options read as the directory | parser directory tracking; shared-surface write list (`cd -P .`) |
| M24 `Path(...)` write methods need not be called | parser bound paths |

M15's rule was replaced at `c9ff1c0` by the straight-line rule M20 pins.

## After the delta-pass fixes

Same procedure on a fresh copy of the candidate with the delta-pass fixes; the
unmutated control passes.

| Mutation | Tests that turn red |
| --- | --- |
| M25 bindings after the call count | parser bound paths |
| M26 a deeper binding stays sticky (a later straight-line binding does not settle it) | parser bound paths |
| M27 no backslash line continuation before a method's call parenthesis | parser bound paths |
| M28 `cd` strips `-@` as well | parser directory tracking |
| M29 tracked shell variables unbounded | parser directory tracking |

## Final re-walk

All 29 mutants were applied again to a copy of the final candidate (`fe1383a`,
after the fixtures moved to a scratch placeholder). M1–M6, M9–M14, M16, M18,
M19, M21, M22 and M25–M29 failed the same owning tests as above. Seven no
longer apply as written because later fixes rewrote their target text; each
was re-expressed against the final code and fails its owning tests:

| Mutation (final-code form) | Tests that turn red |
| --- | --- |
| M8′ the identifier itself becomes the target | parser bound paths; project write; Codex/Antigravity payload shape |
| M17′ a bound name's write method need not be called | parser bound paths |
| M20′ a deeper binding is skipped instead of making the name unknown | parser bound paths |
| M23′ `cd` options read as the directory | parser directory tracking; shared-surface write list |
| M24′ a `Path(literal)` write method need not be called | parser bound paths |

M7 (earliest literal) and M15 (`0c33845` depth filter) target rules the final
code no longer has; M20′, M25 and M26 pin their successors. The unmutated
control passes.
