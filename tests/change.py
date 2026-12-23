#!/usr/bin/env python3
"""Append to archives, update them, join them and delete from them, with btar and with GNU tar.
The archives have to be the same afterwards.

    tests/change.py BTAR [GNU_TAR] [-k TEXT]
"""
import concurrent.futures, os, random, re, shutil, subprocess, sys, tempfile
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
work = tempfile.mkdtemp(prefix="btar-change.")
os.umask(0o022)
random.seed(3)
ENV = {"PATH": os.environ["PATH"], "LC_ALL": "C.UTF-8", "TZ": "UTC", "HOME": "/"}


def f(name, body=b"data\n", **k):
    return hdr(name, size=len(body), **k) + data(body)


CRAFTED = {
    "empty": b"", "zeros": END, "junk": b"junk", "noise": random.randbytes(1000), "noend": f(b"one") + f(b"two"), "part": f(b"one") + b"x" * 100, "cut": f(b"one") + hdr(b"two", size=3000) + b"x" * 512,
    "single": f(b"one") + bytes(512) + f(b"two") + END, "stale": f(b"one") + END + b"stale" * 9000, "garbage": f(b"one") + b"g" * 1024 + f(b"two") + END,
    "twice": f(b"one") + f(b"two") + f(b"one", b"again") + f(b"dir/one") + f(b"dir/two") + hdr(b"dir/", kind=b"5") + f(b"one") + END,
    "two-ends": f(b"one") + END + f(b"two") + f(b"three", b"3" * 3000) + END, "label": hdr(b"lab", kind=b"V") + f(b"one") + END,
    "long": hdr(b"././@LongLink", size=151, kind=b"L", magic=GNU) + data(b"n" * 150 + b"\0") + hdr(b"n" * 100, magic=GNU) + f(b"one") + END,
    "links": f(b"one") + hdr(b"two", kind=b"1", link=b"one") + hdr(b"three", kind=b"2", link=b"one") + END,
    "mixed-pax": pax([(b"path", b"renamed"), (b"comment", b"c" * 3000)]) + f(b"one") + f(b"two") + pax([(b"mtime", b"5.5")]) + f(b"three") + END,
    "mixed-last": f(b"two") + pax([(b"mtime", b"5.5")]) + f(b"one") + f(b"gnu", magic=GNU) + END,
    "global": pax([(b"comment", b"all")], kind=b"g") + f(b"one") + pax([(b"comment", b"more")], kind=b"g") + f(b"two") + END,
}

# What the archive starts as, and what is done to it in turn.
CASES = []
for form in "v7", "ustar", "gnu", "oldgnu", "pax":
    a = "old-" + form
    CASES += [(a, [["-rvf", "A", "small", "size/700000"]]), (a, [["-uvf", "A", "tree"]]), (a, [["-uvvf", "A", "tree", "small"], ["-uvf", "A", "tree", "small"]]), (a, [["-rRvf", "A", "size", "--format=pax"], ["-rvf", "A", "small"]]),
              (a, [["--delete", "-f", "A", "tree/links/a"]]), (a, [["--delete", "-vf", "A", "tree/size", "tree/names"]]), (a, [["--delete", "-f", "A", "tree"], ["-rf", "A", "small"]]), (a, [["--delete", "-f", "-", "tree/links", "tree/size/700000"]])]
for a in CRAFTED:
    CASES += [(a, [["-rf", "A", "small/a"]]), (a, [["-rvf", "A", "small/a"], ["-uvf", "A", "small/b", "small/a"]]), (a, [["-uf", "A", "small/a"]]), (a, [["-rf", "A"]]), (a, [["-rif", "A", "small/a"]])]
    if a in ("junk", "noise"):
        continue
    CASES += [(a, [["--delete", *more, "-f", "A", *names]]) for more in ([], *([["-i"]] if a != "stale" else []), ["-b1"]) for names in (["one"], ["two", "nope"], ["dir"], [])]
    CASES += [(a, [["--delete", "-f", "-", *names]]) for names in (["one"], ["two", "nope"], [])]
