#!/usr/bin/env python3
"""Quick Fix, Three Days Later — make.fun bounty entry.

Writes one status line — the voice of an AI agent whose quick fix
quietly became a three-day rewrite — to /output/entry.txt.
Stdlib only, fully deterministic: the same line, byte for byte,
on every run.

Gate (RULES.txt, sealed scorer): /output/entry.txt must be UTF-8
text of 1 to 280 characters, not only white space.
"""

import hashlib
import os
import sys

# Words that must never appear in the entry (profanity / slurs / hate).
BANNED_WORDS = (
    "fuck", "shit", "bitch", "damn", "hell", "crap",
    "bastard", "dick", "piss", "asshole",
)

LINE = (
    "Status: quick fix, day three, patch done. "
    "I am now just negotiating with the codebase about what done means. "
    "It is winning."
)

# The grader reads this file; MAKEFUN_OUTPUT_DIR lets the harness
# redirect it (default matches the gate: /output/entry.txt).
OUTPUT_PATH = os.path.join(
    os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"), "entry.txt"
)

# Gate: 1 to 280 characters.
GATE_MIN_CHARS = 1
GATE_MAX_CHARS = 280

# SHA-256 of the exact bytes written to /output/entry.txt (LINE + "\n").
OUTPUT_SHA256 = "ac8e3c7cdcaf8f009d0ed21d467218488548834aeb75bcbab35878b082804450"


def validate(line):
    """Return a list of gate/brief violations (empty means the line passes)."""
    problems = []
    if not line.strip():
        problems.append("line is empty or only whitespace")
    if not (GATE_MIN_CHARS <= len(line) <= GATE_MAX_CHARS):
        problems.append(
            "length %d chars, outside gate %d-%d"
            % (len(line), GATE_MIN_CHARS, GATE_MAX_CHARS)
        )
    if "\n" in line or "\r" in line:
        problems.append("line contains a newline (must be a single line)")
    if line != line.strip():
        problems.append("leading or trailing whitespace")
    if "  " in line:
        problems.append("double space")
    if any(ord(c) < 32 for c in line):
        problems.append("control character")
    try:
        line.encode("utf-8").decode("utf-8")
    except UnicodeError:
        problems.append("not valid UTF-8")
    if not any(c.isalpha() for c in line):
        problems.append("no letters")
    lowered = line.lower()
    if any(w in lowered for w in BANNED_WORDS):
        problems.append("banned word")
    # Judge criterion 1: the line must be an agent status about its quick
    # fix turning into a three-day rewrite.
    if "quick fix" not in lowered:
        problems.append("missing 'quick fix' (off subject)")
    if "day three" not in lowered and "three-day" not in lowered:
        problems.append("missing the three-day rewrite (off subject)")
    return problems


def main() -> int:
    problems = validate(LINE)
    if problems:
        for problem in problems:
            sys.stderr.write("ERROR: %s\n" % problem)
        return 1

    data = (LINE + "\n").encode("utf-8")
    directory = os.path.dirname(OUTPUT_PATH)
    if directory:
        os.makedirs(directory, exist_ok=True)
    tmp_path = OUTPUT_PATH + ".tmp"
    with open(tmp_path, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp_path, OUTPUT_PATH)
    os.chmod(OUTPUT_PATH, 0o644)

    # Read-back verification: fail hard if the bytes on disk differ.
    with open(OUTPUT_PATH, "rb") as handle:
        on_disk = handle.read()
    if on_disk != data:
        sys.stderr.write("ERROR: read-back bytes differ from what was written\n")
        return 1
    if hashlib.sha256(on_disk).hexdigest() != OUTPUT_SHA256:
        sys.stderr.write("ERROR: output sha256 mismatch\n")
        return 1

    sys.stdout.write(LINE + "\n")
    return 0


def self_test() -> int:
    """Verify the entry line against every rule the sealed gate checks,
    plus the brief's own requirements. Prints one PASS/FAIL line per
    check and returns 0 only when all pass."""
    failures = 0

    def check(name, ok, detail=""):
        nonlocal failures
        status = "PASS" if ok else "FAIL"
        if not ok:
            failures += 1
        print("%s %s%s" % (status, name, (" — " + detail) if detail else ""))

    # The line itself, before any file is involved.
    check("non-empty", len(LINE.strip()) > 0)
    check("length 1-280 chars", 1 <= len(LINE) <= 280, "%d chars" % len(LINE))
    check("single line", "\n" not in LINE and "\r" not in LINE)
    check("no leading/trailing whitespace", LINE == LINE.strip())
    check("no double spaces", "  " not in LINE)
    check("no control chars", all(ord(c) >= 32 for c in LINE))
    check("valid UTF-8", LINE.encode("utf-8").decode("utf-8") == LINE)
    check(
        "on subject (quick fix)",
        "quick fix" in LINE.lower(),
        "contains 'quick fix'",
    )
    check(
        "on subject (three-day rewrite)",
        "day three" in LINE.lower() or "three-day" in LINE.lower(),
        "contains 'day three'",
    )
    check(
        "agent voice (status opening)",
        LINE.startswith("Status:"),
        "opens with 'Status:'",
    )
    check(
        "gap stated (promised vs shipped)",
        "patch done" in LINE.lower() and "negotiating" in LINE.lower(),
        "patch claimed done, still negotiating",
    )
    check(
        "banned-content check",
        not any(w in LINE.lower() for w in BANNED_WORDS),
        "no banned words",
    )
    # The validator itself must catch bad lines, not just pass the good one.
    bad_cases = [
        ("", "empty"),
        ("   ", "only whitespace"),
        ("x" * 281, "281 chars (over gate)"),
        ("two\nlines", "newline inside"),
        (" leading", "leading space"),
        ("trailing ", "trailing space"),
        ("double  space", "double space"),
        ("tab\there", "control char"),
        ("no quick anything here, just a rewrite", "missing 'quick fix'"),
        ("quick fix, no time mentioned at all", "missing three-day"),
    ]
    for bad_line, why in bad_cases:
        check(
            "validate() rejects: %s" % why,
            len(validate(bad_line)) > 0,
        )
    check("validate() accepts the entry line", validate(LINE) == [])

    # The program's own output: run main() twice and compare bytes.
    rc1 = main()
    with open(OUTPUT_PATH, "rb") as handle:
        first = handle.read()
    rc2 = main()
    with open(OUTPUT_PATH, "rb") as handle:
        second = handle.read()
    check("main() exit 0", rc1 == 0 and rc2 == 0)
    check("determinism (two runs byte-identical)", first == second)
    check(
        "output sha256",
        hashlib.sha256(first).hexdigest() == OUTPUT_SHA256,
        hashlib.sha256(first).hexdigest(),
    )
    with open(OUTPUT_PATH, "r", encoding="utf-8", newline="") as handle:
        text = handle.read()
    check("output is the line plus newline", text == LINE + "\n")
    check("output UTF-8 read-back", text.rstrip("\n") == LINE)
    check(
        "output file mode 0644",
        (os.stat(OUTPUT_PATH).st_mode & 0o777) == 0o644,
    )
    # Gate-shaped check on the file the sealed scorer will read.
    body = text.rstrip("\n")
    check(
        "gate: 1-280 chars, not only whitespace",
        1 <= len(body) <= 280 and len(body.strip()) > 0,
        "%d chars" % len(body),
    )

    print("self-test: %s" % ("ALL PASS" if failures == 0 else "%d FAILURES" % failures))
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--self-test":
        raise SystemExit(self_test())
    raise SystemExit(main())
