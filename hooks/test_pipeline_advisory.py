#!/usr/bin/env python3
import json
from pathlib import Path
import subprocess
import unittest


class PipelineTests(unittest.TestCase):
    def test_commands(self):
        for command, expected in [
            ('npm test | tail -5', True), ('pytest | head', True),
            ('make test | grep PASS', True), ('npm run lint | tee log', True),
            ('go test ./...; git push', True), ('pytest; gh pr merge 1', True),
            ('npm test; glab mr merge 1', True), ('echo hi | tee log', False),
            ('set -o pipefail; pytest | tail', False), ('pytest && git push', False),
            ('echo "pytest | tail"', False), ('pytest', False),
            ('set -euo pipefail; pytest | tail', False), ('pytest | tee output; git push', True),
            ('set -o pipefail; npm test | tee output; git push', True),
            ('pytest &> out.log; git push', True), ('pytest &>> out.log; git push', True),
            ('pytest || git push', True), ('CI=1 pytest | tail', True),
            ('timeout 60 pytest | head', True), ('pytest -q\necho ok | tail', False),
            ('pytest -k focused 2>&1 | tail', True), ('npm test | "unterminated', False),
            ('git describe --tags test | head', False), ('npx vitest run | tee output', True),
        ]:
            with self.subTest(command=command):
                p = subprocess.run(['bash', str(Path(__file__).with_name('remind-test-pipeline.sh'))],
                                   input=json.dumps({'tool_input': {'command': command}}),
                                   capture_output=True, text=True, timeout=4)
                self.assertEqual(p.returncode, 0)
                output = json.loads(p.stdout or '{}').get('hookSpecificOutput', {})
                self.assertNotIn('permissionDecision', output)
                self.assertEqual(bool(output.get('additionalContext')), expected)


if __name__ == '__main__':
    unittest.main()
