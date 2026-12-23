#!/usr/bin/env python3
"""Extended attributes, access control lists and security contexts, with btar and with GNU tar.

    tests/attributes.py BTAR [GNU_TAR] [-k TEXT] [-v]

As root, it also tries what only root may set.
"""
import concurrent.futures, os, random, re, shutil, stat, struct, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from craft import END, GNU, data, hdr, pax, settled

args = sys.argv[1:]
only = ""
if "-k" in args:
    i = args.index("-k")
    only = args[i + 1]
    del args[i:i + 2]
loud = "-v" in args
if loud:
    args.remove("-v")
btar = os.path.abspath(args[0])
gnu = shutil.which(args[1] if len(args) > 1 else "tar")
work = tempfile.mkdtemp(prefix="btar-attributes.")
root = os.geteuid() == 0
os.umask(0o022)
random.seed(3)
NONE = 0xffffffff
OWNER, USER, OWNERS, GROUP, MASK, OTHER = 1, 2, 4, 8, 16, 32
FULL = ((OWNER, 6, NONE), (USER, 4, 0), (USER, 7, 54321), (OWNERS, 4, NONE), (GROUP, 5, 1), (GROUP, 1, 54321), (MASK, 7, NONE), (OTHER, 0, NONE))
LATER = ((OWNER, 7, NONE), (USER, 4, 1), (OWNERS, 5, NONE), (MASK, 5, NONE), (OTHER, 0, NONE))


def acl(entries):
    return struct.pack("<I", 2) + b"".join(struct.pack("<HHI", *e) for e in entries)


def give(path, **attributes):
    for name, value in attributes.items():
        os.setxattr(path, name.replace("__", "."), value, follow_symlinks=False)


def put(path, body=b"hello\n", **attributes):
    with open(path, "wb") as f:
        f.write(body)
    give(path, **attributes)


def tree():
    """What archives are made of."""
    os.makedirs("t/d/e")
    os.makedirs("t/later")
    put("t/plain")
    put("t/some", user__foo=b"bar", user__bin=b"a\0b=\n", user__empty=b"", user__long=b"x" * 3000)
    os.link("t/some", "t/same")
    os.symlink("some", "t/link")
    put("t/odd")
    for name in "user.a=b", "user.a%b", "user.sp ace", "user.new\nline", "user.caf\xe9", "user.a/b", "user.%3D", "user.[x]", "user.UP":
        os.setxattr("t/odd", name, b"v")
    put("t/listed", system__posix_acl_access=acl(FULL))
    give("t/d", user__dir=b"yes", system__posix_acl_default=acl(LATER))
    put("t/d/heir")
    put("t/both", b"b" * 20000, user__x=b"1", system__posix_acl_access=acl(FULL))
    give("t/later", system__posix_acl_access=acl(FULL), system__posix_acl_default=acl(FULL))
    with open("t/sparse", "wb") as f:
        f.truncate(1 << 20)
        f.seek(1 << 19)
        f.write(b"data")
    give("t/sparse", user__s=b"parse")
    os.mkfifo("t/pipe")
    put("t/" + "n" * 120, user__n=b"ame")
    put("t/masked", system__posix_acl_access=acl(((OWNER, 6, NONE), (USER, 7, 1), (OWNERS, 7, NONE), (MASK, 4, NONE), (OTHER, 4, NONE))))
    for n in range(4):
        put(f"t/much{n}", b"m" * (20000 + 100000 * n), user__much=b"x" * 3500)
    put("t/ärger", b"a" * 5000, user__x=b"y")
    if root:
        give("t/link", trusted__l=b"ink")
        give("t/pipe", trusted__p=b"ipe")
        give("t/plain", security__selinux=b"system_u:object_r:etc_t:s0\0")
        give("t/some", trusted__t=b"rust", security__capability=bytes.fromhex("0100000200200000000000000000000000000000"), security__selinux=b"user_u:object_r:home_t:s0\0")
        give("t/listed", security__selinux=b"u:o:t\0")
        os.chown("t/both", 1, 1)
    subprocess.run(["find", "t", "-exec", "touch", "-hd", "@1700000000.5", "{}", "+"], check=True)
    # Reading changes the access times now, and not again later.
    for base, dirs, files in os.walk("t"):
        for name in files + dirs:
            path = os.path.join(base, name)
            if os.path.islink(path):
                os.readlink(path)
            elif os.path.isfile(path):
                with open(path, "rb") as f:
                    f.read()


