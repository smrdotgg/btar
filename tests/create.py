#!/usr/bin/env python3
"""Make the same archives with btar and GNU tar, and compare them byte for byte.

usage: create.py BTAR [GNU_TAR] [-k TEXT]

What both say and how they exit is compared too."""
import concurrent.futures, os, re, shutil, subprocess, sys, tempfile

from craft import settled
from trees import TREES, make_sparse, write

args = sys.argv[1:]
only = ""
if "-k" in args:
    i = args.index("-k")
    only = args[i + 1]
    del args[i:i + 2]
btar = os.path.abspath(args[0])
gnu = shutil.which(args[1] if len(args) > 1 else "tar")
work = tempfile.mkdtemp(prefix="btar-create.")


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
        ["-cvvf", "A", f, "../w/mixed/links", "/etc/hosts"], ["-cf", "A", f, "-b1", "tags"], ["-cf", "A", f, "-b33", "tags"],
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
    ["-cf", "A", "--quoting-style=locale", "-vv", "mixed/odd"], ["-cPvf", "A", "../w/mixed/links", "/etc/hosts"],
    ["-cvf", "A", "--transform=s/links/L/", "--show-transformed-names", "mixed/links"], ["-cvvf", "A", "--transform=s/a/A/g", "mixed/links"],
    ["-cvvf", "A", "--transform=s/a/A/gR", "mixed/links"], ["-cvvf", "A", "--transform=s/a/A/gH", "mixed/links"], ["-cvvf", "A", "--transform=s/a/A/gS", "mixed/links"],
    ["-cf", "A", "--transform=s,/$,X,", "tags"], ["-cf", "A", "--transform=s,$,X,", "tags"], ["-cf", "A", "--transform=s,^,/top/,", "tags", "mixed/links"],
    ["-cvvf", "A", "--full-time", "--utc", "tags"], ["-cvvf", "A", "--owner=" + "x" * 30, "tags"], ["-cvvf", "A", "--numeric-owner", "tags"],
    ["-cvf", "A", "./tags/", ".//tags//", "./"[:2] + "tags/../tags"], ["-cf", "A", "."], ["-cvf", "A", "tags//cache"], ["-cvf", "A", "mixed/links/todir", "mixed/links/todir/"],
    ["-cvf", "A", "-T", "../list"], ["-cvf", "A", "--null", "-T", "../list0"], ["-cvf", "A", "--no-unquote", "-T", "../list"], ["-cvf", "A", "-T", "../listc"],
    ["-cvf", "A", "--index-file=../INDEX", "tags"], ["-cf", "A", "--warning=no-file-ignored", "mixed/special"], ["-cf", "A", "--format=v7", "--warning=no-file-ignored", "mixed/special"], ["-cf", "A", "--format=v7", "--warning=no-all", "mixed/special"], ["-cvf", "missing/A", "tags"], ["-cf", "/dev/full", "tags"],
    ["-cf", "/dev/null", "-v", "mixed"], ["-cf", "-", "tags"], ["-cvf", "-", "tags"], ["-cf", "A", "--group-map=../gmap", "--owner-map=../umap", "tags"],
    ["-cf", "A", "--atime-preserve", "tags"], ["-cf", "A", "--atime-preserve=system", "tags"], ["-cvf", "A", "--one-file-system", "mixed"],
    ["-cf", "A", "", "tags"], ["-cvf", "A", "--no-null", "mixed/size", "--exclude=1*"], ["-cvf", "A", "-X", "../excludes", "mixed"],
]


TAGS = (["--exclude-caches"], ["--exclude-caches-under"], ["--exclude-caches-all"], ["--exclude-tag=TAG"], ["--exclude-tag-under=TAG"], ["--exclude-tag-all=TAG"],
        ["--exclude-tag=x", "--exclude-tag-under=TAG"], ["--exclude-tag-all=TAG", "--exclude-tag=x"], ["--exclude-tag=TAG", "--exclude-tag=nope", "--exclude=TAG"], ["--exclude-tag=sub/y"],
        ["--exclude-tag=TAG", "-h"], ["--exclude-caches", "-h"], ["--exclude-tag=TAG", "--no-recursion"], ["--exclude-tag=TAG", "--warning=no-cachedir"], ["--exclude-tag=TAG", "--transform=s/TAG/tag/"], ["--exclude-caches", "--exclude-tag=x", "-C", "tags", "cache/"])
