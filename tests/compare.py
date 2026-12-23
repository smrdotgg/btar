#!/usr/bin/env python3
"""Compare files with archives (`--compare`), with btar and with GNU tar.

    tests/compare.py BTAR [GNU_TAR] [-k TEXT]
"""
import concurrent.futures, os, random, re, shutil, stat, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from craft import END, GNU, data, hdr, pax
from trees import TREES

args = sys.argv[1:]
only = ""
if "-k" in args:
    i = args.index("-k")
    only = args[i + 1]
    del args[i:i + 2]
btar = os.path.abspath(args[0])
gnu = shutil.which(args[1] if len(args) > 1 else "tar")
work = tempfile.mkdtemp(prefix="btar-compare.")
os.umask(0o022)
random.seed(11)
WHEN = 0o7000000000
ME = dict(uname=b"", gname=b"", uid=b"%07o\0" % os.getuid(), gid=b"%07o\0" % os.getgid())


def m(name, body=b"", **k):
    return hdr(name, size=len(body), **{**ME, **k}) + data(body)


def put(path, body=b"", mode=0o644):
    with open(path, "wb") as out:
        out.write(body)
    os.chmod(path, mode)
    os.utime(path, (WHEN, WHEN))


def place():
    """The files that the archives below are about."""
    os.mkdir("d", 0o755)
    os.symlink("a", "l")
    os.mkfifo("p", 0o644)
    put("f", b"hello")
    put("n")
    put("shut", b"hello", 0)
    put("shutn", b"", 0)
    os.link("f", "same")
    os.symlink("f", "to")
    os.symlink("loop", "loop")
    os.symlink("d", "dd")
    os.makedirs("q/d", 0o755)
    put("q/f", b"other")
    for name in "whole", "first", "later", "part", "tail", "end":
        with open("sparse-" + name, "wb") as out:
            out.truncate(3_000_000)
            out.seek(1_000_000)
            out.write(b"DATA")
        os.utime("sparse-" + name, (WHEN, WHEN))
        os.chmod("sparse-" + name, 0o644)


POKES = {"first": 100, "later": 5000, "part": 1_000_001, "tail": 1_003_520, "end": 2_999_999}