def m(name, *records, kind=b"0", body=b"hi\n", **k):
    body = body if kind == b"0" else b""
    k = {"mode": b"0000755\0" if kind == b"5" else b"0000644\0", **k}
    return (pax(records) if records else b"") + hdr(name, size=len(body), kind=kind, uname=b"", gname=b"", uid=b"%07o\0" % os.getuid(), gid=b"%07o\0" % os.getgid(), **k) + data(body)


X, A, D, C = b"SCHILY.xattr.", b"SCHILY.acl.access", b"SCHILY.acl.default", b"RHT.security.selinux"



def odd_text():
    """What an access control list might look like."""
    pick = random.choice
    out = ""
    for _ in range(random.randrange(1, 7)):
        tag = pick(["user", "group", "mask", "other", "u", "g", "m", "o", "user", "group", "us", "maskx"])
        who = pick(["", "", "0", "1", "daemon", "nobody", "54321", "-1", "-2", "+3", "0x1f", "017", "08", " 5", "5 ", "nosuch", "a b", "\\144aemon"]) if tag[0] in "ug" else pick(["", "", "", "", "1"])
        out += tag + pick(["", "", "", " "]) + ":" + who + pick([":", ":", ":", ":", " :", ": ", ""]) + pick(["r--", "rw-", "rwx", "---", "r", "x", "rx", "rr", "-r-", "", "rwxr", "R--", "7", "w-r"]) + pick(["", "", "", "", ":5", " ", "\t", " # c", "#", ":"])
        out += pick(["\n", "\n", ",", ",", "", ",\n", "\n,", "\n\n", " ", ",,"])
    return (out + pick(["", "u::rw-,g::r--,o::r--,m::rwx", "u::rw-,g::r--,o::r--"])).encode()


