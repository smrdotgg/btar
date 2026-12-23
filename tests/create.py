#!/usr/bin/env python3
"""Make the same archives with btar and GNU tar, and compare them byte for byte.

usage: create.py BTAR [GNU_TAR] [-k TEXT]

What both say and how they exit is compared too."""
import concurrent.futures, os, random, shutil, socket, subprocess, sys, tempfile

args = sys.argv[1:]
only = ""
if "-k" in args:
    i = args.index("-k")
    only = args[i + 1]
    del args[i:i + 2]
btar = os.path.abspath(args[0])
gnu = shutil.which(args[1] if len(args) > 1 else "tar")
work = tempfile.mkdtemp(prefix="btar-create.")
random.seed(5)


def write(path, data=b"", mtime=None):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def settle(top):
    """Give everything a time that reading it won't change."""
    import time
    now = time.time_ns()
    n = 0
    for base, dirs, files in os.walk(top, topdown=False):
        for name in files + dirs:
            n += 1
            mtime = 1_600_000_000_000_000_000 + n * 3_333_333_333_337
            if n % 5 == 0:
                mtime -= mtime % 1_000_000_000
            os.utime(os.path.join(base, name), ns=(now, mtime), follow_symlinks=False)
    os.utime(top, ns=(now, 1_600_000_000_000_000_000))


def make_mixed(t):
    os.mkdir(t)
    for size in (0, 1, 511, 512, 513, 10240, 262143, 262144, 262145, 300000, 700000):
        write(f"{t}/size/{size}", random.randbytes(size))
    for n in (98, 99, 100, 101, 102, 154, 155, 156, 157, 200, 254, 255):
        write(f"{t}/names/{'n' * n}", b"x")
        os.symlink("t" * n, f"{t}/names/link{n}")
        if n < 200:
            os.makedirs(f"{t}/names/{'d' * n}/{'e' * (n - 40)}")
            write(f"{t}/names/{'d' * n}/{'e' * (n - 40)}/f", b"deep")
    for name in ("tab\there", "new\nline", "quo'te", 'dou"ble', "back\\slash", "sp ace", "caf\u00e9", "\u65e5\u672c", "col:on", "*", "?", "[a]", "-dash", "~", "#", "$HOME"):
        write(f"{t}/odd/{name}", name.encode())
    write(f"{t}/odd/" + os.fsdecode(b"bad\xff\xfe"), b"not text")
    write(f"{t}/links/a", b"first")
    for name in ("b", "c", "sub/d"):
        os.makedirs(os.path.dirname(f"{t}/links/{name}"), exist_ok=True)
        os.link(f"{t}/links/a", f"{t}/links/{name}")
    write(f"{t}/links/big1", random.randbytes(900_000))
    os.link(f"{t}/links/big1", f"{t}/links/big2")
    os.symlink("a", f"{t}/links/soft")
    os.link(f"{t}/links/soft", f"{t}/links/soft2", follow_symlinks=False)
    os.symlink("nowhere", f"{t}/links/dangling")
    os.symlink("sub", f"{t}/links/todir")
    os.makedirs(f"{t}/special")
    os.mkfifo(f"{t}/special/fifo")
    s = socket.socket(socket.AF_UNIX)
    here = os.getcwd()
    os.chdir(f"{t}/special")
    s.bind("sock")
    os.chdir(here)
    for mode in (0o000, 0o400, 0o644, 0o755, 0o4755, 0o2755, 0o1777, 0o7777, 0o111):
        write(f"{t}/modes/{mode:o}", b"m")
        os.chmod(f"{t}/modes/{mode:o}", mode)
        os.makedirs(f"{t}/modes/d{mode | 0o500:o}", exist_ok=True)
        os.chmod(f"{t}/modes/d{mode | 0o500:o}", mode | 0o500)
    settle(t)


def make_many(t):
    os.mkdir(t)
    for i in range(60):
        d = t + "".join(f"/{random.randrange(4)}" for _ in range(random.randrange(5)))
        for j in range(random.randrange(40)):
            write(f"{d}/f{i}-{j}", random.randbytes(random.choice((0, 10, 1000, 5000, 20000))))
    for i in range(3000):
        write(f"{t}/flat/{i:x}", b"%d" % i)
    settle(t)


