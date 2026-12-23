#!/usr/bin/env python3
"""Compare what btar and GNU tar do with archives on other machines: remote.py BTAR [GNU] [-k TEXT] [-v]

There's only one machine, and rmt.py is its rsh and rmt. Each scenario is a list of lines for bash, run
once with btar as tar, once with GNU tar. All that's printed has to be the same, and all files. Of lines
after "new", what they have to print is given, as GNU tar does something else there."""
import difflib, os, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor

args = [a for a in sys.argv[1:] if not a.startswith("-")]
only = sys.argv[sys.argv.index("-k") + 1] if "-k" in sys.argv else ""
if only:
    args.remove(only)
btar, gnu = os.path.abspath(args[0]), shutil.which(args[1] if len(args) > 1 else "tar")
here = os.path.dirname(os.path.abspath(__file__))
TREE = "umask 022; mkdir t x; for i in 1 2 3; do seq ${i}000 > t/f$i; done; head -c 200000 /dev/zero | tr '\\0' x > t/big; ln t/f1 t/h; ln -s f1 t/s; touch -h -t 202001010000 t/* t"
MAKE = f"{TREE}; tar --sort=name -cf a.tar t"
CLOSED = "tar: Error is not recoverable: exiting now\n"

SAME = {
    "create": [TREE, "tar --sort=name -cvf $H/a.tar t", "tar --sort=name -cf b.tar t; cmp a.tar b.tar", "rm a.tar; tar --sort=name -b1 -cf $H/a.tar t", "tar -b99 --totals --sort=name -cf me@$H/a.tar t 2>&1 | cut -d'(' -f1"],
    "read": [MAKE, "tar -tvvf $H/a.tar", "tar -xvf $H/a.tar -C x; diff -r t x/t", "tar -dvf $H/a.tar; touch t/f1; echo x > t/f2; tar -df $H/a.tar", "tar -xOf $H/a.tar t/f3 | cksum", "tar -tf $H/a.tar t/f1 --occurrence", "tar -b1 -tRf $H/a.tar", "tar -n -tf $H/a.tar", "tar --test-label -f $H/a.tar", "head -c 10240 a.tar > c.tar; tar -tf $H/c.tar", "seq 9999 > c.tar; tar -tf $H/c.tar", ": > c.tar; tar -tf $H/c.tar; tar -xf $H/c.tar"],
    "packed": [TREE, "tar --sort=name -czf $H/a.tgz t; tar -tzf $H/a.tgz; gzip -t a.tgz", "tar -xzf $H/a.tgz -C x; diff -r t x/t", "tar -I gzip -cf $H/b.tgz t/f1; tar -I gzip -tvf $H/b.tgz", "tar -caf $H/c.tgz t/f1; tar -zdf $H/c.tgz"],
    "append": [MAKE, "echo new > n; touch -t 202101010000 n; tar -rvf $H/a.tar n; tar -tvf a.tar", "tar -uvf $H/a.tar n; echo 2 > n; touch -t 202201010000 n; tar -uvf $H/a.tar n t; tar -tvf a.tar | cut -c1-35", "tar -b1 -rf $H/a.tar t/h; tar -tf a.tar", "tar -rf $H/new.tar n; tar -tf new.tar", "tar -Af $H/new.tar a.tar; tar -tf new.tar", "cp a.tar ./b:c; tar -Avf $H/new.tar b:c; tar -Af $H/new.tar $H/a.tar; tar -tf new.tar"],
    "large files": [f"{TREE}; for i in 1 9 3 40; do head -c ${{i}}00000 /dev/zero | tr '\\0' $i > t/l$i; done; touch -t 202001010000 t/l* t; tar --sort=name -cf a.tar t", "for i in 0 2; do export RMT_DELAY=$i; tar -tvf $H/a.tar; tar -xf $H/a.tar -C x t/f3 t/l9; tar -xOf $H/a.tar t/l3 | cksum; done; ls x/t", "echo new > n; touch -t 202101010000 n; tar -rvf $H/a.tar n; tar -b1 -tf $H/a.tar; tar -uvf $H/a.tar n t", "tar --delete -f $H/a.tar t/l1 t/l40; tar -tvf a.tar", "head -c 3000320 a.tar > c.tar; tar -tf $H/c.tar | tail -3"],
    "delete": [MAKE, "tar --delete -vf $H/a.tar t/f1 t/s; tar -tvf a.tar", "tar --delete -f $H/a.tar t/none; tar --delete -f $H/a.tar t/h; tar -tf a.tar", "tar --delete -f $H/a.tar t; tar -tf a.tar"],
    "volumes": [TREE, "tar --sort=name -cMf $H/1 -f $H/2 -f $H/3 -f $H/4 -L 100 -V vol t; ls", "tar -tvMf $H/1 -f $H/2 -f $H/3 -f $H/4", "tar -xMf $H/1 -f $H/2 -f $H/3 -f $H/4 -C x; diff -r t x/t", "tar -tMf $H/1 -f $H/3 -f $H/4 < /dev/null"],
    "verify": [TREE, "tar --sort=name -cWf $H/a.tar t"],
    "trouble": [MAKE, "tar -tf $H/none", "tar -cf $H/no/a.tar t", "tar -cf $H/t t", "tar --rsh-command=/nonexistent -tf $H/a.tar", "tar --force-local -tf $H/a.tar", "tar -tf ./$H/a.tar", "tar -tf $PWD/a:b"],
}
if sys.platform == "darwin":
    # Its gzip objects to the zeros with which GNU tar fills the last record.
    del SAME["packed"]