CASES += [["-cvf", "A"] + t + ["tags"] for t in TAGS] + [["-cf", "A", "--exclude-tag=0", "many", "tags/plain"], ["-cvf", "A", "--exclude-caches-all", "tags/cache", "tags/plain"]]


CASES += [["-cvf", "A", "--sort=name", *o, *a] for o in (["--exclude-ignore=I"], ["--exclude-ignore-recursive=I"], ["--exclude-vcs-ignores"], ["--exclude-vcs-ignores", "--exclude-ignore=I", "--exclude=lib2"])
          for a in (["ignored"], ["./ignored"], ["-C", "ignored", "."], ["-C", "ignored", "a", "d1", "lib2", "sub.3"], [".//ignored/."])
          # The GNU tar of Homebrew sees something else in such names.
          if sys.platform != "darwin" or a != [".//ignored/."]]
CASES += [["-cf", "A", "--exclude-ignore=I", "ignored"], ["-chvf", "A", "--exclude-ignore=I", "unignored/link"], ["-cf", "A", "tags", "--exclude-ignore=I"], ["-cf", "A", "tags", "--exclude-ignore-recursive=I"], ["-cf", "A", "tags", "--exclude-vcs-ignores"], ["-cPf", "A", "--exclude-vcs-ignores", "../w/ignored"]]
CASES += [["-cvf", "A", "--sort=name", "--exclude-ignore=I", *("unignored/" + n for n in ns)] for ns in (["dangling", "loop", "link", "nul", "plain"], ["locked", "plain"])]
CASES += [["-cvf", "A", "--exclude-ignore=I", "--no-recursion", "unignored/locked"], ["-cvf", "A", "--exclude-ignore=I", "tags", "unignored/directory"], ["-cvf", "A", "--exclude-ignore=I", "--exclude-tag-all=x", "unignored/directory/I"]]
# What to leave out counts for the names that follow, but for all of them if there are lists of them.
CASES += [["-cvf", "A", "--sort=name", o, *(f"tags/kept/{n}" for n in a)] for o in ("--exclude-backups", "--exclude-vcs", "--exclude=#*#", "--exclude=*~") for a in (["#a#/d", "#a#/#b#", ".#c/f", ".#c", "d~/f", ".git/w"], ["#a#"], [""])]
CASES += [[*o, "--sort=name", *a] for o in (["-cvf", "A"], ["-cvGf", "A"]) for t in (["--exclude=x"], ["-X", "../excludes"], ["--exclude-tag=y"], ["--exclude-tag-under=TAG"], ["--exclude-caches"], ["--exclude-ignore=I"], ["--exclude-ignore-recursive=I"], ["--exclude-backups"], ["--no-recursion"])
          for a in (["tags", *t, "ignored"], ["ignored", *t, "tags"], ["ignored", "tags", *t], [*t, "tags", "--exclude-tag=x", "ignored"])
          # GNU tar also names the directories that are left out then.
          if t != ["--no-recursion"] or o == ["-cvf", "A"]] + [["-cGf", "A", "tags", "--no-recursion", "ignored", "--warning=no-new-dir"]]
CASES += [["-cvf", "A", "--sort=name", "tags", *t, "tags/tagged", "tags/cache"] for t in TAGS if "-C" not in t]


HOLES = ["-C", "../holes", "sparse"]
for f in ("--format=gnu", "--format=oldgnu", "--format=pax", "--sparse-version=0.1", "--sparse-version=0.0", "--sparse-version=3.7"):
    f = [f] if "format" in f else [f, "--format=pax"]
    CASES += [["-cSf", "A", *f, *HOLES], ["-cSvvRf", "A", *f, *HOLES], ["-cf", "A", "--hole-detection=raw", "--exclude=vast", *f, *HOLES], ["-cSf", "A", *f, "--transform=s,s,S/,g", *HOLES]]
CASES += [["-cWf", "A", "mixed/links"], ["-cvWf", "A", "--sort=name", "mixed"], ["-cvvWf", "A", "--sort=name", "tags"], ["-cvWf", "A", "--format=pax", "--sort=name", "mixed"], ["-cWf", "-", "tags"], ["-cWf", "/dev/null", "tags"], ["-czWf", "A", "tags"],
          ["-cvWf", "A", "-C", "tags", "plain", "-C", "..", "tags/plain"], ["-cvWf", "A", "--sort=name", "--transform=s,^t,zz,", "tags"], ["-cvWf", "A", "--transform=s,^t,zz,", "--show-transformed", "tags/plain"], ["-cWf", "A", "--transform=s,qq,zz,", "tags"],
          ["-cvWf", "A", "../w/tags/plain"], ["-cvWPf", "A", "../w/tags/plain"], ["-cWf", "A", "--mtime=2020-01-01", "tags/plain"], ["-cvWf", "A", "--mode=0", "--owner=x:5", "--group=y:6", "tags/plain"], ["-cvWf", "A", "-V", "label", "tags/plain"],
          ["-cvf", "A", "-V", "label", "tags/plain"], ["-cvvf", "A", "-V", "label", "--format=pax", "tags/plain"], ["-cWf", "A", "missing/x", "tags"], ["-cvWf", "A", "--index-file=INDEX", "tags/plain"], ["-cWf", "A", "--totals=USR1", "-T", "/dev/null"]]