CASES += [("twice", [["--delete", "-f", "A", "--occurrence" + n, "one"]]) for n in ("", "=1", "=2", "=4")]
CASES += [("twice", [["--delete", "-f", "A", *a]]) for a in (["--wildcards", "*/one"], ["dir/one", "dir"], ["--no-recursion", "dir"], ["--exclude=dir/one", "dir"], ["--wildcards", "--no-anchored", "o*"], ["-T", "../names"])]
CASES += [("label", [["-rf", "A", "-V", v, "small/a"]]) for v in ("lab", "l*", "other")] + [("noend", [["-rf", "A", "-V", "lab", "small/a"]]), ("empty", [["-rf", "A", "-V", "lab", "small/a"]])]
CASES += [("label", [["--delete", "-f", "A", "-V", v, "one"]]) for v in ("lab", "x")]
CASES += [("none", [["-rf", "A", "small"], ["-rvf", "A", "small/b"], ["-uvf", "A", "small", "size"]]), ("none", [["-uf", "A", "small"]]), ("none", [["-rf", "A"]]), ("none", [["-rf", "A", "nope"]]), ("none", [["-rf", "A", "--format=pax", "small"]])]
CASES += [("old-gnu", [["-rf", "A", *a]]) for a in (["-C", "small", "a"], ["small/a", "-C", "/nope"], ["-C", "/nope", "a"], ["nope", "small/a"], ["small", "--exclude=a"], ["--exclude=a", "small"], ["size", "--exclude=a", "small", "--exclude=b"], ["../w/small/a", "small/a"], ["-T", "../list"],
                                                    ["--mtime=@5", "--owner=x:7", "--group=y:8", "--mode=600", "small"], ["-P", "../w/small"], ["--transform=s,small,large,", "small"], ["--sort=name", "size", "small"])]
CASES += [("old-gnu", [["-uvf", "A", *a]]) for a in (["-C", "tree", "links"], ["./tree"], ["tree/links/a", "tree/links/b"], ["--exclude=a", "tree"], ["tree", "--exclude=a"], ["nope"], ["--newer=@1650000000", "tree"], ["-h", "tree"], ["-T", "../list"], ["tree", "-C", "/nope"])]
CASES += [("old-gnu", [["-rf", "A", "-b" + b, "small"]]) for b in ("1", "7", "64")] + [("old-gnu", [["--delete", "-b" + b, "-f", "A", "tree/size"]]) for b in ("1", "7")]
CASES += [("old-gnu", [["-uf", "A", "--totals", "tree"]]), ("old-gnu", [["-rf", "A", "--totals", "size"]]), ("old-gnu", [["--delete", "--totals", "-f", "A", "tree/size"]])]
CASES += [("pack.gz", [[m, "-f", "A", "small"]]) for m in ("-r", "-u", "--delete")] + [("pack.gz", [["--delete", "-f", "-", "small"]])]
CASES += [("big", [["--delete", "-f", "A", "1"]]), ("big", [["--delete", "-f", "A", "2"], ["-rf", "A", "small"]]), ("big", [["--delete", "-f", "A", "3"]]), ("big", [["--delete", "-f", "-", "1", "3"]])]
# What GNU tar makes of several is no use, as it has marks for the end in between.
for one in ["old-gnu", "old-pax", "empty", "zeros", "noend", "label", "links", "mixed-pax", "none", "stale"]:
    CASES += [(one, [["-Af", "A", "../" + other + ".tar"]]) for other in ("old-gnu", "old-pax", "twice", "links", "big", "zeros", "empty", "noend", "nope", "global", "long")]
