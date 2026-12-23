#!/usr/bin/env python3
"""List archives with btar and GNU tar, many of them odd or damaged, and compare what they say.

usage: read.py BTAR [GNU_TAR] [-k TEXT]"""
import concurrent.futures, os, random, re, shutil, subprocess, sys, tempfile

from craft import CRAFTED, legion

args = sys.argv[1:]
only = ""
if "-k" in args:
    i = args.index("-k")
    only = args[i + 1]
    del args[i:i + 2]
btar = os.path.abspath(args[0])
gnu = shutil.which(args[1] if len(args) > 1 else "tar")
work = tempfile.mkdtemp(prefix="btar-read.")
random.seed(5)


def make_trees():
    def write(path, body=b""):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(body)
    for name in ("d/a", "d/s/b", "e/c", "z", "d/s/deep/x", "d/x.c", "d/s/y.c", "sp ace/new\nline", "D/A"):
        write("t/" + name, name.encode())
    write("t/big", random.randbytes(3_000_000))
    os.symlink("a", "t/d/soft")
    os.link("t/d/a", "t/e/hard")
    for i in range(3000):
        write(f"t/many/{i % 50}/{i}", bytes(i))
    names = ["d", "e", "z", "D", "sp ace", "big"]
    for i, (base, dirs, files) in enumerate(os.walk("t")):
        for n in dirs + files:
            os.utime(os.path.join(base, n), ns=(0, 1_500_000_000_123_456_789 + 10**14 * (len(n) * 37 % 100)), follow_symlinks=False)
    def tar(name, *rest):
        subprocess.run([gnu, "-C", "t", "--sort=name", "-cf", name + ".tar", *rest], check=True)
    for fmt in ("v7", "ustar", "gnu", "oldgnu", "pax"):
        tar("tree-" + fmt, "--format=" + fmt, *names)
    tar("many", "many")
    tar("labelled", "-V", "lab el", "d")
    tar("labelpax", "--format=pax", "-V", "lab el", "d")
    tar("twice", "d", "e", "z")
    subprocess.run([gnu, "-C", "t", "-rf", "twice.tar", "d/a", "z", "d/a"], check=True)
    tar("b1", "-b1", "z")


CASES = [["-tf", n] for n in CRAFTED] + [["-tvf", n] for n in CRAFTED] + [["-tvvRf", n] for n in CRAFTED] + [["-tvif", n] for n in CRAFTED if not n.startswith("malf")]
for t in ("tree-v7", "tree-ustar", "tree-gnu", "tree-oldgnu", "tree-pax", "many"):
    CASES += [["-tf", t], ["-tvf", t], ["-tRvf", t], ["-tvf", t, "--numeric-owner", "--full-time"], ["-tvf", t, "--utc", "--quoting-style=c"], ["-Rtf", t]]
for a in (
    ["d", "d"], ["d", "d/s"], ["d/s", "d"], ["--occurrence=2", "d/a"], ["--occurrence", "d"], ["--occurrence=2", "z", "d"], ["--occurrence=9", "z"], ["--occurrence=1", "z", "e/c"], ["--occurrence=1", "z"],
    ["--starting-file=e"], ["-K", "d/s/b"], ["-K", "nope"], ["-K", "e", "z"], ["-K", "e", "d"], ["-K", "z/"], ["-C", "nodir", "z"], ["-C", ".", "z"], ["--no-recursion", "d"], ["--no-recursion", "d", "--recursion", "e"],
    ["d/*"], ["--wildcards", "d/*", "q*"], ["--wildcards", "--no-wildcards-match-slash", "d/*"], ["--no-anchored", "c"], ["--ignore-case", "Z", "D/A"], [""], ["--no-anchored", "s"], ["d/s/b/"], ["z/"], ["d/s///"], ["./z"], ["d//s"],
    ["--exclude=d"], ["--exclude=d/s", "d"], ["d", "--exclude=d/s"], ["--exclude=*.c"], ["-T", "/dev/null"], ["-X", "/dev/null"], ["--transform=s/d/QQ/"], ["--transform=s/d/QQ/", "--show-transformed", "d"],
    ["--transform=s/d/QQ/", "--show-transformed", "QQ"], ["--strip-components=1", "--show-transformed"], ["-v", "--strip-components=1", "--show-transformed"], ["-v", "--strip-components=2", "--show-transformed"], ["--strip-components=1"],
    ["-v", "--transform=s/a/X/g", "--show-stored-names"], ["nope", "q[x]", "z", "a\\b"], ["--no-wildcards", "nope", "q[x]"], ["-N", "@1501000000"], ["--newer-mtime=@1501000000"], ["--index-file=INDEX", "-v"],
    ["--wildcards", "*a"], ["--wildcards", "[de]"], ["--wildcards", "d/s", "*"], ["--show-omitted-dirs", "d/s"], ["--totals", "z"], ["-O"], ["--warning=none"], ["-n"], ["--no-seek"], ["-b1"], ["-b", "40"], ["-V", "x"], ["-V", "*"],
):
    CASES.append(["-tf", "twice"] + a)