def make_tags(t):
    os.mkdir(t)
    for name in ("cache/x", "cache/sub/y", "tagged/x", "tagged/sub/y", "plain/x", "plain/TAG/z"):
        write(f"{t}/{name}", b"1")
    write(f"{t}/cache/CACHEDIR.TAG", b"Signature: 8a477f597d28d172789f06886806bc55\n# comment\n")
    write(f"{t}/plain/CACHEDIR.TAG", b"Signature: nope")
    write(f"{t}/tagged/TAG")
    settle(t)


def make_times(t):
    os.mkdir(t)
    for i, ns in enumerate((0, 1, -1, -1_000_000_000, -1_500_000_000, 1_500_000_000, 10, 100_000_000, 8_589_934_591_000_000_000, 8_589_934_592_000_000_000, 9_000_000_000_123_000_000, 1_234_567_890_120_000_000)):
        write(f"{t}/{i}", b"t")
        import time
        os.utime(f"{t}/{i}", ns=(time.time_ns(), ns))


TREES = {"mixed": make_mixed, "many": make_many, "tags": make_tags, "times": make_times}
FORMATS = ["--format=gnu", "--format=oldgnu", "--format=ustar", "--format=v7", "--format=pax"]

# Each case is a list of arguments. `A` stands for the archive.
CASES = []
LISTS = []
for f in FORMATS:
    CASES += [
        ["-cf", "A", f, "mixed"], ["-cvf", "A", f, "mixed"], ["-cvvf", "A", f, "mixed"], ["-cf", "A", f, "times"] + ["--pax-option=delete=atime"] * (f == "--format=pax"), ["-cf", "A", f, "many"],
        ["-cf", "A", f, "--sort=name", "many", "mixed"], ["-chf", "A", f, "mixed"], ["-cvRf", "A", f, "mixed"],
        ["-cf", "A", f, "--owner=somebody:3000000", "--group=:77", "mixed/size"],
        ["-cf", "A", f, "--owner=" + "o" * 40 + ":5", "--group=" + "g" * 32 + ":6", "tags"],
        ["-cf", "A", f, "--numeric-owner", "tags"], ["-cf", "A", f, "--mode=u=rwX,go-w", "mixed/modes"],
        ["-cf", "A", f, "--mtime=@1234567890.5", "tags"], ["-cf", "A", f, "--mtime=@1600500000", "--clamp-mtime", "tags"],
        ["-cf", "A", f, "--hard-dereference", "mixed/links"], ["-cvf", "A", f, "--transform=s,mixed,changed/very" + "/long" * 30 + ",", "mixed/links"],
        ["-cvvf", "A", f, "../w/mixed/links", "/etc/hostname"], ["-cf", "A", f, "-b1", "tags"], ["-cf", "A", f, "-b33", "tags"],
    ]