TEXTS = {
    **{f"odd{n}": odd_text() for n in range(400)},
    "long": b"user::rw-\nuser:daemon:r--\ngroup::r--\nmask::r--\nother::---\n", "commas": b"user::rw-,user:daemon:r--,group::r--,mask::r--,other::---",
    "short": b"u::rw,u:1:r,g::r,m::r,o::-", "numbers": b"user::rw-,user:54321:rwx,group::r--,group:12345:r-x,mask::rwx,other::r--", "star": b"user::rw-,user:daemon:r--:1,group::r--,mask::r--,other::---",
    "strange": b"user::rw-,user:nosuchuser:r--:54321,group::r--,group:nosuchgroup:r--:4444,mask::r--,other::---", "strange2": b"user::rw-,user:nosuchuser:r--,group::r--,mask::r--,other::---",
    "unmasked": b"user::rw-,user:daemon:r--,group::r--,other::---", "modes": b"user::rwx,group::r-x,other::--x", "empty": b"", "junk": b"what's this?", "partly": b"user::rw-,group::r--", "twice": b"user::rw-,user::r--,group::r--,other::---",
    "comment": b"# file: x\nuser::rw- #eff\ngroup::r--\nother::r--\n", "blanks": b" user::rw- , group::r-- , other::r-- ", "unsorted": b"other::r--,mask::rw-,group:4:r--,group:2:r--,group::r--,user:5:r--,user:3:r--,user::rw-",
    "octal": b"user::6,group::4,other::0", "order": b"user::wr-,group::r--,other::--r", "blank2": b"user::rw-,\n,group::r--,other::r--\n\n", "upper": b"USER::rw-,group::r--,other::r--",
    "default": b"default:user::rwx,default:group::r-x,default:other::r-x", "tab": b"user::rw-\tgroup::r--\tother::r--", "big": b"user::rw-,user:4294967294:r--,user:99999999999:r--,group::r--,mask::r--,other::---",
    "again": b"user::rw-,user:1:r--,user:daemon:rw-,group::r--,mask::r--,other::---", "crlf": b"user::rw-\r\ngroup::r--\r\nother::r--\r\n", "nul": b"user::rw-,group::r--,other::r--\0", "star2": b"user::rw-,user:nosuchuser:r--:x1,group::r--:7,mask::r--,other::---",
}
MADE = {
    "places": m(b"d/", (X + b"bad", b"1"), (A, b"junk"), (D, b"junk"), kind=b"5") + m(b"od\nd:\\'", (X + b"b'a\nd", b"1"), (A, b"junk"), (C, b"x")) + m(b"r", (X + b"user.a", b"1"), mode=b"0000400\0") + m(b"m", (C, b"a:b"), (X + b"user.a", b"1")) + m(b"m2", (X + b"user.a", b"1"), (C, b"a:b")) + END,
    "names": m(b"a", (X + b"user.one", b"1"), (X + b"user.two", b"2\0\n")) + m(b"b", (X + b"user.%41", b"v"), (X + b"user.%3D", b"v"), (X + b"user.%3d", b"v"), (X + b"user.%25x", b"v"), (X + b"user.%", b"v"), (X + b"user.%2", b"v"), (X + b"user.%zz", b"v"))
             + m(b"c", (X + b"user.dup", b"1"), (X + b"user.dup", b"2")) + m(b"n") + END,
    "denied": m(b"a", (X + b"trusted.t", b"1"), (X + b"user.ok", b"1"), (X + b"security.sehmac", b"zz")) + m(b"b", (X + b"nonsense.t", b"1")) + m(b"c", (X, b"1")) + m(b"d", (X + b"user.", b"1")) + m(b"e", (X + b"plain", b"1")) + m(b"f", (X + b"user." + b"n" * 300, b"1")) + m(b"g", (X + b"user.big", b"x" * 70000)) + m(b"n") + END,
    "kinds": m(b"d", (X + b"user.a", b"1"), kind=b"5") + m(b"d/s", (X + b"user.a", b"1"), kind=b"2", link=b"x") + m(b"d/z", (X + b"user.z", b"")) + m(b"p", (X + b"user.a", b"1"), kind=b"6") + m(b"f") + m(b"h", (X + b"user.a", b"1"), (A, TEXTS["long"]), kind=b"1", link=b"f")
             + m(b"dev", (X + b"user.a", b"1"), kind=b"3") + m(b"u", (X + b"user.a", b"1"), kind=b"Z") + END,
    "global": pax([(X + b"user.g", b"1"), (A, TEXTS["long"])], b"g") + m(b"a") + m(b"b", (X + b"user.l", b"2")) + m(b"d", kind=b"5") + pax([(X + b"user.g2", b"1")], b"g") + m(b"c") + END,
    "shut": m(b"e", (X + b"user.a", b"1"), (X + b"trusted.t", b"1"), kind=b"5", mode=b"0000555\0") + m(b"g", (X + b"user.a", b"1"), kind=b"5", mode=b"0000500\0") + m(b"g/f") + END,
    "acls": m(b"f", (A, TEXTS["long"])) + m(b"d", (A, TEXTS["long"]), (D, TEXTS["numbers"]), kind=b"5") + m(b"d/in") + m(b"d/in2", (A, TEXTS["modes"])) + m(b"s", (A, TEXTS["long"]), kind=b"2", link=b"f") + m(b"p", (A, TEXTS["long"]), kind=b"6") + m(b"bad", (D, TEXTS["long"]))
            + m(b"dd", (D, TEXTS["long"]), kind=b"5") + m(b"dd/x/y") + m(b"ddd", (D, b""), (A, TEXTS["long"]), kind=b"5") + m(b"w", (A, TEXTS["numbers"]), mode=b"0000400\0") + END,
    "context": m(b"a", (C, b"system_u:object_r:etc_t:s0")) + m(b"b", (C, b"x\0")) + m(b"c", (C, b"")) + m(b"d", (C, b"a:b:c"), (X + b"user.a", b"1"), (A, TEXTS["long"]), kind=b"5") + m(b"e", (X + b"security.selinux", b"u:o:t\0")) + m(b"s", (C, b"l:i:nk"), kind=b"2", link=b"a") + m(b"n") + END,
    "other": m(b"a", (b"LIBARCHIVE.xattr.user.a", b"MQ=="), (b"SCHILY.acl.ace", b"x"), (b"SCHILY.fflags", b"nodump"), (b"MSWINDOWS.rawsd", b"x"), (b"SUN.holesdata", b"0")) + END,
    **{"text-" + k: m(b"f", (A, v)) + m(b"d", (D, v), kind=b"5") + m(b"n") + END for k, v in TEXTS.items()},
}