for a in (["d"], ["--show-transformed"], ["--show-transformed", "--strip=1"], ["--show-transformed", "--strip=2"], ["--show-transformed", "--transform=s,^,/r/,"], ["--show-transformed", "--transform=s,^,/r/,", "--strip=1"],
          ["-P"], ["-P", "--strip=1", "--show-transformed"], ["-P", "--show-transformed", "--transform=s,/abs,/q/,"], ["-P", "--show-transformed", "--transform=s,.*,,"], ["--transform=s,.*,,"], ["--transform=s,abs,X,RHs"],
          ["--transform=s,abs,X,r"], ["--transform=s,abs,X,Rs"], ["--exclude=*x"], ["--exclude=/abs"]):
    CASES.append(["-tvf", "changed"] + a)
for a in ([], ["-P"]):
    for b in ([], ["--strip=1"], ["--one-top-level=q"], *(["--transform=" + t] for t in ("s,^,r/,", "s,.*,r/,", "s,.*,r//,", "s,.*,,", "s,/,X,g", "s,$,/,", "s,$,\",", "flags=r;s,b,Q,;s,f,W,H", "s,b,Q,;flags=;s,f,W,"))):
        # As released, GNU tar tidies names before it puts them there. Ubuntu's doesn't.
        if "--one-top-level=q" not in b or not a and sys.platform != "darwin":
            CASES += [["-tf", "slashes", "--show-transformed"] + a + b, ["-tvf", "slashes", "--show-transformed", "--quoting-style=c"] + a + b]
CASES += [["-tRif", t] for t in ("twice", "zeros", "b1", "empty", "slashes")] + [["-tf", "twice", "--utc"], ["-tf", "slashes", "--utc", "-v"], ["-tf", "twice", "--warning=missing-zero-blocks"], ["-tf", "cutdata", "--warning=missing-zero-blocks"]]
CASES += [["-tf", "twice"] + a for a in (["-K", "d"], ["-K", "d*"], ["-K", "e", "e/c", "d*", "q?"], ["-N", "@1501000000", "d"], ["-C", "nodir", "z", "--exclude=z"], ["--wildcards", "--occurrence=2", "d", "d/*"])]
for t in ("labelled", "labelpax", "twice"):
    CASES += [["-tf", t], ["-tvf", t], ["-tRf", t]]
    for a in ([], ["-v"], ["lab el"], ["-v", "lab el"], ["-v", "xx"], ["-v", "l*"], ["-v", "xx", "lab el", "yy"], ["-V", "lab el"], ["-V", "xx"], ["-V", "l*"], ["--wildcards", "l*"], ["x", "--wildcards", "l*", "-v"]):
        CASES.append(["--test-label", "-f", t] + a)
    CASES += [["-tf", t, "-V", "lab el"], ["-tvf", t, "-V", "l*"], ["-tf", t, "-V", "nope"]]
CASES += [["-tf", "missing"], ["-tf", "missing", "-C", "nodir"], ["-tf", "text", "-C", "nodir", "-V", "x"], ["-tf", "zeros", "-V", "x"], ["-tf", "empty", "-V", "x"], ["-tf", "text", "-V", "x"], ["-tf", "names", "z"], ["-tf", "."], ["-tvvf", "b1"], ["-tvf", "b1"], ["-tf", "b1"], ["-tf", "b1", "-B"], ["-tf", "-"], ["-tf", "many", "many/7"], ["-tf", "many", "many/7", "many/49/49", "many/nope"], ["-tf", "many", "-T", "names"], ["-tvf", "many", "--exclude-from=names"],
          ["--test-label", "-f", "missing"], ["--test-label", "-f", "text"], ["--test-label", "-f", "empty"], ["--test-label", "-f", "zeros"]]
