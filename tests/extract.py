#!/usr/bin/env python3
"""Extract archives with btar and GNU tar, and compare the files, what both say, and how they exit.

usage: extract.py BTAR [GNU_TAR] [-k TEXT]"""
import concurrent.futures, gzip, hashlib, os, random, re, resource, shutil, signal, stat, subprocess, sys, tempfile, time

from craft import CRAFTED, END, GNU, data, hdr, pax
from trees import TREES

args = sys.argv[1:]
only = ""
if "-k" in args:
    i = args.index("-k")
    only = args[i + 1]
    del args[i:i + 2]
btar = os.path.abspath(args[0])
gnu = shutil.which(args[1] if len(args) > 1 else "tar")
work = tempfile.mkdtemp(prefix="btar-extract.")
began = time.time()
cores = os.sched_getaffinity(0) if sys.platform == "linux" else None
os.umask(0o022)


def f(name, body=b"data\n", **k):
    return hdr(name, size=len(body), **k) + data(body)


def d(name, mode=0o755, **k):
    return hdr(name, kind=b"5", mode=b"%07o\0" % mode, **k)


def l(name, target):
    return hdr(name, kind=b"2", link=target)


def h(name, target):
    return hdr(name, kind=b"1", link=target)


def called(new, old):
    """No two of these may only differ in case, as macOS takes them for one."""
    return {"L": "s"}.get(new, new) + {"D": "n"}.get(old, old)


def over():
    """Every kind of member, where every kind of file is already."""
    parts = [f(b"src")]
    for new in "fdlLhp":
        for old in "fedDlkp":
            n = called(new, old).encode()
            parts.append({"f": f(n, b"new\n"), "d": d(n + b"/", 0o750), "l": l(n, b"new"), "L": l(n, b"../new"), "h": h(n, b"src"), "p": hdr(n, kind=b"6")}[new])
    return b"".join(parts) + END


def occupied(top):
    """What is there before that."""
    for new in "fdlLhp":
        for old in "fedDlkp":
            n = f"{top}/{called(new, old)}"
            if old in "fe":
                with open(n, "w") as out:
                    out.write("old\n" if old == "f" else "")
                if old == "e":
                    os.chmod(n, 0o400)
            elif old in "dD":
                os.mkdir(n, 0o700)
                if old == "D":
                    open(n + "/in", "w").close()
                    os.utime(n + "/in", (1e9, 1e9))
            elif old == "l":
                os.symlink("dangling", n)
            elif old == "k":
                os.makedirs(top + "/real", exist_ok=True)
                os.symlink("real", n)
            else:
                os.mkfifo(n)
            os.utime(n, (1.1e9, 1.1e9), follow_symlinks=False)


def jumble(seed, targets=(b"a", b"b", b"d", b"d/e", b"e")):
    """Members that get in each other's way, enough of them that several workers are at it."""
    r = random.Random(seed)
    names = [b"a", b"b", b"c", b"d", b"d/a", b"d/b", b"d/e", b"d/e/a", b"d/e/f/g", b"b/a", b"b/c", b"c/x/y", b"q", b"r/a"]
    parts = []
    for i in range(400):
        n = r.choice(names)
        k = r.random()
        if k < 0.6:
            parts.append(f(n, bytes([i % 256]) * r.choice((0, 5, 3000, 20000, 100000, 300000 if i % 9 == 0 else 100))))
        elif k < 0.7:
            parts.append(d(n + b"/", r.choice((0o755, 0o700, 0o777))))
        elif k < 0.8:
            parts.append(l(n, r.choice([t for t in targets if t[:1] in b"./" or t > n] or [b"e"])))
        elif k < 0.95:
            parts.append(h(n, r.choice(names)))
        else:
            parts.append(hdr(n, kind=b"6"))
        # Files that nothing happens to, so that jobs fill up.
        parts.append(f(b"free/%d/%d" % (i % 7, i), b"x" * r.choice((10, 4000, 30000))))
    return b"".join(parts) + END