def nothing(top):
    pass


def occupied(top):
    """Files that are there already."""
    put(top + "/a", b"old\n", user__old=b"1", user__one=b"old", system__posix_acl_access=acl(FULL))
    put(top + "/f", b"old\n", user__old=b"1", system__posix_acl_access=acl(FULL))
    os.mkdir(top + "/d")
    give(top + "/d", user__old=b"1", system__posix_acl_default=acl(FULL))
    os.makedirs(top + "/dd/x")
    give(top, system__posix_acl_default=acl(LATER))


def copied(top):
    subprocess.run([gnu, "-C", top, "-xf", work + "/tree.tar", "--xattrs", "--acls"], check=True)


def changed(top):
    copied(top)
    os.removexattr(top + "/t/some", "user.foo")
    give(top + "/t/plain", user__foo=b"x")
    give(top + "/t/both", system__posix_acl_access=acl(LATER))
    os.removexattr(top + "/t/listed", "system.posix_acl_access")
    os.chmod(top + "/t/listed", 0o670)


ALL = ["--xattrs", "--acls", "--selinux"]
CASES = [(nothing, ["-C", "..", "--sort=name", "-cf", "OUT", "t", *a]) for a in (
    [], ["--xattrs"], ["--acls"], ["--selinux"], ALL, ["--xattrs", "--acls"], ["--acls", "--numeric-owner"], ["--xattrs", "--no-xattrs"], ["--acls", "--no-acls"], ["--selinux", "--no-selinux"], ["--no-xattrs", "--xattrs"], ["--no-acls"],
    ["--xattrs-include=user.f*"], ["--xattrs-include=*"], ["--xattrs-include=foo"], ["--xattrs-include=user"], ["--xattrs-exclude=user.*"], ["--xattrs-exclude=user.f*", "--xattrs-exclude=*e*"], ["--xattrs-include=user.*", "--xattrs-exclude=user.foo"],
    ["--xattrs-include=user.f*", "--xattrs-include=user.b*"], ["--xattrs-include=user.\\[x\\]"], ["--xattrs-include=user.[[]*"], ["--xattrs-include=USER.*"], ["--xattrs-include=user.up", "--ignore-case"], ["--no-wildcards", "--xattrs-include=user.f*"], ["--xattrs-include=*b"],
    ["--anchored", "--xattrs-include=b"], ["--no-wildcards-match-slash", "--xattrs-include=user.*"], ["--xattrs-include=user.f*", "--no-xattrs"], ["--no-xattrs", "--xattrs-include=user.f*"], ["--xattrs-include="], ["--xattrs-exclude=system.*"], ["--xattrs-include=^user"], ["--xattrs-include=user.?oo"],
    [*ALL, "--format=gnu"], [*ALL, "--format=ustar"], ["--acls", "--format=v7"], ["--selinux", "--format=oldgnu"], ["--xattrs-include=x", "--format=gnu"], ["--no-xattrs", "--format=gnu"], [*ALL, "--format=pax"], [*ALL, "-S"], [*ALL, "-S", "--sparse-version=0.1"], [*ALL, "-S", "--sparse-version=0.0"],
    [*ALL, "--pax-option=delete=SCHILY.*"], [*ALL, "--pax-option=SCHILY.xattr.user.foo=zed"], [*ALL, "--pax-option=SCHILY.xattr.user.new=zed"], [*ALL, "--pax-option=SCHILY.xattr.user.new:=zed,SCHILY.acl.access:=u::rwx"], [*ALL, "--pax-option=delete=*"], [*ALL, "--owner=x:7"], [*ALL, "--mode=600"],
    [*ALL, "--owner=ü:9999999", "--group=ö"], ["--xattrs", "--no-xattrs", "--format=gnu"], ["--xattrs", "--no-xattrs", "--format=pax"], ["--no-selinux"], [*ALL, "-v"], [*ALL, "-vv"], [*ALL, "--warning=none"], [*ALL, "-W"], [*ALL, "--hard-dereference"], [*ALL, "-h"], [*ALL, "-z", "-b1"], [*ALL, "--no-recursion"], ["--xattrs", "-vv"], ["--acls", "-vv"], ["--selinux", "-vv"],
)]
CASES += [(nothing, ["-C", "..", "-rf", "OUT", "t/some", "t/listed", *a]) for a in ([], ALL)]
for name in ["tree", *MADE]:
    CASES += [(nothing, [*o, f"../{name}.tar", *a]) for o in (["-tvvf"], ["-xf"]) for a in ([], ALL)]