LEGIONS = ["legion-gnu", "legion-pax", "legion-cut", "legion-bad"]
CASES += [[o, n] + a for n in LEGIONS for o, *a in (["-tf"], ["-tvf"], ["-tRvf"], ["-tif"], ["-tvf", "3/500", "--wildcards", "2/*99*"], ["-tf", "-K", "4/9999"], ["-tf", "0/7", "--occurrence"], ["-xOvf", "1/8", "--no-anchored", "--wildcards", "*/77?"], ["-tvf", "--exclude=*1*"], ["-tf", "-b1"], ["-tvf", "-n"])
          # GNU tar gets the number of the block wrong if the member before had a long name.
          if (o, n) != ("-tRvf", "legion-bad")]
# These read from a pipe.
PIPED = [["-tvf", "-"], ["-tf", "-", "d"], ["-tvRf", "-"]]


def run(tool, case, n, which):
    source = None
    if case[0] == "<":
        source = case[1] + ".tar"
        case = case[2:]
    index = f"{n}.{which}.index"
    argv = [a + ".tar" if i > 0 and case[i - 1].startswith("-") and case[i - 1].endswith("f") and a not in ("-", ".") else a.replace("INDEX", index) for i, a in enumerate(case)]
    env = {"PATH": os.environ["PATH"], "LC_ALL": "C.UTF-8", "TZ": "Europe/Berlin", "HOME": "/"}
    body = open(source, "rb").read() if source else b""
    try:
        r = subprocess.run(["tar"] + argv, executable=tool, env=env, input=body, capture_output=True, timeout=20)
    except subprocess.TimeoutExpired:
        return b"", b"timed out", -1
    out = r.stdout
    if os.path.exists(index):
        out += open(index, "rb").read()
        os.unlink(index)
    return out, re.sub(rb", [0-9.]+[KMGT]?i?B/s", b", SPEED", r.stderr), r.returncode


def difference(a, b):
    la, lb = a.split(b"\n"), b.split(b"\n")
    n = next((i for i in range(min(len(la), len(lb))) if la[i] != lb[i]), min(len(la), len(lb)))
    show = lambda l: b"\n".join(l[n:n + 4])[:400]
    return f"line {n + 1} of {len(la)}/{len(lb)}\n    GNU  {show(la)!r}\n    btar {show(lb)!r}"


def check(job):
    n, case = job
    want = run(gnu, case, n, "gnu")
    if want[2] < 0:
        return case, []
    got = run(btar, case, n, "btar")
    wrong = [f"  {what}: {difference(a, b)}" for what, a, b in zip(("stdout", "stderr"), want, got) if a != b]
    if want[2] != got[2]:
        wrong.append(f"  exit status: GNU {want[2]}, btar {got[2]}")
    return case, wrong


try:
    os.chdir(work)
    for name, body in CRAFTED.items():
        with open(name + ".tar", "wb") as f:
            f.write(body)
    for name in LEGIONS:
        body = legion(name, name == "legion-pax")
        if name == "legion-cut":
            body = body[:len(body) // 3 * 2 + 77]
        elif name == "legion-bad":
            # Some headers are damaged.
            body = bytearray(body)
            for i in range(1000, len(body), 3_000_011):
                body[i // 512 * 512 + 100] ^= 1
        with open(name + ".tar", "wb") as f:
            f.write(body)
    make_trees()
    with open("names", "w") as f:
        f.write("".join(f"many/{i % 50}/{i}\n" for i in range(0, 3300, 3)))
    cases = CASES + [["<", n] + c for c in PIPED for n in list(CRAFTED) + ["tree-gnu", "many"]]
    jobs = [(n, c) for n, c in enumerate(cases) if only in " ".join(c)]
    failed = 0
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for case, wrong in pool.map(check, jobs):
            if wrong:
                failed += 1
                print("tar " + " ".join(case)[:300])
                print("\n".join(wrong))
    print(f"{len(jobs) - failed} of {len(jobs)} the same")
    sys.exit(failed > 0)
finally:
    shutil.rmtree(work)
