#!/usr/bin/env python3
"""List archives with btar and GNU tar, many of them odd or damaged, and compare what they say.

usage: read.py BTAR [GNU_TAR] [-k TEXT]"""
import concurrent.futures, os, random, re, shutil, subprocess, sys, tempfile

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


def hdr(name=b"f", mode=b"0000644\0", uid=b"0001751\0", gid=b"0001751\0", size=0, mtime=b"07000000000\0", kind=b"0", link=b"", magic=b"ustar\x0000",
        uname=b"smr", gname=b"smr", maj=b"", minr=b"", prefix=b"", tail=(), sizef=None, sum=None):
    h = bytearray(512)
    for at, field in ((0, name[:100]), (100, mode), (108, uid), (116, gid), (124, sizef if sizef is not None else b"%011o\0" % size), (136, mtime), (156, kind),
                      (157, link), (257, magic), (265, uname), (297, gname), (329, maj), (337, minr), (345, prefix)) + tuple(tail) + ((148, b" " * 8),):
        h[at:at + len(field)] = field
    total = __builtins__.sum(h)
    h[148:156] = sum if sum is not None else b"%06o\0 " % total
    return bytes(h)


def data(b):
    return b + bytes(-len(b) % 512)


def pax(records, kind=b"x", name=b"PaxHeaders/f"):
    text = b""
    for k, v in records:
        n = len(k) + len(v) + 3
        size = n + 1
        while len(str(size)) + n != size:
            size = len(str(size)) + n
        text += b"%d %s=%s\n" % (size, k, v)
    return raw(text, kind, name)


def raw(text, kind=b"x", name=b"PaxHeaders/f"):
    return hdr(name, size=len(text), kind=kind) + data(text)