for name in "tree", "names", "denied", "kinds", "acls", "context", "places":
    CASES += [(nothing, [o, f"../{name}.tar", *a]) for o in ("-tvf", "-tvvf") for a in (["--xattrs"], ["--acls"], ["--selinux"], ["--xattrs-include=*"], ["--xattrs-include=user.o*"], ["--xattrs-exclude=user.o*"], ["--no-xattrs"], ["--no-acls"], ["--xattrs", "--no-xattrs"], ["--xattrs", "--acls"], ["--selinux", "--xattrs"])]
    CASES += [(before, ["-xf", f"../{name}.tar", *a]) for before in (nothing, occupied) for a in (
        [], ["--xattrs"], ["--acls"], ["--selinux"], ["--acls", "-p"], ["--acls", "--no-same-permissions"], ["--xattrs", "-p"], ["--xattrs-include=*"], ["--xattrs-include=*", "--acls"], ["--xattrs-exclude=user.o*"], ["--xattrs-include=trusted.*", "--xattrs-include=user.o*"], [*ALL, "--overwrite"], [*ALL, "-k"], [*ALL, "--unlink-first"],
        [*ALL, "--keep-newer-files"], [*ALL, "--overwrite-dir"], [*ALL, "--no-overwrite-dir"], [*ALL, "--recursive-unlink"], [*ALL, "--numeric-owner"], ["--xattrs-include=*", "--warning=no-xattr-write"], ["--xattrs-include=*", "-v"], ["--xattrs-include=*", "--warning=xattr-write"], [*ALL, "--delay-directory-restore"], [*ALL, "-O"], [*ALL, "--mode=600"], [*ALL, "-m"], ["--xattrs", "--no-xattrs"], ["--acls", "--no-acls"], ["--no-acls"], ["--no-xattrs"],
        [*ALL, "--keep-directory-symlink"], [*ALL, "--no-same-owner"], [*ALL, "--backup"], [*ALL, "--delay-directory-restore", "--overwrite"], [*ALL, "--strip-components=1"], [*ALL, "--to-command=cat"], [*ALL, "-vv"], [*ALL, "-vvv"], [*ALL, "--one-top-level=top"], [*ALL, "--format=gnu"])]
CASES += [(occupied, ["-xf", f"../text-{t}.tar", "--acls"]) for t in ("long", "junk", "unmasked", "empty", "strange", "modes")]
CASES += [(nothing, ["--delete", "-f", "OUT", "a", *a]) for a in (["--xattrs"], ["--xattrs", "--format=gnu"])]
CASES += [(before, ["-df", "../tree.tar", *a]) for before in (copied, changed) for a in ([], ["--xattrs"], ["--acls"], ["--selinux"], ALL, ["--xattrs-include=*"])]


def snapshot(top):
    out = {}
    for base, dirs, files in os.walk(top):
        for name in dirs + files + ([""] if base == top else []):
            path = os.path.join(base, name)
            try:
                s = os.lstat(path)
            except OSError as e:
                out[os.path.relpath(path, top)] = str(e.errno)
                continue
            what = os.readlink(path) if stat.S_ISLNK(s.st_mode) else ""
            if stat.S_ISREG(s.st_mode):
                if not root and not s.st_mode & 0o400:
                    what = "unreadable"
                else:
                    with open(path, "rb") as f:
                        what = f.read()[:40]
            when = "now" if s.st_mtime > 1_750_000_000 else s.st_mtime_ns
            have = {}
            for k in sorted(os.listxattr(path, follow_symlinks=False)):
                try:
                    have[k] = os.getxattr(path, k, follow_symlinks=False)[:200]
                except OSError as e:
                    have[k] = str(e)
            out[os.path.relpath(path, top)] = stat.filemode(s.st_mode), s.st_uid, s.st_size * (not stat.S_ISDIR(s.st_mode)), when, what, have
    return out