bad = b"hellO"
CRAFTED = {
    "directory": m(b"d/", kind=b"5", mode=b"0000755\0") + m(b"d/", kind=b"5") + m(b"d", kind=b"5", mode=b"0002755\0", uid=b"0000007\0") + END,
    "symlink": b"".join(m(b"l", kind=b"2", link=x) for x in (b"a", b"b", b"ab", b"", b"a/")) + m(b"l", kind=b"2", link=b"a", uid=b"0000007\0", mtime=b"1\0") + END,
    "fifo": m(b"p", kind=b"6") + m(b"p", kind=b"6", mode=b"0000664\0") + m(b"p", kind=b"6", uid=b"0000007\0") + m(b"p", kind=b"3", maj=b"0000001\0", minr=b"0000003\0") + END,
    "device": b"".join(m(b"/dev/null", kind=k, mode=mode, maj=a, minr=b) for k in (b"3", b"4") for mode in (b"0000666\0", b"0000644\0") for a in (b"0000001\0", b"0000002\0") for b in (b"0000003\0", b"0000004\0")) + END,
    "all": m(b"f", bad, mode=b"0000600\0", uid=b"0000007\0", gid=b"0000007\0", mtime=b"07000000001\0") + END,
    "named": hdr(b"f", size=5) + data(bad) + hdr(b"f", size=5, uname=b"nosuch", gname=b"nosuch", uid=b"0000007\0") + data(bad) + END,
    "sizes": m(b"f", b"hell") + m(b"f", b"hello!") + m(b"n") + m(b"n", b"x") + m(b"f", b"") + END,
    "kinds": b"".join(m(b"f", bad, kind=k) for k in (b"\0", b"7", b"Z")) + b"".join(m(b"f", b"hello", kind=k) for k in (b"\0", b"7", b"Z")) + END,
    "types": m(b"d") + m(b"f", kind=b"5") + m(b"f/") + m(b"d", kind=b"2", link=b"x") + m(b"d", kind=b"1", link=b"f") + m(b"l", b"x") + m(b"p", b"x") + m(b"p", kind=b"5") + m(b"l", kind=b"5") + m(b"l", kind=b"6") + END,
    "missing": b"".join(m(b"nope", kind=k, link=b"f") for k in (b"0", b"1", b"2", b"3", b"5", b"6")) + m(b"f", kind=b"1", link=b"nope") + m(b"nope", kind=b"1", link=b"nope2") + END,
    "below": b"".join(m(b"f/x", kind=k, link=b"f") for k in (b"0", b"1", b"2", b"3", b"5", b"6")) + m(b"f", kind=b"1", link=b"f/x") + END,
    "links": m(b"f", kind=b"1", link=b"same") + m(b"same", kind=b"1", link=b"f") + m(b"n", kind=b"1", link=b"f") + m(b"to", kind=b"1", link=b"f") + m(b"to", b"hello") + m(b"dd/", kind=b"5", mode=b"0000755\0") + END,
    "loop": m(b"loop", b"hello") + m(b"loop", kind=b"2", link=b"loop") + m(b"f", kind=b"1", link=b"loop") + END,
    "cut": m(b"f"), "cut1": hdr(b"f", size=5, **ME), "cut2": hdr(b"f", size=5, **ME) + b"hello", "cut3": m(b"f", b"hello"),
    "bits": m(b"f", b"hello", mode=b"0100644\0") + m(b"f", b"hello", mode=b"0004644\0") + m(b"f", b"hello", mode=b"7777644\0") + END,
    "dumpdir": m(b"d/", kind=b"D", mode=b"0000755\0") + m(b"d/", kind=b"D") + m(b"f", kind=b"D") + m(b"f", b"hello") + END,
    "volume": m(b"label", kind=b"V") + m(b"f", bad) + END,
    "goes-on": m(b"f", b"llo", kind=b"M") + END,
    "absolute": m(b"/f", bad) + m(b"../nope") + m(b"d/../f", bad) + m(b"l", kind=b"2", link=b"/a") + m(b"f", kind=b"1", link=b"/f") + END,
    "deep": m(b"q/f", bad) + m(b"q/d/", kind=b"5") + m(b"q/same", kind=b"1", link=b"q/f") + END,
    "odd": m(b"new\nline") + m("caf\u00e9".encode()) + m(b"back\\slash") + END,
    "shut": m(b"shut", bad) + m(b"shut", b"hello", mode=b"0000000\0") + m(b"shut", b"hell", mode=b"0000000\0") + m(b"shutn", mode=b"0000000\0") + END,
    "time": pax([(b"mtime", b"939524096.5")]) + m(b"f", b"hello") + pax([(b"mtime", b"939524096")]) + m(b"f", b"hello") + pax([(b"comment", b"x")]) + m(b"f", b"hello") + pax([(b"size", b"4")]) + m(b"f", b"hell") + END,
    "contents": m(b"d/", b"Yf\0Dg\0\0", kind=b"D", mode=b"0000755\0") + m(b"f", bad) + END,
    "empty": END, "junk": b"junk" * 200,
}

FORMS = ["whole", "first", "later", "part", "tail", "end"]
CASES = []
for name in CRAFTED:
    CASES += [(name, ["-d"]), (name, ["-dv"]), ("<" + name, ["-d"])]
CASES += [(name, ["-dhv"]) for name in ("symlink", "types", "links", "loop", "missing", "all")]
CASES += [(name, ["-dvR"]) for name in ("all", "missing", "sizes", "kinds", "empty")]
CASES += [(name, ["-dP"]) for name in ("absolute", "device")]
CASES += [("named", ["-d", "--numeric-owner"]), ("deep", ["-d", "--strip-components=1"]), ("deep", ["-dv", "--transform=s,q/,,", "--show-transformed-names"]), ("all", ["-d", "--one-top-level=."]), *((n, ["-dv", "--one-top-level=" + top]) for n in ("all", "deep") for top in ("q", "q/", "./q", "d", "z", "q/d")),
          ("all", ["-dO"]), ("all", ["-dk"]), ("all", ["-d", "--warning=none"]), ("all", ["--diff"]), ("all", ["--compare"]), ("sizes", ["-d", "f"]), ("sizes", ["-d", "n", "x"]),
          ("sizes", ["-d", "--exclude=f"]), ("sizes", ["-d", "--occurrence=2", "f"]), ("all", ["-d", "-C", "d"]), ("all", ["-d", "-C", "nope"]), ("all", ["-d", "--quoting-style=c"]), ("all", ["-d", "--atime-preserve"])]
