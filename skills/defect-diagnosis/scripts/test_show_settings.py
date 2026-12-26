#!/usr/bin/env python3
"""Tests for show_settings.py. All keys and passwords are made up."""
import base64
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("show_settings.py")


class ShowSettings(unittest.TestCase):
    def run_script(self, data, *, stdin=False):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "settings")
            path.write_bytes(data)
            result = subprocess.run([sys.executable, SCRIPT, *([] if stdin else [path])],
                                    input=data if stdin else None, capture_output=True, check=True)
            lines = result.stdout.decode().removesuffix("\n").split("\n") if data else []
            self.assertEqual(len(lines), len(data.removesuffix(b"\n").split(b"\n")) if data else 0)
            return [line.split(": ", 1)[1] for line in lines]

    def test_values_are_hidden_and_names_stay(self):
        lines = {
            b"DB_PASSWORD=open sesame": "DB_PASSWORD=<",
            b"export API_KEY='abc123'": "export API_KEY=<",
            b'  "smtp_password": "abc123",': '  "smtp_password": <',
            b"  password: abc123": "  password: <",
            b"# old_token=abc123": "# old_token=<",
            b"url = postgres://user:abc123@host/db": "url =<",
        }
        shown = self.run_script(b"\n".join(lines) + b"\n")
        for line, start in zip(shown, lines.values()):
            with self.subTest(start):
                self.assertTrue(line.startswith(start), line)
                self.assertNotRegex(line, "abc123|sesame")

    def test_ordinary_names_with_digits_stay(self):
        names = ["oauth2:", "server1:", '"s3Bucket": "",', '"oauth2RedirectUri": "x",',
                 "spring.security.oauth2.clientId=x", "awsS3AccessKey2Id: x", "S3_KEY=", "DB_PASSWORD=",
                 "dbHost=", "PORT2=", "spring.datasource.db2.maxPoolSize=", "AWS_S3_BUCKET_V2_NAME: x", "AWS_S3_BUCKET_V2_NAME="]
        for name, line in zip(names, self.run_script("\n".join(names).encode())):
            with self.subTest(name):
                self.assertTrue(line.startswith(name.split()[0].rstrip("x")), line)

    def test_section_headers_stay(self):
        headers = ["[prod]", "[[servers]]", "[profile dev-2]"]
        self.assertEqual(self.run_script("\n".join(headers).encode()), headers)

    def test_bare_keys_are_hidden(self):
        keys = ["q8Zr3LkTn0aVbX==", '"q8Zr3LkTn0aVbXcc12==",', "q8Zr3LkTn0aVb='", "q8Zr3LkTn0aVb=\r",
                "- q8Zr3LkTn0aVbX== # first", "- q8Zr3LkTn0aVb= # first", '"q8Zr3LkTn0aVbX=="]', '"q8Zr3LkTn0aVbX==": "admin"',
                "JBSWY3DPEHPK3PXPQ==", "- K7Q2M9X4T1B8N6W3Z5R0:abc123", '- "user:abc123"',
                "0b8f6c1e-52d7-4a39-9e04-7c21d5f8a6b3: admin", "[K7Q2M9X4T1B8N6W3Z5R0]", "  [q8Zr3LkTn0aV]",
                "eyJhbGciOiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.q8Zr3LkTn0aVbXcc12: admin", "sk.q8Zr3LkTn0aVb="]
        for key, line in zip(keys, self.run_script("\n".join(keys).encode())):
            with self.subTest(key):
                self.assertTrue(line.startswith("<"), line)

    def test_random_keys_are_hidden(self):
        rng = random.Random(1)
        keys = []
        for _ in range(5000):
            encode = rng.choice([base64.b64encode, base64.urlsafe_b64encode, base64.b32encode])
            keys.append(encode(rng.randbytes(rng.randint(12, 40))).decode())
        shown = self.run_script("\n".join(f"- {key}" for key in keys).encode())
        left = [key for key, line in zip(keys, shown) if key.rstrip("=") in line]
        self.assertEqual([key for key in left if any(map(str.isdigit, key))], [])

    def test_real_differences_show(self):
        variants = [b"A=1", b"A=1 ", b"A= 1", b"A=1\r", b"A=2", b"# A=1", b"A: 1", b"  A=1", b"export A=1", b"\xef\xbb\xbfA=1"]
        self.assertEqual(len(set(self.run_script(b"\n".join(variants)))), len(variants))
        first, second = self.run_script(b"A=same\nA=same")
        self.assertEqual(first, second)

    def test_white_space_around_a_value_is_named(self):
        for line, note in {b"A= x": "starts with ' '", b"A=x ": "ends with ' '", b"A=x\r": "ends with '\\r'"}.items():
            with self.subTest(note):
                self.assertTrue(self.run_script(line)[0].endswith(f", {note}>"))
        self.assertNotIn(" with ", "".join(self.run_script(b"A: x y\n  no name ")))

    def test_odd_input(self):
        self.assertEqual(self.run_script(b"TOKEN=abc123\n", stdin=True)[0][:7], "TOKEN=<")
        self.assertNotIn("abc123", self.run_script(b"A\xff=abc123\n")[0])
        self.assertEqual(self.run_script(b""), [])

    def test_missing_file_is_reported_and_the_rest_is_shown(self):
        with tempfile.NamedTemporaryFile() as file:
            file.write(b"A=1\n")
            file.flush()
            result = subprocess.run([sys.executable, SCRIPT, "/no/such/file", file.name], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("/no/such/file: No such file", result.stderr)
        self.assertIn("A=<1 characters", result.stdout)


if __name__ == "__main__":
    unittest.main()