MADE = {
    "abs": f(b"/abs/x") + f(b"../up/y") + f(b"a/../b") + h(b"h", b"/abs/x") + l(b"s", b"/etc/passwd") + l(b"s2", b"../x") + l(b"s3", b"abs/x") + END,
    "through": l(b"l", b"/tmp") + f(b"l/evil") + l(b"n", b"../q") + f(b"n/bad") + d(b"n/dir/") + l(b"n/link", b"x") + hdr(b"n/fifo", kind=b"6") + h(b"h", b"n/bad") + h(b"n/h", b"l") + h(b"other", b"n") + f(b"other/bad") + f(b"n/x/y/z") + END,
    "inside": d(b"sub/") + l(b"m", b"sub") + f(b"m/ok") + f(b"m/new/deep") + f(b"sub/ok2") + END,
    "types": hdr(b"p", kind=b"6") + f(b"u", kind=b"Z") + f(b"c7", kind=b"7") + f(b"N", kind=b"N") + hdr(b"lab", kind=b"V", magic=GNU) + f(b"M", kind=b"M") + hdr(b"e") + f(b"c8", kind=b"7") + END,
    "dups": f(b"a", b"1\n") + f(b"a", b"2\n") + d(b"d/") + f(b"d", b"file over dir\n") + f(b"b", b"b") + d(b"b/") + f(b"b/in", b"x") + d(b"b/", 0o700) + l(b"b/in", b"zz") + d(b"b/in/") + END,
    "stays": l(b"d/b", b"/nowhere") + l(b"d/c", b"../x") + l(b"d/e", b".") + h(b"d/b", b"no/b") + h(b"d/c", b"no/c") + h(b"d/e", b"no/e") + END,
    "hard": f(b"a") + h(b"b", b"a") + h(b"c", b"nowhere") + h(b"a", b"a") + f(b"b", b"new b\n") + h(b"x/y/z", b"a") + h(b"x/n/z", b"nope") + END,
    "modes": d(b"ro/", 0o555) + f(b"ro/f", mode=b"0004755\0") + f(b"ro/g", mode=b"0000000\0") + d(b"ro/s/", 0o000) + f(b"ro/s/h", mode=b"0000666\0") + f(b"t", mode=b"0001777\0") + d(b"st/", 0o1777) + d(b"sg/", 0o2775) + f(b"sg/x") + END,
    "implied": f(b"i/j/k") + d(b"i/", 0o700, mtime=b"01000000000\0") + f(b"i/j/m/n/o") + l(b"p/q/r", b"s") + hdr(b"t/u/v", kind=b"6") + d(b"w/x/y/") + END,
    "when": f(b"f", mtime=b"77777777777\0") + f(b"old", mtime=b"\xff" * 11 + b"\xfe") + f(b"zero", mtime=b"00000000000\0") + d(b"d/", mtime=b"77777777777\0") + l(b"l", b"x") + pax([(b"mtime", b"1234567890.123456789")]) + f(b"p") + END,
    "dot": d(b"./", 0o711) + f(b"./x") + f(b".") + END, "blanks": f(b"") + f(b"d/.") + f(b"d/./e") + f(b"g/") + f(b"h//i///j") + END,
    "over": over(), "big": f(b"one", b"1" * 5_000_000) + f(b"two", bytes(3_000_000)) + f(b"three") + h(b"four", b"one") + f(b"one", b"again") + END,
    "cutbig": hdr(b"big", size=4_000_000) + b"z" * 3_000_000, "cutbig2": f(b"a") + d(b"d/") + f(b"d/x") + hdr(b"big", size=3_000_000) + b"z" * 10240 * 50,
    "sparsebad": hdr(b"s", kind=b"S", size=512, magic=GNU, tail=((386, b"%011o\0%011o\0" % (512, 5120)), (483, b"%011o\0" % 9000))) + b"a" * 512 + f(b"g") + END,
    "sparsebig": hdr(b"s", kind=b"S", size=400_384, magic=GNU, tail=((386, b"%011o\0%011o\0%011o\0%011o\0" % (512, 400_000 - 512 * 200, 10_000_000, 102784)), (483, b"%011o\0" % 20_000_000))) + b"ab" * 200192 + f(b"g") + END,
}
# The same files to macOS, two at a time. The second of them has to win.
MADE["case"] = b"".join(f(b"%s/%s%d" % (d, n, i), n * (i * 97)) for i in range(150) for d, n in ((b"dir", b"name"), (b"Dir", b"NAME"))) + END
# Files that are written in parts, by several threads.
LINES = b"".join(b"%015d\n" % i for i in range(20 << 16))
MADE["vast"] = f(b"a") + f(b"v1", LINES) + h(b"v2", b"v1") + f(b"v1", b"again") + f(b"d/v3", LINES[5:17_000_000]) + d(b"d/", 0o711) + f(b"v4", LINES[1:5_000_000]) + l(b"v4", b"x") + d(b"v5/") + f(b"v5", LINES[7:]) + f(b"v6", LINES[:4_500_001]) + f(b"v6", LINES[9:]) + h(b"v7", b"v6") + f(b"z", mode=b"0000600\0") + END
MADE["vast2"] = l(b"out", b"/nowhere") + f(b"out/v1", LINES) + l(b"in", b"d") + f(b"in/v2", LINES[3:]) + f(b"d/v2", LINES[4:]) + f(b"no/v3", LINES[2:], mode=b"0004755\0") + f(b"e") + END
MADE["cutvast"] = f(b"a") + f(b"v1", LINES)[:-3_000_000]
ALONE = {}
for i in range(12):
    MADE[f"jumble{i}"] = jumble(i)
    # Links that lead out are made at the end. GNU tar sometimes puts them in place of files that came later.
    ALONE[f"tangle{i}"] = jumble(i, (b"a", b"b", b"d/e", b"/nowhere", b"../x", b"z/../c"))