SPARSE = ["gnu", "oldgnu", "posix", "0.0", "0.1"]
for form in SPARSE:
    CASES += [("sparse-" + form, ["-d"]), ("<sparse-" + form, ["-dv"])]
for form in "v7", "ustar", "gnu", "oldgnu", "pax":
    for tree in "mixed", "changed":
        for way in "", "<", "|":
            CASES += [(f"{way}{tree}-{form}", ["-d"]), (f"{way}{tree}-{form}", ["-dv"])]
for tree in "many", "many-changed":
    for way in "", "<", "|":
        CASES += [(f"{way}{tree}-gnu", ["-d"]), (f"{way}{tree}-gnu", ["-dvv"])]
CASES += [("mixed-pax.gz", ["-d"]), ("changed-pax.gz", ["-d"]), ("<changed-pax.gz", ["-dz"])]
if sys.platform == "darwin":
    # The version there compares with what's outside of that directory.
    CASES = [c for c in CASES if not any(a.startswith("--one-top-level") for a in c[1])]


def change(top):
    """Do something to every other file in a tree."""
    n = 0
    for base, dirs, files in os.walk(top):
        dirs.sort()
        for name in sorted(files + dirs):
            path = os.path.join(base, name)
            s = os.lstat(path)
            n += 1
            if n % 2:
                continue
            what = n // 2 % 9
            if stat.S_ISREG(s.st_mode) and what < 6:
                if what == 0:
                    os.chmod(path, s.st_mode ^ 0o011)
                elif what == 1:
                    os.utime(path, ns=(s.st_atime_ns, s.st_mtime_ns + random.choice((1000, 10 ** 9))))
                elif what < 5:
                    # The first byte, the last, or any.
                    with open(path, "r+b") as f:
                        if s.st_size:
                            at = (0, s.st_size - 1, random.randrange(s.st_size))[what - 2]
                            f.seek(at)
                            byte = f.read(1)
                            f.seek(at)
                            f.write(bytes([byte[0] ^ 1]))
                    os.utime(path, ns=(s.st_atime_ns, s.st_mtime_ns))
                else:
                    os.truncate(path, max(0, s.st_size + random.choice((-1, 1, 5000))))
            elif stat.S_ISDIR(s.st_mode):
                os.chmod(path, s.st_mode ^ 0o011)
            elif what == 6:
                os.unlink(path)
            elif what == 7:
                os.unlink(path)
                os.mkdir(path)
            elif what == 8:
                os.unlink(path)
                os.symlink("elsewhere", path)


