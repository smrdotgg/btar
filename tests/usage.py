#!/usr/bin/env python3
"""Command lines that are wrong somehow: btar has to say and return what GNU tar does.

usage: usage.py BTAR [GNU_TAR]
"""
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

BTAR = os.path.abspath(sys.argv[1])
GNU = sys.argv[2] if len(sys.argv) > 2 else "/usr/bin/tar"

CASES = """
|
-f x.tar
-xtf x.tar
-c -x
--create --list
--test-label --create
-tf x.tar --foo
-tf x.tar -Q
-tf x.tar --exclude
-c -f
cC
xbf
-tf x.tar --verbose=3
-cf /dev/null --format=foo a
-cf /dev/null -H posi a
-cf /dev/null --sparse-version=1.x a
-cf /dev/null --level=x a
-tf x.tar --occurrence=x a
-tf x.tar --occurrence
-cf /dev/null --occurrence a
-cf /dev/null --starting-file=a a
-cf /dev/null --same-order --one-top-level a
-cf /dev/null --one-top-level=b a
-cf /dev/null --one-top-level --clamp-mtime a
--delete -f x.tar --one-top-level a
-xf nothing --one-top-level
-xf nothing.TAR --one-top-level
-x --one-top-level
-xPf nothing.tar --one-top-level
-tf nothing.tar --one-top-level=b -P
-dPf nothing.tar --one-top-level -k --skip-old-files
-xf nothing.tar --backup=zz
-xf nothing.tar --backup=n
-cf /dev/null --mode=zz a
-cf /dev/null --owner=foo:x a
-cf /dev/null --hole-detection=x a
-cf /dev/null --atime-preserve=x a
-cf /dev/null --warning=x a
-cf /dev/null --warning=no-x a
-cf /dev/null --warning=nofile a
-cf /dev/null --checkpoint=x a
-cf /dev/null --checkpoint-action=x a
-cf /dev/null --checkpoint-action=sleep=x a
-cf /dev/null --totals=FOO a
-cf /dev/null --backup=x a
-cf /dev/null --sort=x a
-cf /dev/null --sort=n a
-xf x.tar --strip-components=x
-cf /dev/null -b x a
-cf /dev/null -b 0 a
-cf /dev/null -b 2k a
-cf /dev/null --record-size=1000 a
-cf /dev/null --record-size=x a
-cf /dev/null -L x a
-cf /dev/null -L 1k a
-czjf /dev/null a
-czf /dev/null -I gzip a
-rzf x.tar a
-Azf x.tar x.tar
-cWzf /dev/null a
-cWMf /dev/null a
-xWf x.tar
-tWf x.tar
-uf - a
-rf - a
-cf /dev/null --pax-option=delete=x --format=gnu a
-f x.tar -f y.tar -c a
-xkf x.tar --skip-old-files
-Mzcf /dev/null a
-cf /dev/null
-cf /dev/null --
-cf /dev/null -C .
-cf /dev/null --newer=now -N yesterday a
-cf /dev/null --newer=./nof a
-cf /dev/null --mtime=./nof a
-cf /dev/null --clamp-mtime a
-cf /dev/null --transform=foo a
-cf /dev/null --transform=s/a/b/q a
-cf /dev/null --transform=s/a a
-cf /dev/null -T nof
-cf /dev/null -X nof a
-cf /dev/null --owner-map=badmap a
-cf /dev/null --quoting-style=foo a
-cf /dev/null --no-s a
-cf /dev/null --wild a
-cf /dev/null --to-command=a --to-command=b a
-xf x.tar --keep-old-files --overwrite
-xf x.tar -k -U
-xf x.tar --skip-old-files --keep-newer-files
-xf x.tar --overwrite-dir --no-overwrite-dir
-tf x.tar -k --keep-old-files
-xf x.tar --recursive-unlink -k
-xf x.tar --foo=3
-xf x.tar --no-s=3
--show-defaults
""".strip().split("\n")
if sys.platform == "darwin":
    # GNU tar as released has other defaults there, and lacks what Ubuntu fixed about this option.
    CASES = [c for c in CASES if c != "--show-defaults" and not ("--one-top-level" in c and c.startswith(("-c", "--delete")))]


def run(program, line, given, locale):
    """What a command does in a copy of the directory `given`, so that others at the same time don't matter."""
    with tempfile.TemporaryDirectory() as d:
        return run_in(shutil.copytree(given, d + "/w"), program, line, locale)


def run_in(cwd, program, line, locale):
    words = [] if line == "|" else line.split(" ")
    env = {"PATH": os.environ["PATH"], "LC_ALL": locale, "TZ": "UTC", "HOME": "/"}
    r = subprocess.run(["tar"] + words, executable=program, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                       capture_output=True, timeout=20)
    return r.returncode, r.stdout, r.stderr


def main():
    failed = 0
    with tempfile.TemporaryDirectory() as d:
        open(d + "/a", "w").close()
        with open(d + "/badmap", "w") as f:
            f.write("# a comment\nno-such-user root\n")
        subprocess.run([GNU, "-cf", "x.tar", "a"], cwd=d, check=True)
        jobs = [(c, l) for c in CASES for l in ("C", "C.UTF-8")]
        with ThreadPoolExecutor(4) as pool:
            ours = list(pool.map(lambda j: run(BTAR, j[0], d, j[1]), jobs))
            theirs = list(pool.map(lambda j: run(GNU, j[0], d, j[1]), jobs))
        for (line, locale), a, b in zip(jobs, ours, theirs):
            if a != b:
                failed += 1
                print(f"--- tar {line}   ({locale})\n  btar: {a}\n  tar:  {b}")
    print(f"{len(jobs) - failed} of {len(jobs)} the same")
    sys.exit(failed > 0)


main()