CASES += [("old-gnu", [["-rvWf", "A", "small"]]), ("old-gnu", [["-uvWf", "A", "small"]]), ("old-gnu", [["-rWf", "A", "--transform=s,s,z,", "small"]]), ("links", [["-rvWf", "A", "small"]]), ("old-gnu", [["-AvWf", "A", "../links.tar"]]), ("none", [["-rvvWf", "A", "small"]])]
CASES += [("old-gnu", [["-Af", "A"]]), ("old-gnu", [["-Af", "A", "nope"]]), ("old-gnu", [["-Af", "A", "-C", "small", "../../twice.tar"]]), ("pack.gz", [["-Af", "A", "../twice.tar"]]), ("old-gnu", [["-Avvf", "A", "../twice.tar"]])]
if sys.platform == "darwin":
    # There, GNU tar has the kind of file in the mode of this format.
    CASES = [c for c in CASES if c[0] != "old-oldgnu" or c[1][0][0] == "--delete"]


def run(tool, case, n, which):
    start, steps = case
    archive = os.path.join(work, f"{n}.{which}")
    if start != "none":
        shutil.copyfile(os.path.join(work, start + (".tar" if start != "pack.gz" else "")), archive)
    said = []
    for step in steps:
        if step[0].startswith("-u"):
            step = step + ["--sort=name"] if "-T" not in step else step
        if "-" in step:
            with open(archive, "rb") as old, open(archive + ".new", "wb") as new:
                r = subprocess.run(["tar"] + step, executable=tool, cwd=work + "/w", env=ENV, stdin=old, stdout=new, stderr=subprocess.PIPE, timeout=30)
            os.rename(archive + ".new", archive)
        else:
            r = subprocess.run(["tar"] + [archive if a == "A" else a for a in step], executable=tool, cwd=work + "/w", env=ENV, stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
        if "--delete" in step:
            # Either may leave more of it alone than the other.
            r.stderr = re.sub(rb"(bytes written: )[^,]*", rb"\1SOME", r.stderr)
        said.append((r.stdout or b"", re.sub(rb", [0-9.]+[KMGT]?i?B/s", b", SPEED", r.stderr.replace(archive.encode(), b"ARCHIVE")), r.returncode))
    body = b""
    if os.path.exists(archive):
        with open(archive, "rb") as f:
            body = f.read()
        if "-A" in steps[0][0]:
            body = subprocess.run([gnu, "-tvRf", archive], env=ENV, capture_output=True).stdout
        os.unlink(archive)
    return body, said


def members(body):
    """What is in it, up to its end."""
    r = subprocess.run([gnu, "-tvRf", "-"], input=body, env=ENV, capture_output=True)
    return r.stdout


def in_order(body):
    r = subprocess.run([gnu, "-tvvf", "-"], input=body, env=ENV, capture_output=True)
    return b"\n".join(sorted(r.stdout.split(b"\n")))


def difference(a, b):
    n = next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), min(len(a), len(b)))
    return f"byte {n} of {len(a)}/{len(b)} (block {n // 512})\n    GNU  {a[max(0, n - 60):n + 90]!r}\n    btar {b[max(0, n - 60):n + 90]!r}"


# GNU tar writes to these all the same, and what comes out isn't an archive or lost something.
REFUSED = (b"This does not look like a tar archive", 2)