END = bytes(1024)
GNU = b"ustar  \0"
F = hdr(b"f", size=3) + data(b"hi\n")
G = hdr(b"g", size=2) + data(b"g\n")
CRAFTED = {
    "empty": b"", "zeros": bytes(10240), "one": bytes(512), "short": b"x" * 100, "text": b"This is no archive.\n" * 200, "short2": F + G[:100], "short3": F[:512] + b"hi",
    "unknown": hdr(b"u", kind=b"Z", size=2) + data(b"z\n") + F + END,
    "contiguous": hdr(b"c", kind=b"7", size=2) + data(b"z\n") + F + END,
    "keyword": pax([(b"foo", b"1"), (b"path", b"longer"), (b"mtime", b"5.25"), (b"size", b"3"), (b"uid", b"77"), (b"uname", b"zed")]) + F + G + END,
    "badkeyword": pax([(b"mtime", b"abc"), (b"uid", b"-7"), (b"size", b"x"), (b"gid", b"99999999999"), (b"atime", b"1.x"), (b"size", b"99999999999999999999")]) + F + G + END,
    "global": pax([(b"uname", b"glo"), (b"comment", b"x")], b"g") + F + pax([(b"uname", b"loc")]) + G + F + pax([(b"uname", b"two"), (b"gname", b"g")], b"g") + F + END,
    "cutdata": hdr(b"f", size=100000) + b"x" * 5000, "cutdata2": F + hdr(b"g", size=700) + b"x" * 512, "cutpax": F + hdr(b"p", kind=b"x", size=1500) + b"x" * 512,
    "noend": F + G, "halfend": F + G + bytes(512), "alone": F + bytes(512) + G + END, "after": F + END + b"rubbish" * 100, "after2": F + END + G + END,
    "slash": hdr(b"dir/", size=0) + hdr(b"dir2/", kind=b"\0", magic=b"", uname=b"", gname=b"") + hdr(b"dir3", kind=b"5") + hdr(b"dir4//", kind=b"5") + END,
    "blank": hdr(b"f", mode=b"       \0", uid=b"        ", gid=b"1x34567\0") + G + END,
    "negative": hdr(b"f", mtime=b"\xff" * 11 + b"\xfe", uid=b"\x80\0\0\0\0\x30\0\0") + hdr(b"h", mtime=b"-1         \0") + G + END,
    "bigsize": hdr(b"f", sizef=b"\x80" + b"\0" * 6 + b"\x01\0\0\0\0") + G + END, "negsize": hdr(b"f", sizef=b"\xff" * 12) + G + END, "badsize": hdr(b"f", sizef=b"zzz\0") + G + END,
    "badsize2": F + hdr(b"f", sizef=b"zzz\0") + G + END, "hugesize": hdr(b"f", sizef=b"\x80" + b"\x7f" * 11) + G + END,
    "badmodes": hdr(b"f", mode=b"zz\0") + hdr(b"g", uid=b"9\0", uname=b"") + hdr(b"h", gid=b"-5\0", gname=b"") + hdr(b"i", mtime=b"8\0") + hdr(b"j", mode=b"7777777\0") + END,
    "prefix": hdr(b"n", prefix=b"pre/fix") + hdr(b"n", prefix=b"pre/fix", magic=GNU) + hdr(b"n", prefix=b"pre", magic=b"\0" * 8) + hdr(b"n", prefix=b"pre", tail=((508, b"tar\0"),)) + END,
    "device": hdr(b"c", kind=b"3", maj=b"0000005\0", minr=b"0000006\0") + hdr(b"b", kind=b"4", maj=b"0000007\0", minr=b"0000010\0") + hdr(b"p", kind=b"6")
              + hdr(b"l", kind=b"1", link=b"p", size=5) + hdr(b"s", kind=b"2", link=b"tgt") + END,
    "label": hdr(b"lab", kind=b"V", magic=GNU) + F + END, "label2": F + hdr(b"lab", kind=b"V", magic=GNU) + G + END,
    "continued": hdr(b"f", kind=b"M", size=100, magic=GNU, tail=((369, b"00000000100\0"),)) + data(b"x" * 100) + G + END,
    "names": hdr(b"") + hdr(b"n\0o") + hdr(b"a\nb") + hdr(b"x" * 100, prefix=b"y" * 155) + hdr(b"/abs") + hdr(b"../up") + hdr(b"a/../b") + hdr(b"./r") + hdr(b"a//b") + END,
    "changed": hdr(b"/abs/x") + hdr(b"d/e/f", kind=b"5") + hdr(b"d/", kind=b"5") + hdr(b"../u/v/w") + hdr(b"h", kind=b"1", link=b"/abs/x") + hdr(b"h2", kind=b"1", link=b"../u/v/w")
               + hdr(b"s", kind=b"2", link=b"/abs/x") + hdr(b"") + hdr(b"//a//b/c") + hdr(b"/", kind=b"5") + hdr(b"..", kind=b"5") + hdr(b"h", kind=b"1") + END,
    "dumpdir": hdr(b"dd/", kind=b"D", size=12, magic=GNU) + data(b"Yf\0Nx\0Dg\0\0\0\0") + G + END, "old": hdr(b"o", magic=b"\0" * 8, uname=b"", gname=b"") + END,
    "oldname": hdr(b"N", kind=b"N", size=5) + data(b"abcde") + F + END, "longname": hdr(b"././@LongLink", kind=b"L", size=200, magic=GNU) + data(b"n" * 199 + b"\0") + F + G + END,
    "longboth": hdr(b"././@LongLink", kind=b"K", size=151, magic=GNU) + data(b"k" * 150 + b"\0") + hdr(b"././@LongLink", kind=b"L", size=121, magic=GNU) + data(b"n" * 120 + b"\0") + hdr(b"s", kind=b"2", link=b"kk", magic=GNU) + END,
    "badsum": F + hdr(b"bad", sum=b"000001\0 ") + G + END, "badsum1": hdr(b"bad", size=1000, sum=b"000001\0 ") + data(b"x" * 1000) + G + END, "badsums": F + b"\1" * 2048 + G + b"\2" * 512 + F + END,
    "signed": hdr(b"caf\xc3\xa9", sum=b"%06o\0 " % (sum(hdr(b"caf\xc3\xa9", sum=b" " * 8)) - 512)) + F + END, "sumspaces": hdr(b"f", sum=b"  %05o\0" % sum(hdr(b"f", sum=b" " * 8))) + END,
    "sparse": hdr(b"s", kind=b"S", size=1024, magic=GNU, tail=((386, b"%011o\0%011o\0%011o\0%011o\0" % (512, 512, 4096, 512)), (483, b"%011o\0" % 9000))) + b"a" * 512 + b"b" * 512 + G + END,
    "sparse2": hdr(b"s", kind=b"S", size=2560, magic=GNU, tail=((386, b"".join(b"%011o\0%011o\0" % (i * 1024, 512) for i in range(4))), (482, b"\1"), (483, b"%011o\0" % 9000)))
               + data(b"%011o\0%011o\0" % (8192, 512)) + b"a" * 2560 + G + END,
    "sparsepax0": pax([(b"GNU.sparse.major", b"0"), (b"GNU.sparse.minor", b"1"), (b"GNU.sparse.name", b"real"), (b"GNU.sparse.numblocks", b"2"), (b"GNU.sparse.size", b"9000"), (b"GNU.sparse.map", b"512,512,4096,512")])
                  + hdr(b"GNUSparseFile.0/s", size=1024) + b"a" * 1024 + G + END,
    "sparsepax00": pax([(b"GNU.sparse.size", b"9000"), (b"GNU.sparse.numblocks", b"2"), (b"GNU.sparse.offset", b"512"), (b"GNU.sparse.numbytes", b"512"), (b"GNU.sparse.offset", b"4096"), (b"GNU.sparse.numbytes", b"512")])
                   + hdr(b"s", size=1024) + b"a" * 1024 + G + END,
    "sparsepax1": pax([(b"GNU.sparse.major", b"1"), (b"GNU.sparse.minor", b"0"), (b"GNU.sparse.name", b"real"), (b"GNU.sparse.realsize", b"9000")])
                  + hdr(b"GNUSparseFile.0/s", size=1536) + data(b"2\n512\n512\n4096\n512\n") + b"a" * 1024 + G + END,
    "paxlong": pax([(b"path", b"p" * 3000), (b"linkpath", b"l" * 2000)]) + hdr(b"s", kind=b"2") + END, "paxdir": pax([(b"path", b"dir/")]) + hdr(b"x", kind=b"5") + pax([(b"path", b"d2/")]) + hdr(b"x") + END,
    "twopax": pax([(b"uname", b"a")]) + pax([(b"gname", b"b")]) + F + END, "paxend": F + pax([(b"uname", b"a")]) + END, "paxcut": F + pax([(b"uname", b"a")]),
    "paxnul": pax([(b"path", b"a\0b"), (b"uname", b"")]) + F + END, "paxX": pax([(b"path", b"solaris")], b"X") + F + END,
}
for i, text in enumerate((b"x y=z\n", b"9999 a=b\n", b"6 ab\n", b"7 a=b\nz", b"5 a=\n", b"10 a=b\ncde\n", b"7 a=b\nq", b"0 a=b\n", b"7  a=b\n", b"\n", b"6 a=b\n5 b=\n", b"99999999999999999999999 a=b\n", b"5a=b\n", b"6 =b\n\n", b"")):
    CRAFTED[f"malformed{i}"] = raw(text) + F + G + END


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
for t in ("labelled", "labelpax", "twice"):
    CASES += [["-tf", t], ["-tvf", t], ["-tRf", t]]
    for a in ([], ["-v"], ["lab el"], ["-v", "lab el"], ["-v", "xx"], ["-v", "l*"], ["-v", "xx", "lab el", "yy"], ["-V", "lab el"], ["-V", "xx"], ["-V", "l*"], ["--wildcards", "l*"], ["x", "--wildcards", "l*", "-v"]):
        CASES.append(["--test-label", "-f", t] + a)
    CASES += [["-tf", t, "-V", "lab el"], ["-tvf", t, "-V", "l*"], ["-tf", t, "-V", "nope"]]
CASES += [["-tf", "missing"], ["-tf", "missing", "-C", "nodir"], ["-tf", "text", "-C", "nodir", "-V", "x"], ["-tf", "zeros", "-V", "x"], ["-tf", "empty", "-V", "x"], ["-tf", "text", "-V", "x"], ["-tf", "names", "z"], ["-tf", "."], ["-tvvf", "b1"], ["-tvf", "b1"], ["-tf", "b1"], ["-tf", "b1", "-B"], ["-tf", "-"], ["-tf", "many", "many/7"], ["-tf", "many", "many/7", "many/49/49", "many/nope"], ["-tf", "many", "-T", "names"], ["-tvf", "many", "--exclude-from=names"],
          ["--test-label", "-f", "missing"], ["--test-label", "-f", "text"], ["--test-label", "-f", "empty"], ["--test-label", "-f", "zeros"]]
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