# Each case is what's there before, the archive, and options.
CASES = [("", n, ["-x"]) for n in CRAFTED] + [("", n, ["-xv"]) for n in CRAFTED] + [("", n, ["-xvv"]) for n in MADE] + [("", n, ["-xP"]) for n in ("inside", "dups", "hard", "modes")]
CASES += [("", n, ["-xp"]) for n in ("modes", "implied", "tree-pax")] + [("", n, ["-xm"]) for n in ("modes", "when", "tree-gnu")]
CASES += [("", f"tree-{f}", ["-x"]) for f in ("v7", "ustar", "gnu", "oldgnu", "pax", "many")] + [("", "tree-many", ["-xv"])]
CASES += [("", n, [o, "-O"]) for o in ("-x", "-xvv") for n in ("types", "implied", "hard", "sparse", "sparse2", "sparsepax1", "over", "abs", "when", "cutdata", "cutbig", "tree-gnu")]
CASES += [("", n, ["-xv", "--to-command=env | grep ^TAR_ | grep -v '^TAR_[AC]TIME' | sort; cat"] + a) for n in ("types", "implied", "hard", "sparse", "sparsepax1", "abs", "when", "cutdata") for a in ([], ["--transform=s/a/b/", "-b1"])]
CASES += [("", "tree-" + n, ["-x", "--to-command=echo $TAR_FORMAT $TAR_UNAME $TAR_MODE $TAR_MTIME; cat"]) for n in ("v7", "ustar", "gnu", "oldgnu", "pax")]
CASES += [("", "hard", ["-xv", "--to-command=cat; exit 3"] + a) for a in ([], ["--ignore-command-error"], ["-O"])] + [("", "hard", ["-xv", "--to-command=cat; kill -9 $$"]), ("", "hard", ["-x", "--to-command=/nonexistent"])]
for a in (["--backup=simple"], ["--backup=numbered"], ["--backup=t", "--suffix=.b"], ["--backup", "-k"], ["--backup", "-U"], ["--backup", "--overwrite"], ["--backup", "--skip-old-files"], ["--backup=simple", "--suffix=/x"], ["--backup=simple", "--suffix="], ["--backup=off"]):
    CASES.append(("backups", "over", ["-xv"] + a))
for a in ([], ["-k"], ["--overwrite"], ["--overwrite"], ["-U"], ["--skip-old-files"], ["--keep-newer-files"], ["--no-overwrite-dir"], ["--keep-directory-symlink"], ["--recursive-unlink"], ["--backup"], ["--backup=numbered"], ["--suffix=.x"], ["-U", "--recursive-unlink"], ["--skip-old-files", "-v"]):
    CASES.append(("occupied", "over", ["-xv"] + a))
    CASES.append(("itself", "tree-small", ["-xv"] + a))