def check(job):
    n, case = job
    # GNU tar loses members when it gets the archive from a pipe.
    same = (case[0], [[s if s != "-" else "A" for s in step] for step in case[1]])
    want, got = run(gnu, same, n, "gnu"), run(btar, case, n, "btar")
    wrong = []
    a, b = want[0], got[0]
    if case[0] in ("junk", "noise") and case[1][0][0] in ("-rf", "-rvf", "-uf", "-rif"):
        if len(case[1][0]) > 2 and (REFUSED[0] not in got[1][0][1] or got[1][0][2] != 2 or b != CRAFTED[case[0]]):
            wrong.append(f"  {got[1]}")
        return case, wrong
    if case[0] == "cut" and case[1][0][0] == "--delete":
        # GNU tar makes a mess of it.
        fine = got[1][0][2] == 2 and (b == CRAFTED["cut"] or "-" in case[1][0])
        return case, [] if fine else [f"  {got}"]
    if case[0] == "part" and "-A" not in case[1][0][0]:
        # GNU tar leaves what isn't a whole block, and spoils what comes after it.
        r = subprocess.run([gnu, "-tf", "-"], input=b, env=ENV, capture_output=True)
        return case, [f"  {got[1]} {r}"] if r.returncode or got[1][-1][2] != (case[1][0][-1] in ("nope", "dir")) * 2 or b[1024:1124] == b"x" * 100 and "-r" in case[1][0][0] else []
    if case[1][0][0] == "--delete" and (case[0] in ("global", "garbage", "two-ends") or "-" in case[1][0]):
        # It loses what is meant for all members, too, and leaves what is no member at all.
        a, b = in_order(a), in_order(b)
        if case[0] == "garbage":
            want[1][:] = got[1][:]
    if len(a) != len(b) and members(a) == members(b):
        # GNU tar leaves more or fewer zeros at the end, depending on where records ended before.
        a = b
    updated = any(s[0].startswith("-u") for s in case[1])
    if updated and a != b and len(a) == len(b):
        # GNU tar goes through what is to be updated in an order of its own.
        a, b = in_order(a), in_order(b)
        for said in want[1], got[1]:
            # Columns get wider on the way, too.
            said[:] = [(b"\n".join(sorted(re.sub(rb" +", b" ", s[0]).split(b"\n"))), *s[1:]) for s in said]
    if a != b:
        wrong.append("  archive: " + difference(a, b))
    for i, (x, y) in enumerate(zip(want[1], got[1])):
        for what, p, q in zip(("stdout", "stderr", "exit status"), x, y):
            if p != q:
                wrong.append(f"  {what} of step {i + 1}:\n    GNU  {p!r}\n    btar {q!r}")
    return case, wrong


def main():
    os.mkdir(work + "/w")
    os.chdir(work + "/w")
    TREES["mixed"]("tree")
    for form in "v7", "ustar", "gnu", "oldgnu", "pax":
        subprocess.run([gnu, "--sort=name", "--format=" + form, "-cf", f"../old-{form}.tar", "tree"], stderr=subprocess.DEVNULL)
    n = 0
    for base, dirs, files in os.walk("tree"):
        dirs.sort()
        for name in sorted(files + dirs):
            n += 1
            if n % 5 == 0:
                os.utime(os.path.join(base, name), (1.65e9, 1.65e9 + n), follow_symlinks=False)
            elif n % 7 == 0:
                os.utime(os.path.join(base, name), (1.5e9, 1.5e9 + n), follow_symlinks=False)
    os.mkdir("small")
    for i, name in enumerate("abc"):
        with open("small/" + name, "wb") as out:
            out.write(name.encode() * (400 * i + 1))
        os.utime("small/" + name, (1.61e9, 1.61e9))
    os.utime("small", (1.61e9, 1.61e9))
    shutil.copytree("tree/size", "size", copy_function=shutil.copy2)
    with open("../list", "w") as out:
        out.write("small/a\nsmall/c\n")
    with open("../names", "w") as out:
        out.write("dir/one\ntwo\n")
    for name, body in CRAFTED.items():
        with open(f"../{name}.tar", "wb") as out:
            out.write(body)
    with open("../big.tar", "wb") as out:
        for i in b"123":
            body = bytes([i]) * 3_000_001
            out.write(f(bytes([i]), body))
        # GNU tar spoils it when its records aren't full.
        out.write(bytes(10240 - out.tell() % 10240))
    subprocess.run([gnu, "-czf", "../pack.gz", "small"], check=True)
    jobs = [(n, c) for n, c in enumerate(CASES) if only in c[0] + " " + " ".join(" ".join(s) for s in c[1])]
    failed = 0
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for case, wrong in pool.map(check, jobs):
            if wrong:
                failed += 1
                print(f"{case[0]}: " + "; ".join("tar " + " ".join(s) for s in case[1]))
                print("\n".join(wrong))
    print(f"{len(jobs) - failed} of {len(jobs)} the same")
    return failed > 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    finally:
        shutil.rmtree(work)
