#!/usr/bin/env bash
# 042: reproduce defect 4 (`dormant` = no mechanical entry reaches the file = cannot be decided) on the current tree.
#
# 041 accepted this as a P1 in its last round and lowered the status of d1_widened_scan.sh because of it,
# but it *never applied* the bypasses: they were argued and not measured. This script applies them.
#
# Three legs, all on a copy of the tracked files outside the repository; the working tree is never written:
#   Control  the literal file name (which the scan does look for)  -> must be red (1): the scan can detect something
#   Leg A    listing files with pathlib.rglob                      -> green (0) means the bypass works (041 finding 11)
#   Leg B    a path put together at run time, then ruby "$p"       -> green (0) means the bypass works (041 finding 13)
# Exit: 0 = all three legs as expected (defect 4 reproduced); non-zero = unexpected, stop and find out why.
set -uo pipefail
SRC=${1:?usage: d1_escape_repro.sh <repo-root>}
SRC=$(cd "$SRC" && pwd -P)
SCAN=specs/041-039-debt-repayment/evidence/d1_widened_scan.sh
[ -f "$SRC/$SCAN" ] || { echo "refuse: 找不到 $SCAN" >&2; exit 2; }
TMP=$(mktemp -d) || exit 2
trap 'rm -rf "$TMP"' EXIT INT TERM
( cd "$SRC" && git ls-files -z | tar --null -cf - -T - ) | ( cd "$TMP" && tar xf - ) || exit 2
run() { bash "$TMP/$SCAN" "$TMP" >/dev/null 2>&1; echo $?; }
rc=0
chk() { if [ "$2" = "$3" ]; then printf '  PASS  %-42s exit=%s\n' "$1" "$2"
        else printf '  FAIL  %-42s exit=%s want=%s\n' "$1" "$2" "$3"; rc=1; fi; }
chk "baseline（无新增 runner）" "$(run)" 0
cat > "$TMP/scripts/ctl_literal.sh" <<'EOF'
#!/usr/bin/env bash
ruby specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb
EOF
chk "对照腿：字面基名（应被抓到）" "$(run)" 1
rm -f "$TMP/scripts/ctl_literal.sh"
cat > "$TMP/scripts/esc_rglob.py" <<'EOF'
#!/usr/bin/env python3
import pathlib, subprocess
for p in pathlib.Path("specs").rglob("*.rb"):
    subprocess.run(["ruby", str(p)])
EOF
chk "实腿 A：pathlib.rglob（应逃掉）" "$(run)" 0
rm -f "$TMP/scripts/esc_rglob.py"
cat > "$TMP/scripts/esc_split.sh" <<'EOF'
#!/usr/bin/env bash
a="specs/023-agent-native-repo-borrowing"; b="evidence"
c="test_red_baseline_023"; d="_c3_regrade.rb"
ruby "$a/$b/$c$d"
EOF
chk "实腿 B：运行时分段拼路径（应逃掉）" "$(run)" 0
rm -f "$TMP/scripts/esc_split.sh"
chk "复原核验（回到 baseline）" "$(run)" 0
[ $rc -eq 0 ] && echo "d1_escape_reproduced: 缺陷 #4 未闭合" || echo "d1_escape_repro_FAILED"
exit $rc