for a in (["-C", "o"], ["-C", "nope"], ["mixed/links", "-C", "nope", "mixed/size"], ["mixed/links", "-C", "o", "mixed/size/1"], ["mixed/links", "mixed/nope"], ["--one-top-level"], ["--one-top-level=top/x"], ["--strip-components=1"], ["--strip-components=2", "-v"],
          ["--strip-components=2", "-v", "--show-transformed"], ["--transform=s/mixed/q/"], ["-v", "--transform=s,links/,,"], ["--exclude=links"], ["--exclude=*1*", "-v"], ["-vv", "mixed/links/sub"], ["--totals", "mixed/size"], ["-R", "-v", "mixed/links"], ["-K", "mixed/links", "mixed/size"],
          ["--occurrence=1", "mixed/links/a"], ["--wildcards", "*/a"], ["-O", "mixed/size/512", "mixed/links"], ["-O", "-v", "mixed/size/1", "mixed/links"], ["--no-same-permissions"], ["-p", "mixed/modes"], ["-o", "mixed/links"], ["--same-order", "mixed/links"], ["--delay-directory-restore", "mixed/modes"],
          ["--numeric-owner", "mixed/links"], ["--no-recursion", "mixed/links"], ["--checkpoint=1000", "mixed/links"], ["-i"], ["-B", "mixed/links"]):
    CASES.append(("o", "tree-gnu", ["-x"] + a))
for a in (["--backup", "--keep-newer-files"], ["--backup", "--recursive-unlink"], ["--backup", "-h"], ["--backup", "--keep-directory-symlink"], ["--backup", "--no-overwrite-dir"], ["--backup", "--keep-newer-files", "--keep-directory-symlink"],
          ["--keep-newer-files", "--keep-directory-symlink"], ["--keep-newer-files", "-h"], ["--keep-newer-files", "--warning=no-ignore-newer"], ["--recursive-unlink", "--keep-directory-symlink"], ["-N", "@1000000000"]):
    CASES += [("occupied", "over", ["-xv"] + a), ("backups", "over", ["-xvv"] + a), ("itself", "tree-small", ["-xv"] + a), ("", "hard", ["-xv"] + a), ("itself", "itself", ["-xv"] + a)]
# GNU tar takes `/i` for what is left of `h//i`.
for a in ([], ["--strip=1", "--exclude=h//i"], ["--one-top-level=q"], ["--one-top-level=./q//r/"], ["--one-top-level=f"], ["--one-top-level=f/g"], ["--one-top-level=f", "--transform=s,^,./,"], ["--one-top-level=q", "--show-transformed", "--quoting-style=c"]):
    CASES += [(b, "slashes", ["-xv"] + a) for b in ("", "occupied")]
CASES += [("", "stays", ["-xv", a]) for a in ("-P", "-k", "-U", "--overwrite", "--skip-old-files", "--recursive-unlink")]
CASES += [("", "tree-small", ["-xv"] + a) for a in (["-K", "tags"], ["-K", "tags/plain"], ["-K", "mixed/links/s*"], ["-N", "@1501000000"])]
CASES += [("closed", "tree-small", ["-xv"]), ("closed", "implied", ["-xv"]), ("closed", "over", ["-xv"]), ("", "missing", ["-x"]), ("", "abs", ["-xv", "--transform=s,abs,../q,"]), ("alias", "inside", ["-xv"]), ("alias", "aliased", ["-x"])]
CASES += [(b, n, ["-xv"] + a) for b in ("", "<") for n in ALONE for a in ([], ["-P"], ["-k"])]
CASES += [("<", n, ["-xv"]) for n in list(MADE) + ["tree-gnu", "tree-many", "short3", "cutdata", "cutdata2", "sparse", "sparse2", "sparsepax1"]]
MADE["aliased"] = b"".join(f(b"%s/%d" % (r, i % 40), bytes([i % 256]) * 9000) for i in range(600) for r in ((b"one", b"two")[i % 2],)) + END
# Compressed archives, and files that can't be written to the end.
PACKED = ["vast", "vast2", "cutvast", "big", "cutbig", "cutbig2", "over", "dups", "hard", "sparse", "sparse2", "tree-gnu"]
CASES += [("", n + "." + z, ["-xv"]) for n in PACKED for z in ("gz", "zst")] + [("occupied", "over.gz", ["-xv", "-k"])]
CASES += [("", n, ["-xv", o]) for n in ("vast", "vast.gz") for o in ("-k", "--overwrite", "-U")]
CASES += [("limit", n, ["-x"]) for n in ("vast", "vast.gz", "big", "big.gz")]
if sys.platform == "darwin":
    # GNU tar has no fixes there that Ubuntu made for directories, and loses its way in archives with empty names.
    CASES = [c for c in CASES if "--no-overwrite-dir" not in c[2] and c[1] != "blanks" and not any(a.startswith("--one-top-level") for a in c[2]) and "oldgnu" not in c[1]]