CASES += [["-cSf", "A", "--format=" + f, "tags"] for f in ("ustar", "v7")] + [
    ["-cSf", "A", "--atime-preserve", "-C", "../holes", "again"], ["-cf", "A", "--atime-preserve", "-C", "../holes", "again2/large", "again2/start"],
    ["-cSf", "A", "--hard-dereference", *HOLES], ["-cSf", "A", "--format=pax", "--pax-option=delete=GNU.sparse.*", *HOLES],
    ["-cSf", "A", "mixed"], ["-cSf", "-", "--sort=name", *HOLES], ["-cSvf", "/dev/null", *HOLES], ["-cSb1f", "A", "--format=pax", *HOLES],
]


OPTIONS = [
    "foo:=bar,comment:=hi,delete=atime", "foo=bar,comment=hi,globexthdr.mtime=5,globexthdr.name=%d/%f.%n.%%q", "mtime:=77,path:=zz,size:=9,delete=?time",
    "exthdr.name=%d/X%n/%f.%%,exthdr.mtime=99", "a:=b, c:=d,e=f , g = h,i := j,globexthdr.mtime=7", "a:={@5},b:={d/a},mtime:={@5}", "a:=b,delete=*", "x:", "=",
    ":=", "delete", "exthdr.mtime=x", "a=b,,c=d,globexthdr.mtime=1", "delete:=x", "GNU.dumpdir:=x", "delete=S*", "atime:=5,atime:=6",
]
CASES += [["-cf", "A", "--format=pax", "--pax-option=" + o, "tags", "mixed/links"] for o in OPTIONS]
if sys.platform == "darwin":
    # There, GNU tar has the kind of file in the mode of this format, and the system has no O_NOATIME.
    CASES = [c for c in CASES if "--format=oldgnu" not in c and "--atime-preserve=system" not in c]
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
    if "--atime-preserve" in case and "../holes" in case:
        top = f"{work}/holes/{case[-1].split('/')[0]}"
        data += b"".join(b"%d\n" % os.stat(f"{top}/{name}").st_atime_ns for name in sorted(os.listdir(top)) if os.path.isfile(f"{top}/{name}"))
    if "-clf" in case:
        # GNU tar names these in no particular order.
        r.stderr = b"\n".join(sorted(r.stderr.split(b"\n")))
    if b"not recoverable" in r.stderr:
        # What became of the archive doesn't matter then.
        data = b""
    return settled(data), settled(r.stdout), r.stderr.replace(archive.encode(), b"ARCHIVE"), r.returncode


def difference(a, b):
    n = next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), min(len(a), len(b)))
    block = n // 512 * 512
    return f"byte {n} of {len(a)}/{len(b)} (block {n // 512}, offset {n % 512})\n    GNU  {a[max(block, n - 40):n + 60]!r}\n    btar {b[max(block, n - 40):n + 60]!r}"


def compare(n, case):
    want = run(gnu, case, n, "gnu")
    if want[3] < 0:
        return []  # GNU tar crashed.
    got = run(btar, case, n, "btar")
    wrong = [f"  {what}: {difference(a, b)}" for what, a, b in zip(("archive", "stdout", "stderr"), want, got) if a != b]
    if want[3] != got[3]:
        wrong.append(f"  exit status: GNU {want[3]}, btar {got[3]}")
    return wrong


def check(job):
    n, case = job
    # Another case may have changed the times of the files in between.
    return case, compare(n, case) and compare(n, case) and compare(n, case)


try:
    os.mkdir(f"{work}/w")
    os.chdir(f"{work}/w")
    for name, make in TREES.items():
        make(name)
    os.mkdir(f"{work}/holes")
    for name in ("sparse", "again", "again2"):
        make_sparse(f"{work}/holes/{name}")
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
