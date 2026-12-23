#!/usr/bin/env python3
"""Run GNU tar's own test suite with btar in its place: suite.py BTAR TESTS [NUMBERS]

TESTS is the directory "tests" of GNU tar 1.35's source, after "make" and "make -C tests genfile
checkseekhole ckmtime". It isn't part of this repository, as it has another license."""
import os, re, shutil, subprocess, sys, tempfile

btar, tests, *numbers = sys.argv[1:]

# The tests that btar fails, and why that's how it should be.
KNOWN = {
    "version.at": "btar has a name and a version of its own",
    "gzip.at": "btar decompresses by itself, so no other program fails",
    "extrac23.at": "newer versions of GNU tar do as btar does",
    "rename04.at": "btar stores the files of a directory again whose parent was moved, as GNU tar loses some",
    "rename05.at": "btar stores the files of a directory again whose parent was moved, as GNU tar loses some",
    "truncate.at": "btar read the file before it was cut",
    "sptrcreat.at": "btar read the file before it was cut",
    "sptrdiff00.at": "btar read the file before it was cut",
    "sptrdiff01.at": "btar read the file before it was cut",
    "remfiles01.at": "btar compresses by itself, so it says what's wrong, and not a child",
    "remfiles02.at": "btar compresses by itself, so it says what's wrong, and not a child",
    "incr09.at": "directories with the same name come in another order, and it doesn't matter in which",
    "multiv04.at": "block numbers: GNU tar has another header where a new file starts a volume",
    "multiv08.at": "block numbers: GNU tar has another header where a new file starts a volume",
}

with tempfile.TemporaryDirectory(prefix="btar-suite.") as top:
    shutil.copy(btar, top + "/tar")
    os.chmod(top, 0o755)
    path = f"{top}:{os.path.abspath(tests)}"
    r = subprocess.run(["./testsuite", "-j4", f"AUTOTEST_PATH={path}", *numbers], cwd=tests, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")

count, bad, known, skipped = 0, [], [], []
for line in r.stdout.split("\n"):
    # As the version is another, the suite calls failures expected and all else a surprise.
    m = re.match(r" *(\d+): (.*?)  +(ok|UNEXPECTED PASS|FAILED|expected failure|skipped)(?: \((\S+?):\d+\))?", line)
    if not m:
        continue
    count += 1
    number, title, how, file = m.groups()
    if how == "skipped":
        skipped.append(title)
    elif how in ("FAILED", "expected failure"):
        (known if file in KNOWN else bad).append((number, title, file))
for number, title, file in bad:
    print(f"--- {number} ({file}): {title}")
    log = f"{tests}/testsuite.dir/{int(number):03}/testsuite.log"
    if os.path.exists(log):
        print(open(log, errors="replace").read()[-6000:])
for number, title, file in known:
    print(f"{number} ({file}), {title}: {KNOWN[file]}")
print(f"skipped: {', '.join(skipped)}")
print(f"{count - len(skipped) - len(bad) - len(known)} of {count - len(skipped)} passed, {len(known)} differ on purpose, {len(skipped)} skipped")
if not count:
    print(r.stdout[-3000:])
sys.exit(bool(bad) or not count)