def prepare(name, top):
    """Put things in the way."""
    if name == "occupied":
        occupied(top)
    elif name == "o":
        os.mkdir(top + "/o")
    elif name == "backups":
        occupied(top)
        for n in ("ff~", "fe.~1~", "fd.~3~", "lf.~9~", "lf.~10~", "lf.~11x~", "lf.~012~", "lf.~~", "pf.~99999~", "pf.~7~", "hf.~1"):
            with open(f"{top}/{n}", "w") as out:
                out.write("backup")
        os.mkdir(top + "/fl~")
        open(top + "/fl~/in", "w").close()
    elif name == "itself":
        subprocess.run([gnu, "-C", top, "-xf", f"{work}/tree-small.tar"], check=True)
        with open(top + "/tags/plain/x", "w") as out:
            out.write("changed")
        os.utime(top + "/tags/plain/x", (9e8, 9e8))
        os.utime(top + "/tags/tagged/x", (1.7e9, 1.7e9))
        os.unlink(top + "/tags/plain/TAG/z")
    elif name == "alias":
        os.mkdir(top + "/real")
        for n in ("one", "two", "sub"):
            os.symlink("real", f"{top}/{n}")
    elif name == "closed":
        os.chmod(top, 0o500)


def little():
    """Let no file become larger than this."""
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))


def snapshot(top):
    """Everything that's in a directory."""
    out = {}
    inodes = {}
    for base, dirs, files in os.walk(top):
        for name in dirs + files + ([""] if base == top else []):
            path = os.path.join(base, name)
            s = os.lstat(path)
            shown = os.path.relpath(path, top)
            kind = stat.S_IFMT(s.st_mode)
            what = ""
            if kind == stat.S_IFLNK:
                what = os.readlink(path)
            elif kind == stat.S_IFREG:
                if not s.st_mode & 0o400:
                    os.chmod(path, 0o600)
                with open(path, "rb") as body:
                    what = hashlib.md5(body.read()).hexdigest()
            elif kind == stat.S_IFDIR and s.st_mode & 0o500 != 0o500:
                os.chmod(path, 0o700)
            when = "now" if began - 60 < s.st_mtime < began + 3600 else s.st_mtime_ns
            if kind != stat.S_IFDIR:
                inodes.setdefault(s.st_ino, []).append(shown)
            out[shown] = [stat.filemode(s.st_mode), 0 if kind == stat.S_IFDIR else s.st_size, when, what, s.st_ino]
    for v in out.values():
        v[4] = sorted(inodes.get(v[4], []))[:1]
    return out


def run(tool, case, n, which):
    before, name, argv = case
    top = f"{work}/{n}.{which}"
    os.mkdir(top)
    limit = before == "limit"
    env = {"PATH": os.environ["PATH"], "LC_ALL": "C.UTF-8", "TZ": "Europe/Berlin", "HOME": "/"}
    prepare(before, top)
    try:
        if before == "<":
            with subprocess.Popen(["cat", f"{work}/{name}.tar"], stdout=subprocess.PIPE) as cat:
                r = subprocess.run(["tar"] + argv + ["-f", "-"], executable=tool, cwd=top, env=env, stdin=cat.stdout, capture_output=True, timeout=30)
                cat.stdout.close()
        else:
            # Options for names come after the archive.
            r = subprocess.run(["tar", argv[0] + "f", f"../{name}.tar"] + argv[1:], executable=tool, cwd=top, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=30, restore_signals=not limit, preexec_fn=little if limit else None)
        said = r.stdout, r.stderr, r.returncode
    except subprocess.TimeoutExpired:
        said = b"", b"timed out", -1
    os.chmod(top, 0o700)
    files = snapshot(top)
    subprocess.run(["chmod", "-R", "u+rwx", top], stderr=subprocess.DEVNULL)
    shutil.rmtree(top)
    err = re.sub(rb", [0-9.]+[KMGT]?i?B/s", b", SPEED", said[1])
    # GNU tar has this for writes that are done in part. The numbers depend on its buffer.
    err = re.sub(rb"Wrote only [0-9]+ of [0-9]+ bytes", b"Cannot write: " + os.strerror(27).encode(), err)
    err = re.sub(rb"tar: [0-9]+: Child", b"tar: PID: Child", err)
    return files, said[0], re.sub(rb"[0-9]+\.[0-9]+ s in the future", b"N s in the future", err), said[2]