CASES += [
    ["-cf", "A", "--sort=inode", "many"], ["-cf", "A", "--no-recursion", "mixed", "many"], ["-cvf", "A", "mixed/links", "mixed/links/a", "mixed"],
    ["-cvf", "A", "mixed/links/a", "mixed/links/a"], ["-cvf", "A", "-C", "mixed", "links", "-C", "links", "a", "-C", "../../many", "0"],
    ["-cf", "A", "-C", "missing", "x"], ["-cf", "A", "mixed/size/1", "-C", "missing", "x"], ["-cvf", "A", "missing", "tags"],
    ["-cvf", "A", "--ignore-failed-read", "missing", "tags"], ["-cf", "A", "--exclude=*.x", "--exclude=f1*", "many"],
    ["-cvf", "A", "--exclude=sub", "mixed", "tags"], ["-cvf", "A", "--exclude=mixed/links/sub", "mixed/links"], ["-cvf", "A", "--anchored", "--exclude=links", "mixed/links"],
    ["-cvf", "A", "--exclude=links/a", "mixed/links"], ["-cvf", "A", "--no-wildcards", "--exclude=*", "mixed/odd"], ["-cvf", "A", "--exclude=*", "mixed"],
    ["-cvf", "A", "--no-wildcards-match-slash", "--exclude=mixed/*", "mixed/links", "mixed"], ["-cvf", "A", "--ignore-case", "--exclude=TAGS/CACHE", "tags"],
    ["-cvf", "A", "--newer=@1600005000", "mixed"], ["-cvf", "A", "--newer-mtime=@1600005000", "mixed", "tags"],
    ["-clf", "A", "mixed/links/a", "mixed/links/b", "mixed/links/big1"], ["-cf", "A", "--quoting-style=c", "-v", "mixed/odd"],
    ["-cf", "A", "--quoting-style=shell", "-v", "mixed/odd"], ["-cf", "A", "--quoting-style=literal", "-v", "mixed/odd"],
    ["-cf", "A", "--quoting-style=locale", "-vv", "mixed/odd"], ["-cPvf", "A", "../w/mixed/links", "/etc/hostname"],
    ["-cvf", "A", "--transform=s/links/L/", "--show-transformed-names", "mixed/links"], ["-cvvf", "A", "--transform=s/a/A/g", "mixed/links"],
    ["-cvvf", "A", "--transform=s/a/A/gR", "mixed/links"], ["-cvvf", "A", "--transform=s/a/A/gH", "mixed/links"], ["-cvvf", "A", "--transform=s/a/A/gS", "mixed/links"],
    ["-cf", "A", "--transform=s,/$,X,", "tags"], ["-cf", "A", "--transform=s,$,X,", "tags"], ["-cf", "A", "--transform=s,^,/top/,", "tags", "mixed/links"],
    ["-cvvf", "A", "--full-time", "--utc", "tags"], ["-cvvf", "A", "--owner=" + "x" * 30, "tags"], ["-cvvf", "A", "--numeric-owner", "tags"],
    ["-cvf", "A", "./tags/", ".//tags//", "./"[:2] + "tags/../tags"], ["-cf", "A", "."], ["-cvf", "A", "tags//cache"], ["-cvf", "A", "mixed/links/todir", "mixed/links/todir/"],
    ["-cvf", "A", "-T", "../list"], ["-cvf", "A", "--null", "-T", "../list0"], ["-cvf", "A", "--no-unquote", "-T", "../list"], ["-cvf", "A", "-T", "../listc"],
    ["-cvf", "A", "--index-file=../INDEX", "tags"], ["-cf", "A", "--warning=no-file-ignored", "mixed/special"], ["-cvf", "missing/A", "tags"], ["-cf", "/dev/full", "tags"],
    ["-cf", "/dev/null", "-v", "mixed"], ["-cf", "-", "tags"], ["-cvf", "-", "tags"], ["-cf", "A", "--group-map=../gmap", "--owner-map=../umap", "tags"],
    ["-cf", "A", "--atime-preserve", "tags"], ["-cf", "A", "--atime-preserve=system", "tags"], ["-cvf", "A", "--one-file-system", "mixed"],
    ["-cf", "A", "", "tags"], ["-cvf", "A", "--no-null", "mixed/size", "--exclude=1*"], ["-cvf", "A", "-X", "../excludes", "mixed"],
]


OPTIONS = [
    "foo:=bar,comment:=hi,delete=atime", "foo=bar,comment=hi,globexthdr.mtime=5,globexthdr.name=%d/%f.%n.%%q", "mtime:=77,path:=zz,size:=9,delete=?time",
    "exthdr.name=%d/X%n/%f.%%,exthdr.mtime=99", "a:=b, c:=d,e=f , g = h,i := j,globexthdr.mtime=7", "a:={@5},b:={d/a},mtime:={@5}", "a:=b,delete=*", "x:", "=",
    ":=", "delete", "exthdr.mtime=x", "a=b,,c=d,globexthdr.mtime=1", "delete:=x", "GNU.dumpdir:=x", "delete=S*", "atime:=5,atime:=6",
]
CASES += [["-cf", "A", "--format=pax", "--pax-option=" + o, "tags", "mixed/links"] for o in OPTIONS]
CASES += [
    ["-cf", "A", "-V", "label", "--format=v7", "tags"], ["-cf", "A", "-V", "label", "--format=pax", "--pax-option=globexthdr.mtime=5", "tags"],
    ["-cf", "A", "--pax-option=a:=b", "tags"], ["-cf", "A", "--format=gnu", "--pax-option=a:=b", "tags"],
    ["-cvf", "A", "--exclude=sub", "tags", "--exclude=x", "mixed/links"], ["-cvf", "A", "tags", "-X", "../excludes"],
]
for i, text in enumerate((
    "-C mixed\nlinks\n", "-C\nmixed\nlinks\n", "-Cmixed\nlinks\n", "--directory=mixed\nlinks\n", "--directory mixed\nlinks\n", "--exclude=sub\ntags\n",
    "tags\n--exclude=sub\n", "--exclude='sub'\n-C 'mixed'\nlinks\n", "-C mixed extra\nlinks\n", "-v\ntags\n", "--bogus\n-Q\ntags\n", "-T ../list\ntags\n",
    "--verbatim-files-from\n-C mixed\n", "--no-recursion\ntags\n", "--add-file=-C\n--add-file -v\n", "--null\ntags/plain\0tags/tagged\0", "-f y\ntags\n",
    "--owner=zz\ntags\n-C nope\ntags\n", " -C mixed\nlinks\n", "  tags\n", "",
)):
    LISTS.append(text)
    CASES.append(["-cvf", "A", "-T", f"../lines{i}"])


