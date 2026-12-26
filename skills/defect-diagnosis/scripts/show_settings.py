#!/usr/bin/env python3
"""Show settings files without their values.

    show_settings.py FILE...
    env | show_settings.py

Each line keeps its text up to the value. The value becomes its length and a
fingerprint: `DB_PASSWORD=<12 characters, 1da404a2>`. Equal values have equal
fingerprints. White space at either end is named: `ends with ' '`. A line
without a recognizable name is replaced as a whole. That includes a long name with
several digits, which could be a key.
"""
import hashlib
import re
import sys

# Comment sign or list dash, `export`, name (maybe quoted), `=` or `:`; then the value.
# A space after `:` is layout, after `=` it can be part of the value.
LINE = re.compile(r"""([\s#;/-]*(?:export\s+)?(["']?)([\w.-]+)\2\s*(=|: ?))(.*)""", re.DOTALL)
SECTION = re.compile(r"\[{1,2}([A-Za-z][\w. -]*)\]{1,2}\s*")
AFTER_PADDING = re.compile(r"""=.*|["']?[\s,;\]}]*(#.*)?""", re.DOTALL)


def is_random(name, separator="", value="x"):
    """True for a bare key that only looks like a name, such as `q8Zr3LkTn0aV==`."""
    if "." in name:  # the parts of a token or a dotted name: one random part is enough
        return any(is_random(part, separator, value) for part in name.split("."))
    digits = sum(map(str.isdigit, name))
    mixed_case = name not in (name.upper(), name.lower())
    if separator == "=" and AFTER_PADDING.fullmatch(value):  # base64 padding, or an empty setting
        return len(name) > 11 and digits > 0 and (mixed_case or "_" not in name)
    return len(name) > 19 and digits > (1 if mixed_case or name.isalnum() else 5)


def show(line):
    section = SECTION.fullmatch(line)
    if section and not is_random(section[1]):
        return line.rstrip()
    match = LINE.fullmatch(line)
    before, value = "", line
    if match and not is_random(match[3], match[4], match[5]):
        before, value = match[1], match[5]
    fingerprint = hashlib.sha256(value.encode("utf-8", "surrogateescape")).hexdigest()[:8]
    notes = [f"{len(value)} characters", fingerprint]
    if before and value[:1].isspace():
        notes.append(f"starts with {value[0]!r}")
    if before and value[-1:].isspace():
        notes.append(f"ends with {value[-1]!r}")
    return f"{before}<{', '.join(notes)}>"


def main(paths):
    sys.stdout.reconfigure(errors="backslashreplace")
    status = 0
    for path in paths or [0]:  # 0 is the standard input
        try:
            # Only \n ends a line, so a \r counts as part of the value.
            with open(path, encoding="utf-8", errors="surrogateescape", newline="\n") as file:
                for number, line in enumerate(file, 1):
                    print(f"{path or 'input'}:{number}: {show(line.removesuffix(chr(10)))}")
        except OSError as error:
            print(f"{path}: {error.strerror}", file=sys.stderr)
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