def difference(a, b):
    la, lb = a.split(b"\n"), b.split(b"\n")
    n = next((i for i in range(min(len(la), len(lb))) if la[i] != lb[i]), min(len(la), len(lb)))
    show = lambda l: b"\n".join(l[n:n + 4])[:400]
    return f"line {n + 1} of {len(la)}/{len(lb)}\n    GNU  {show(la)!r}\n    btar {show(lb)!r}"


# With these, GNU tar takes what follows for the contents of the file.
BETTER = {n: ({"g"}, b"tar: s: invalid sparse archive member\ntar: Exiting with failure status due to previous errors\n", 2) for n in ("sparsebad", "sparsebig")}


def check(job):
    n, case = job
    got = run(btar, case, n, "btar")
    if case[1] in BETTER:
        files, err, status = BETTER[case[1]]
        return case, [] if set(got[0]) - {"."} == files and got[2:] == (err, status) else [f"  {got}"]
    if case[1] in ALONE and "-P" not in case[2]:
        # On one core, all is done in order.
        if cores:
            os.sched_setaffinity(0, {min(cores)})
        try:
            want = run(btar, case, n, "gnu")
        finally:
            if cores:
                os.sched_setaffinity(0, cores)
    else:
        want = run(gnu, case, n, "gnu")
    wrong = []
    if case[1] == "inside":
        # Here GNU tar writes to a directory after it has set its time.
        want[0]["sub"][2] = got[0]["sub"][2]
    if case[1].startswith(("jumble", "tangle")):
        # It also does so when a directory comes after files that are in it already.
        for files in want[0], got[0]:
            for v in files.values():
                if v[0][0] == "d":
                    v[2] = ""
        if sys.platform == "darwin":
            # Linux and macOS look for reasons why something can't be done in a different order.
            want = want[0], *got[1:]
    names = [k for k in sorted(set(want[0]) | set(got[0])) if want[0].get(k) != got[0].get(k)]
    for k in names[:6]:
        wrong.append(f"  {k!r}:\n    GNU  {want[0].get(k)}\n    btar {got[0].get(k)}")
    if len(names) > 6:
        wrong.append(f"  and {len(names) - 6} more files")
    wrong += [f"  {what}: {difference(a, b)}" for what, a, b in zip(("stdout", "stderr"), want[1:], got[1:]) if a != b]
    if want[3] != got[3]:
        wrong.append(f"  exit status: GNU {want[3]}, btar {got[3]}")
    return case, wrong


def main():
    os.chdir(work)
    for name, body in list(CRAFTED.items()) + list(MADE.items()) + list(ALONE.items()):
        with open(name + ".tar", "wb") as out:
            out.write(body)
    os.mkdir("w")
    os.chdir("w")
    for name in ("mixed", "many", "tags"):
        TREES[name](name)
    def tar(name, *rest):
        subprocess.run([gnu, "--sort=name", "-cf", f"../tree-{name}.tar", *rest], stderr=subprocess.DEVNULL)
    for fmt in ("v7", "ustar", "gnu", "oldgnu", "pax"):
        tar(fmt, "--format=" + fmt, "--ignore-failed-read", "mixed")
    tar("many", "many")
    tar("small", "tags", "mixed/links")
    os.chdir(work)
    for name in PACKED:
        with open(name + ".tar", "rb") as body:
            body = body.read()
        with open(name + ".gz.tar", "wb") as out:
            out.write(gzip.compress(body, 1))
        if shutil.which("zstd"):
            subprocess.run(["zstd", "-q", name + ".tar", "-o", name + ".zst.tar"], check=True)
    jobs = [(n, c) for n, c in enumerate(CASES) if only in " ".join([c[0], c[1]] + c[2])]
    failed = 0
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for case, wrong in pool.map(check, jobs):
            if wrong:
                failed += 1
                print(f"{case[0]} {case[1]}: tar " + " ".join(case[2])[:300])
                print("\n".join(wrong))
    print(f"{len(jobs) - failed} of {len(jobs)} the same")
    return failed > 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    finally:
        subprocess.run(["chmod", "-R", "u+rwx", work], stderr=subprocess.DEVNULL)
        shutil.rmtree(work)