def run(tool, case, n, which):
    """Run one of them in the directory with the trees."""
    archive = f"{work}/{n}.{which}"
    argv = [archive if a == "A" else a.replace("missing/A", "missing/a").replace("INDEX", f"{n}.{which}.index") for a in case]
    env = {"PATH": os.environ["PATH"], "LC_ALL": "C.UTF-8", "TZ": "Europe/Berlin", "HOME": "/"}
    r = subprocess.run(["tar"] + argv, executable=tool, cwd=f"{work}/w", env=env, capture_output=True, timeout=60, stdin=subprocess.DEVNULL)
    data = open(archive, "rb").read() if os.path.exists(archive) else b""
    for extra in (archive, archive + ".index"):
        if os.path.exists(extra):
            if extra != archive:
                data += open(extra, "rb").read()
            os.unlink(extra)
    if "-clf" in case:
        # GNU tar names these in no particular order.
        r.stderr = b"\n".join(sorted(r.stderr.split(b"\n")))
    if b"not recoverable" in r.stderr:
        # What became of the archive doesn't matter then.
        data = b""
    return data, r.stdout, r.stderr.replace(archive.encode(), b"ARCHIVE"), r.returncode


def difference(a, b):
    n = next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), min(len(a), len(b)))
    block = n // 512 * 512
    return f"byte {n} of {len(a)}/{len(b)} (block {n // 512}, offset {n % 512})\n    GNU  {a[max(block, n - 40):n + 60]!r}\n    btar {b[max(block, n - 40):n + 60]!r}"


def check(job):
    n, case = job
    want = run(gnu, case, n, "gnu")
    if want[3] < 0:
        return case, []  # GNU tar crashed.
    got = run(btar, case, n, "btar")
    wrong = []
    for what, a, b in zip(("archive", "stdout", "stderr"), want, got):
        if a != b:
            wrong.append(f"  {what}: {difference(a, b)}")
    if want[3] != got[3]:
        wrong.append(f"  exit status: GNU {want[3]}, btar {got[3]}")
    return case, wrong


try:
    os.mkdir(f"{work}/w")
    os.chdir(f"{work}/w")
    for name, make in TREES.items():
        make(name)
    os.utime(".", ns=(1_700_000_000_000_000_000,) * 2)
    write(f"{work}/list", b"tags/plain\nmixed/odd/tab\\there\n./mixed/links/a\n\nmixed/modes\n")
    write(f"{work}/list0", b"tags/plain\0mixed/odd/new\nline\0-C\0mixed\0")
    write(f"{work}/listc", b"-C mixed\nlinks\n-C\nlinks\na\n--exclude=sub\n")
    write(f"{work}/excludes", b"n*\nlinks/sub\n\n")
    write(f"{work}/umap", f"+{os.getuid()} mapped:4000000\n".encode())
    write(f"{work}/gmap", f"+{os.getgid()} :9\n".encode())
    for i, text in enumerate(LISTS):
        write(f"{work}/lines{i}", text.encode())
    jobs = [(n, c) for n, c in enumerate(CASES) if only in " ".join(c)]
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
    subprocess.run(["chmod", "-R", "u+rwx", work], stderr=subprocess.DEVNULL)
    shutil.rmtree(work)