def run(tool, case):
    name, argv = case
    way = name[0] if name[0] in "<|" else ""
    path = os.path.join(work, name.lstrip("<|") + ".tar")
    if path.endswith(".gz.tar"):
        path = path[:-4]
    tree = re.match("(mixed|changed|many-changed|many)-", os.path.basename(path))
    cwd = os.path.join(work, {"changed": "after", "many-changed": "after"}.get(tree[1], "before") if tree else "place")
    env = {"PATH": os.environ["PATH"], "LC_ALL": "C.UTF-8", "TZ": "UTC", "HOME": "/"}
    if way == "|":
        with subprocess.Popen(["cat", path], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as cat:
            r = subprocess.run(["tar"] + argv + ["-f", "-"], executable=tool, cwd=cwd, env=env, stdin=cat.stdout, capture_output=True, timeout=30)
            cat.stdout.close()
    elif way == "<":
        with open(path, "rb") as f:
            r = subprocess.run(["tar"] + argv + ["-f", "-"], executable=tool, cwd=cwd, env=env, stdin=f, capture_output=True, timeout=30)
    else:
        r = subprocess.run(["tar"] + argv[:1] + ["-f", path] + argv[1:], executable=tool, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
    # Newer versions don't quote these.
    return r.stdout.replace(b"\\:", b":"), re.sub(rb", [0-9.]+[KMGT]?i?B/s", b", SPEED", r.stderr).replace(b"\\:", b":"), r.returncode


def difference(a, b):
    la, lb = a.split(b"\n"), b.split(b"\n")
    n = next((i for i in range(min(len(la), len(lb))) if la[i] != lb[i]), min(len(la), len(lb)))
    show = lambda l: b"\n".join(l[n:n + 4])[:400]
    return f"line {n + 1} of {len(la)}/{len(lb)}\n    GNU  {show(la)!r}\n    btar {show(lb)!r}"


# GNU tar takes what a directory had in it for a header.
BETTER = {("contents", "-d"): (b"d: Contents differ\nf: Contents differ\n", b"", 1), ("contents", "-dv"): (b"d/\nd: Contents differ\nf\nf: Contents differ\n", b"", 1)}


def check(case):
    got = run(btar, case)
    want = BETTER.get((case[0].lstrip("<"), case[1][0])) or run(gnu, case)
    wrong = [f"  {what}: {difference(a, b)}" for what, a, b in zip(("stdout", "stderr"), want, got) if a != b]
    if want[2] != got[2]:
        wrong.append(f"  exit status: GNU {want[2]}, btar {got[2]}")
    return case, wrong


def main():
    os.chdir(work)
    for name, body in CRAFTED.items():
        with open(name + ".tar", "wb") as out:
            out.write(body)
    for d in "place", "before":
        os.mkdir(d)
    os.chdir("place")
    place()
    for form in SPARSE:
        extra = ["--format=pax", "--sparse-version=" + form] if form[0] == "0" else ["--format=" + form]
        subprocess.run([gnu, "-cSf", f"../sparse-{form}.tar", *extra, *("sparse-" + f for f in FORMS)], check=True)
    for name, at in POKES.items():
        with open("sparse-" + name, "r+b") as f:
            f.seek(at)
            f.write(b"!")
        os.utime("sparse-" + name, (WHEN, WHEN))
    os.chdir("../before")
    for tree in "mixed", "many":
        TREES[tree](tree)
    for form in "v7", "ustar", "gnu", "oldgnu", "pax":
        subprocess.run([gnu, "--sort=name", "--format=" + form, "-cf", f"../mixed-{form}.tar", "mixed"], stderr=subprocess.DEVNULL)
        os.link(f"../mixed-{form}.tar", f"../changed-{form}.tar")
    subprocess.run([gnu, "--sort=name", "-cf", "../many-gnu.tar", "many"], check=True)
    os.link("../many-gnu.tar", "../many-changed-gnu.tar")
    subprocess.run([gnu, "--sort=name", "--format=pax", "-czf", "../mixed-pax.gz", "mixed"], stderr=subprocess.DEVNULL)
    os.link("../mixed-pax.gz", "../changed-pax.gz")
    os.chdir(work)
    subprocess.run([gnu, "-C", "before", "-cf", "copy.tar", "--format=pax", "."], stderr=subprocess.DEVNULL)
    os.mkdir("after")
    subprocess.run([gnu, "-C", "after", "-xpf", "copy.tar"], stderr=subprocess.DEVNULL)
    change("after")
    cases = [c for c in CASES if only in c[0] + " " + " ".join(c[1])]
    failed = 0
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for case, wrong in pool.map(check, cases):
            if wrong:
                failed += 1
                print(f"{case[0]}: tar " + " ".join(case[1]))
                print("\n".join(wrong))
    print(f"{len(cases) - failed} of {len(cases)} the same")
    return failed > 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    finally:
        subprocess.run(["chmod", "-R", "u+rwx", work], stderr=subprocess.DEVNULL)
        shutil.rmtree(work)
