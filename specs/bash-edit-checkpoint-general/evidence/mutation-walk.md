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