NEW = {
    "packed files": [TREE, ("tar -czf $H/a.tgz t; gzip -t a.tgz; tar -tzf $H/a.tgz t/f1; tar -xzf $H/a.tgz -C x; diff -r t x/t; tar -zdf $H/a.tgz", "t/f1\n")],
    "a full disk": [TREE, ("RMT_FULL=50000 tar -cf $H/a.tar t; echo $?", "tar: localhost\\:$PWD/a.tar: Cannot write: No space left on device\n" + CLOSED + "2\n"), ("RMT_FULL=50000 tar -czf $H/a.tar t t t; RMT_FULL=9 tar -I gzip -cf $H/a.tar t; echo $?", "tar: localhost\\:$PWD/a.tar: Cannot write: No space left on device\n" + CLOSED + "2\n")],
    "a connection that breaks off": [MAKE, ("RMT_BREAK=50000 tar -tf $H/a.tar; echo $?", "t/\nt/big\ntar: localhost\\:$PWD/a.tar: Cannot read: Input/output error\n" + CLOSED + "2\n"), ("RMT_BREAK=50000 tar -cf $H/b.tar t; echo $?", "tar: localhost\\:$PWD/b.tar: Cannot write: Input/output error\n" + CLOSED + "2\n"), ("RMT_BREAK=0 tar -rf $H/a.tar t; echo $?", "tar: localhost\\:$PWD/a.tar: Cannot read: Input/output error\n" + CLOSED + "2\n")],
    "a longer file": [MAKE, ("seq 99999 > c.tar; tar -cf $H/c.tar t/f1; wc -c < c.tar | tr -d ' '", "10240\n"), ("tar -rf $H/no/new.tar t; echo $?", "tar: localhost\\:$PWD/no/new.tar: Cannot open: No such file or directory\n" + CLOSED + "2\n")],
    "a program with options": [MAKE, ("RMT_LOG=log tar --rsh-command=\"python3 $HERE/rmt.py\" --rmt-command='/a b/rmt' -tf a@b@$H/a.tar t/f1; cat log", "t/f1\nlocalhost -l a@b /a b/rmt\n")],
    # Asking for each record and waiting for the answer would take 35 seconds.
    "a machine far away": [MAKE, ("for i in 1 2 3 4 5 6 7 8 9; do cp t/big t/$i; done; SECONDS=0; export RMT_DELAY=100; tar -cf $H/b.tar t && tar -tf $H/b.tar | wc -l | tr -d ' ' && tar -rf $H/b.tar t/f1 && tar --delete -f $H/b.tar t/1 && [ $SECONDS -lt 12 ] && echo fast enough; tar -df b.tar", "16\nfast enough\n")],
}


def play(tool, lines, top):
    """What the lines print."""
    os.makedirs(top + "/bin")
    os.symlink(tool, top + "/bin/tar")
    w = top + "/w"
    os.mkdir(w)
    env = {"PATH": f"{top}/bin:{os.environ['PATH']}", "LC_ALL": "C.UTF-8", "TZ": "UTC", "HOME": "/", "H": f"localhost:{w}", "HERE": here, "TAR_OPTIONS": f"--rsh-command={here}/rmt.py"}
    out = []
    for line in lines:
        r = subprocess.run(["bash", "-c", line], cwd=w, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=100)
        said = r.stdout.decode(errors="replace").replace(w, "$PWD")
        # GNU tar compresses in a process of its own, and gives up in its own way.
        said = re.sub(r"(?m)^tar \(child\): .*\n|^tar: Child returned status .*\n", "", said)
        # A volume has the time when it was made.
        said = re.sub(r"(?m)^(V-.* 0 )\S+ \S+", r"\1NOW", said)
        files = subprocess.run("find . -type f ! -name '*gz' ! -name '[0-9]' -exec cksum {} + | sort -k3", shell=True, cwd=w, capture_output=True).stdout.decode()
        out.append((line, f"{said}status {r.returncode}\n{files}", said))
    return out


def compare(name):
    top = tempfile.mkdtemp(prefix="btar-remote.")
    problems, good = [], 0
    try:
        if name in SAME:
            a, b = (play(tool, SAME[name], f"{top}/{n}") for n, tool in (("a", btar), ("b", gnu)))
            pairs = [(x[0], x[1], y[1]) for x, y in zip(a, b)]
        else:
            lines = NEW[name]
            a = play(btar, [l if isinstance(l, str) else l[0] for l in lines], top + "/a")
            pairs = [(x[0], x[2], l[1]) for x, l in zip(a, lines) if not isinstance(l, str)]
        for line, got, want in pairs:
            if "-v" in sys.argv:
                print(f"--- {name}: {line}\n{got}")
            if got == want:
                good += 1
            else:
                problems.append(f"--- {name}: {line}\n" + "".join(l + "\n" for l in list(difflib.unified_diff(want.split("\n"), got.split("\n"), lineterm="", n=1))[2:]))
    finally:
        shutil.rmtree(top)
    print("".join(problems), end="")
    return good, len(pairs)


with ThreadPoolExecutor(6) as pool:
    results = list(pool.map(compare, [n for n in (*SAME, *NEW) if only in n]))
same, count = sum(r[0] for r in results), sum(r[1] for r in results)
print(f"{same} of {count} the same")
sys.exit(same != count)