def run(tool, case, n, which):
    before, argv = case
    top = f"{work}/{n}.{which}"
    out = f"{top}.tar"
    os.mkdir(top)
    env = {"PATH": os.environ["PATH"], "LC_ALL": "C.UTF-8", "TZ": "UTC", "HOME": "/"}
    before(top)
    if "-rf" in argv or "--delete" in argv:
        shutil.copy(work + "/names.tar", out)
    r = subprocess.run(["tar", *(out if a == "OUT" else a for a in argv)], executable=tool, cwd=top, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
    made = b""
    if os.path.exists(out):
        with open(out, "rb") as f:
            made = f.read()
        if made[:2] == b"\x1f\x8b":
            made = subprocess.run(["gzip", "-dc", out], capture_output=True).stdout
        os.unlink(out)
    files = snapshot(top)
    subprocess.run(["chmod", "-R", "u+rwx", top], stderr=subprocess.DEVNULL)
    shutil.rmtree(top)
    # GNU tar is done with a directory sooner.
    said = b"".join(sorted(r.stderr.replace(out.encode(), b"OUT").splitlines(True)))
    return files, r.stdout, said, r.returncode, settled(made)


def difference(a, b):
    la, lb = a.split(b"\n"), b.split(b"\n")
    n = next((i for i in range(min(len(la), len(lb))) if la[i] != lb[i]), min(len(la), len(lb)))
    show = lambda l: b"\n".join(l[n:n + 4])[:400]
    return f"line {n + 1} of {len(la)}/{len(lb)}\n    GNU  {show(la)!r}\n    btar {show(lb)!r}"


# Here GNU tar can't set attributes for users, or reads from memory it has freed.
BETTER = {"shut": {"e": {"user.a": b"1"}, "g": {"user.a": b"1"}, "g/f": {}}, "global": {"a": {"user.g": b"1"}, "b": {"user.g": b"1", "user.l": b"2"}, "d": {"user.g": b"1"}, "c": {"user.g2": b"1"}}}


def check(job):
    n, case = job
    got = run(btar, case, n, "btar")
    name = case[1][1][3:-4]
    if name in BETTER:
        have = {k: {a: b for a, b in v[5].items() if a[:5] == "user."} for k, v in got[0].items() if k != "."}
        if "--xattrs" in case[1] and "-xf" in case[1]:
            return case, [] if have == BETTER[name] and got[1:4] == (b"", b"", 0) else [f"  {got}"]
        return case, [] if got[2:4] == (b"", 0) else [f"  {got}"]
    want = run(gnu, case, n, "gnu")
    wrong = []
    names = [k for k in sorted(set(want[0]) | set(got[0])) if want[0].get(k) != got[0].get(k)]
    for k in names[:4]:
        wrong.append(f"  {k!r}:\n    GNU  {want[0].get(k)}\n    btar {got[0].get(k)}")
    if len(names) > 4:
        wrong.append(f"  and {len(names) - 4} more files")
    wrong += [f"  {what}: {difference(a, b)}" for what, a, b in (("stdout", want[1], got[1]), ("stderr", want[2], got[2]), ("archive", want[4], got[4])) if a != b]
    if want[3] != got[3]:
        wrong.append(f"  exit status: GNU {want[3]}, btar {got[3]}")
    if loud:
        wrong.append(f"  {want[3]} {want[1].decode('utf-8', 'replace')}{want[2].decode('utf-8', 'replace')}" + "".join(f"\n    {k}: {v}" for k, v in want[0].items()))
    return case, wrong


def main():
    os.chdir(work)
    tree()
    subprocess.run([gnu, "--sort=name", "-cf", "tree.tar", *ALL, "t"], check=True)
    for name, body in MADE.items():
        with open(name + ".tar", "wb") as f:
            f.write(body)
    jobs = [(n, c) for n, c in enumerate(CASES) if only in c[0].__name__ + " " + " ".join(c[1])]
    failed = 0
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for case, wrong in pool.map(check, jobs):
            if wrong:
                failed += 1
                print(f"{case[0].__name__}: tar " + " ".join(case[1])[:300])
                print("\n".join(wrong))
    print(f"{len(jobs) - failed} of {len(jobs)} the same")
    return failed > 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    finally:
        subprocess.run(["chmod", "-R", "u+rwx", work], stderr=subprocess.DEVNULL)
        shutil.rmtree(work)
