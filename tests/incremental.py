#!/usr/bin/env python3
"""Compare incremental archives: incremental.py BTAR [GNU] [-k TEXT] [-v]

Each scenario is a list of lines that are run in a new directory, once with btar and once with GNU
tar. A line that starts with "tar" runs the program, one with "gnu" runs GNU tar in any case, and any
other is for the shell. After each "tar", what was printed, and all archives, snapshot files and other
files that changed, have to be the same, except for the numbers that differ from one run to the next.
"new" is like "tar", but btar does better there, so nothing is compared. With -v, what GNU tar does is
shown."""
import difflib, os, re, shutil, stat, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor

args = [a for a in sys.argv[1:] if not a.startswith("-")]
only = sys.argv[sys.argv.index("-k") + 1] if "-k" in sys.argv else ""
if only:
    args.remove(only)
VERBOSE = "-v" in sys.argv
btar = os.path.abspath(args[0])
gnu = os.path.abspath(args[1] if len(args) > 1 else "/usr/bin/tar")

TREE = """mkdir -p t/d/e t/a t/empty; echo 1 > t/z; echo 2 > t/b; echo 3 > t/d/f; echo 4 > t/d/e/g; ln t/z t/hard; ln -s z t/sym; echo 5 > t/a/x"""
DEEP = """mkdir -p t/b/b/b t/b/a t/a/b/c t/a/a t/c; for d in t t/b t/b/b t/b/b/b t/b/a t/a t/a/b t/a/b/c t/a/a; do echo $d > $d/m; echo $d > $d/E; echo $d > $d/zz; done"""

SCENARIOS = {
    "plain": [TREE, "tar -cvf 0.tar -g s t", "echo new > t/n; echo 22 >> t/b; rm t/a/x; mkdir t/fresh; echo q > t/fresh/q", "tar -cvf 1.tar -g s t", "tar -cvvf 2.tar -g s t", "tar -tf 1.tar", "tar -tvf 1.tar", "tar -tvvf 1.tar", "tar -tGf 1.tar", "tar -tvGf 1.tar", "tar -tvvGf 1.tar", "tar -tvvf 1.tar -g /dev/null"],
    "deep": [DEEP, "tar -cvf 0.tar -g s t", "touch t/b/b/b/m t/a/a/E t/new", "tar -cvf 1.tar -g s t"],
    "several": [DEEP, "tar -cvf 0.tar -g s t/b t/a t/c", "touch t/b/b/b/m t/a/a/E t/new", "tar -cvf 1.tar -g s t/b t/a t/c", "tar -cvf 2.tar -g s t", "tar -cvf 3.tar -g s t/a"],
    "files": [DEEP, "tar -cvf 0.tar -g s t/m t/b t/E", "tar -cvf 1.tar -g s t/m t/b t/E", "touch t/m", "tar -cvf 2.tar -g s t/m t/b t/E", "tar -cvf 3.tar -g s2 t/m", "tar -cvf 4.tar -g s2 t/m"],
    "overlap": [DEEP, "new -cvf 0.tar -g s t t/b", "new -cvf 1.tar -g s t/b t", "new -cvf 2.tar -g s2 t/b/m t/b t/b", "new -cvf 3.tar -g s3 t t"],
    "nested": [DEEP, *(l for i, a in enumerate(("b .", "a/ ./a", "c a a/b", ". ./b/b")) for l in (f"tar -cvf ../0{i}.tar -g ../s-{i} -C t {a}", "echo x >> t/b/b/m; echo x >> t/a/b/c/m; rm -f t/b/zz", f"tar -cvf ../1{i}.tar -g ../s-{i} -C t {a}", f"mv ../?{i}.tar ../s-{i} .")), "mkdir o", "tar -xvGf 00.tar -C o", "tar -xvGf 10.tar -C o"],
    "slashes": [DEEP, "tar -cvf 0.tar -g s t/", "touch t/b/m", "tar -cvf 1.tar -g s t//", "touch t/b/m", "new -cvf 2.tar -g s ./t", "tar -cvf 3.tar -g s2 ./t/a ./t/b/", "new -cvf 4.tar -g s2 t/a t/b"],
    "dot": [DEEP, "tar -cvf ../0.tar -g ../s -C t .", "touch t/b/m", "tar -cvf ../1.tar -g ../s -C t .", "new -cvf ../2.tar -g ../s -C t a b", "tar -cvf ../3.tar -g ../s2 -C t/a . -C ../b a b", "mv ../?.tar ../s ../s2 ."],
    "absolute": [DEEP, "tar -cvf 0.tar -g s $PWD/t/a", "touch t/a/m", "tar -cvPf 1.tar -g s $PWD/t/a"],
    "rename": [DEEP, "tar -cvf 0.tar -g s t", "mv t/a t/x", "new -cvf 1.tar -g s t", "mv t/x t/b/x", "new -cvf 2.tar -g s t", "mv t/b/x/b t/y; mv t/b t/z", "new -cvf 3.tar -g s t"],
    "swap": [DEEP, "tar -cvf 0.tar -g s t", "mv t/a t/x; mv t/b t/a; mv t/x t/b", "new -cvf 1.tar -g s t", "mv t/a t/x; mv t/b t/a; mv t/c t/b; mv t/x t/c", "new -cvf 2.tar -g s t"],
    "chain": [DEEP, "tar -cvf 0.tar -g s t", "mv t/c t/d; mv t/b t/c; mv t/a t/b", "new -cvf 1.tar -g s t", "mkdir t/a; mv t/b t/a/q; mkdir t/b; mv t/a/q t/b/q", "new -cvf 2.tar -g s t"],
    "replaced": [DEEP, "tar -cvf 0.tar -g s t", "mv t/a t/old; mkdir t/a; echo 1 > t/a/m", "new -cvf 1.tar -g s t", "rm -r t/a; echo file > t/a; rm t/m; mkdir t/m", "tar -cvf 2.tar -g s t"],
    "restore": [TREE, "gnu -cf 0.tar -g s t", "echo new > t/n; echo 22 >> t/b; mv t/d t/dd; rm t/a/x; mkdir t/fresh; echo q > t/fresh/q", "gnu -cf 1.tar -g s t", "mkdir t/new; rm -r t/fresh t/hard; mv t/new t/hard; touch t/hard/w", "gnu -cf 2.tar -g s t", "mkdir o; cd o", "tar -xvGf 0.tar -C o", "touch o/t/mine o/t/a/mine; mkdir -p o/t/empty/m/n", "tar -xvGf 1.tar -C o", "tar -xvvGf 2.tar -C o"],
    "restore swap": [DEEP, "gnu -cf 0.tar -g s t", "mv t/a t/x; mv t/b t/a; mv t/x t/b", "gnu -cf 1.tar -g s t", "mv t/a t/x; mv t/b t/a; mv t/c t/b; mv t/x t/c", "gnu -cf 2.tar -g s t", "mkdir o", "tar -xvGf 0.tar -C o", "tar -xvGf 1.tar -C o", "tar -xvGf 2.tar -C o"],
    "restore chain": [DEEP, "gnu -cf 0.tar -g s t", "mv t/c t/d; mv t/b t/c; mv t/a t/b", "gnu -cf 1.tar -g s t", "mv t/b/b t/c/new; mv t/c t/b/deeper", "gnu -cf 2.tar -g s t", "mkdir o", "tar -xvGf 0.tar -C o", "tar -xvGf 1.tar -C o", "tar -xvGf 2.tar -C o"],
    "restore plainly": [TREE, "gnu -cf 0.tar -g s t", "rm t/b; mv t/d t/dd", "gnu -cf 1.tar -g s t", "mkdir o", "tar -xvf 0.tar -C o", "tar -xvf 1.tar -C o", "tar -xvf 1.tar -g /dev/null -C o"],
    "restore some": [TREE, "gnu -cf 0.tar -g s t", "rm t/b t/d/f; rm -r t/a", "gnu -cf 1.tar -g s t", "mkdir o p", "tar -xf 0.tar -C o", "tar -xvGf 1.tar -C o t/d", "tar -xGf 0.tar -C p t/d", "touch p/t/d/q p/t/q", "tar -xvGf 1.tar -C p --exclude=t/d", "tar -xvGf 1.tar -C p --strip-components=1", "tar -xOGf 1.tar", "tar -xvGf 0.tar -C p --transform=s/^t/u/"],
    "restore options": [TREE, "gnu -cf 0.tar -g s t", "rm t/b t/d/f; rm -r t/a", "gnu -cf 1.tar -g s t", *(l for o in ("-k", "--overwrite", "-U", "--recursive-unlink", "--keep-newer-files", "--skip-old-files", "--no-overwrite-dir", "--backup", "--one-top-level=q", "-p", "--delay-directory-restore") for l in (f"rm -rf o; mkdir o", "tar -xGf 0.tar -C o", ("new" if "recursive" in o else "tar") + f" -xvGf 1.tar -C o {o}"))],
    "restore not empty": [TREE, "gnu -cf 0.tar -g s t", "rm -r t/d; rm t/a/x", "gnu -cf 1.tar -g s t", "mkdir o", "tar -xGf 0.tar -C o", "mkdir o/t/a/sub; echo 1 > o/t/a/sub/file; chmod 555 o/t/a/sub o/t/d/e", "tar -xvGf 1.tar -C o", "chmod -R u+w o"],
    "compare": [TREE, "gnu -cf 0.tar -g s t", "tar -dvGf 0.tar", "echo new > t/n; echo 22 >> t/b; touch -t 197001010000.05 t/b; mv t/d t/dd; rm t/a/x; chmod 700 t/a/x* t/b", "tar -dGf 0.tar", "tar -df 0.tar", "tar -dvvGf 0.tar"],
    "pax": [TREE, "tar -cvf 0.tar -g s -H pax t", "echo new > t/n; mv t/d t/dd; rm t/a/x", "new -cvf 1.tar -g s -H pax t", "mkdir o", "tar -xvGf 0.tar -C o"],
    "pax restore": [TREE, "gnu -cf 0.tar -g s -H pax t", "echo new > t/n; mv t/d t/dd; rm t/a/x", "gnu -cf 1.tar -g s -H pax t", "mkdir o", "tar -xvGf 0.tar -C o", "tar -xvGf 1.tar -C o", "tar -dGf 1.tar"],
    "formats": [TREE, *(f"tar -cf {f}.tar -g s-{f} -H {f} t" for f in ("v7", "ustar", "oldgnu", "gnu", "posix"))],
    "listing": [DEEP, "gnu -cf 0.tar -g s t", "mv t/a t/x; mv t/b t/a; mv t/x t/b", "gnu -cf 1.tar -g s t", "gnu -cf 2.tar -g s -H pax t", *(f"tar {o} {n}.tar" for n in (0, 1, 2) for o in ("-tf", "-tGf", "-tvGf", "-tvvGf", "-tvvf"))],
    "simple": [TREE, "tar -cvGf 0.tar t", "echo new > t/n; touch t/d", "tar -cvGf 1.tar t", "tar -cvGf 2.tar t --newer-mtime=2030-01-01", "tar -cvGf 3.tar t --after-date=./t/n", "tar -cvGf 4.tar t/b t/d"],
    "levels": [TREE, "tar -cvf 0.tar -g s t", "touch t/b", "tar -cvf 1.tar -g s --level=1 t", "touch t/z", "tar -cvf 2.tar -g s --level=0 t", "touch t/d/f", "tar -cvf 3.tar -g s --level=2 t", "tar -cvf 4.tar --level=0 t", "tar -cvf 5.tar -g s2 --level=1 t", "tar -cvf 6.tar -g s --level=x t", "tar -cvf 7.tar -g s --level=-1 t"],
    "changes": [TREE, "tar -cf 0.tar -g s t", "chmod 600 t/b; touch -d 2001-01-01 t/z; ln t/d/f t/linked; touch -d 2001-01-01 t/old; chmod 700 t/empty", "tar -cvf 1.tar -g s t", "cp -p t/b t/a/copied; mv t/b t/moved; rm t/sym; ln -s q t/sym", "tar -cvf 2.tar -g s t"],
    "exclude": [DEEP, "tar -cvf 0.tar -g s --exclude=t/a --exclude=zz t", "touch t/a/m t/b/zz t/b/m", "tar -cvf 1.tar -g s --exclude=t/a --exclude=zz t", "new -cvf 2.tar -g s t", "tar -cvf 3.tar -g s --exclude=b t"],
    "caches": [DEEP, "printf 'Signature: 8a477f597d28d172789f06886806bc55' > t/a/CACHEDIR.TAG; touch t/b/TAG", "tar -cvf 0.tar -g s0 --exclude-caches --exclude-tag=TAG t", "tar -cvf 1.tar -g s1 --exclude-caches-under --exclude-tag-under=TAG t", "new -cvf 2.tar -g s2 --exclude-caches-all --exclude-tag-all=TAG t", "echo m > t/b/.gitignore; echo zz > t/.tarignore", "tar -cvf 3.tar -g s3 --exclude-vcs-ignores --exclude-ignore=.tarignore --exclude-ignore-recursive=.tarignore t"],
    "options": [TREE, "ln -s d t/link; ln -s t tt", "new -cvf 0.tar -g s0 --no-recursion t", "new -cvf 1.tar -g s1 --no-recursion t t/d t/b", "new -cvhf 2.tar -g s2 t", "tar -cvf 3.tar -g s3 tt", "tar -cvf 4.tar -g s4 tt/", "new -cvhf 5.tar -g s5 tt", "tar -cvlf 6.tar -g s6 t", "tar -cvf 7.tar -g s7 --one-file-system t", "tar -cvf 8.tar -g s8 --transform=s/t/u/ --show-transformed t", "tar -cvf 9.tar -g s9 --mode=600 --owner=0 --group=0 --mtime=@5 --sort=name t", "tar -cvf a.tar -g sa --exclude=*.tar --exclude=s? --null -T /dev/null", "tar -cvzf b.tar -g sb t", "new -cvWf c.tar -g sc t", "tar -cvRf d.tar -g sd t", "tar -cvSf e.tar -g se t", "tar -cvf f.tar -g sf --totals --checkpoint=1 t"],
    "removing": [TREE, "new -cvf 0.tar -g s --remove-files t/a t/d", "new -cvf 1.tar -g s2 --remove-files t"],
    "append": [TREE, "tar -cf 0.tar t/a", "new -rvf 0.tar -g s t/d", "new -rvGf 0.tar t/d"],
    "update": [TREE, "tar -cf 0.tar -g s t", "tar -uvf 0.tar -g s t/d", "touch -d 2040-01-01 t/d/f", "tar -uvf 0.tar -g s t/d", "tar -tvvGf 0.tar"],
    "missing": [TREE, "tar -cvf 0.tar -g s t nothere", "tar -cvf 1.tar -g s nothere", "tar -cvf 2.tar -g no/such/s t", "tar -cvf 3.tar -g t t", "tar -cvf 4.tar -g s", "chmod 0 t/d; chmod 0 t/b", "tar -cvf 5.tar -g s t", "tar -cvf 5.tar -g s2 t", "chmod 700 t/d; chmod 600 t/b", "tar -cvf 6.tar -g s t", "chmod 444 s", "tar -cvf 7.tar -g s t", "chmod 0 s", "tar -cvf 8.tar -g s t", "chmod 600 s", "tar -cvf 9.tar -g /dev/null t"],
    "kinds": [TREE, "mkfifo t/p; python3 -c 'import socket; socket.socket(socket.AF_UNIX).bind(\"t/sock\")'", "tar -cvf 0.tar -g s t", "tar -cvf 1.tar -g s t"],
    "odd names": ["mkdir -p t; cd t; mkdir 'new\nline' 'sp ace' 'quo\"te' 'back\\slash' $'b\\303\\244h' $'x\\377'; cd ..; for d in t/*; do echo 1 > \"$d/f\"; done", "tar -cvf 0.tar -g s t", "mv 't/sp ace' 't/sp\tace'; mv 't/new\nline' t/plain; touch t/*/f", "tar -cvf 1.tar -g s t", "tar -tvvGf 1.tar", "mkdir o", "tar -xvGf 0.tar -C o", "tar -xvGf 1.tar -C o"],
    "long names": ["n=$(printf 'n%.0s' $(seq 120)); mkdir -p t/$n/$n; echo 1 > t/$n/$n/$n", "tar -cvf 0.tar -g s t", "tar -tvvGf 0.tar", "tar -cvf 2.tar -g s2 -H pax t", "mv t/n* t/m", "new -cvf 1.tar -g s t"],
}
OLD = {
    "empty": b"", "zero": b"0\n", "one": b"1700000000\n", "one line": b"1700000000", "dirs": b"1700000000\n0 1 t\n5 7 t/d\n", "nfs": b"1700000000\n+0 1 t\n", "old1": b"GNU tar-1.15.90-1\n1700000000 5\n0 1700000000 5 1 2 t\n0 1700000000 5 1 3 t/d\n", "nfs1": b"GNU tar-1.15.90-1\n1700000000 5\n1 1700000000 5 1 2 t\n",
    "two": b"GNU tar-1.35-2\n1700000000\x005\x000\x001700000000\x005\x001\x002\x00t\x00Yb\x00\x00\x00", "short two": b"GNU tar-1.35-2\n1700000000\x005\x000\x001700000000\x005\x001", "no end": b"GNU tar-1.35-2\n1700000000\x005\x000\x001700000000\x005\x001\x002\x00t\x00Yb\x00", "junk": b"junk\n", "junk two": b"GNU tar-1.35-2\njunk\x00", "future": b"GNU tar-9.9-3\n1700000000\x005\x00", "version": b"GNU tar-1.35\n", "bad inode": b"GNU tar-1.35-2\n1700000000\x005\x000\x001700000000\x005\x001\x00x\x00t\x00\x00\x00",
    "bad nsec": b"GNU tar-1.35-2\n1700000000\x005000000000\x00", "negative": b"GNU tar-1.35-2\n-5\x005\x000\x00-1700000000\x005\x00-1\x00-2\x00t\x00\x00\x00", "large": b"GNU tar-1.35-2\n99999999999999999999\x005\x00", "bad nfs": b"GNU tar-1.35-2\n1700000000\x005\x002\x001700000000\x005\x001\x002\x00t\x00\x00\x00", "late": b"GNU tar-1.35-2\n4000000000\x000\x00", "bad old1": b"GNU tar-1.15.90-1\nx y\n", "bad line": b"1700000000\nx y t\n", "no name": b"1700000000\n5 7\n", "odd entries": b"GNU tar-1.35-2\n1700000000\x005\x000\x001700000000\x005\x001\x002\x00t\x00Qb\x00zz\x00\x00\x00",
}
# Of the others, btar says something else.
SAME = [n for n in OLD if n not in ("dirs", "nfs", "old1", "nfs1", "future", "version", "bad line", "no name")]
if sys.platform == "darwin":
    # GNU tar leaves a directory behind there, writes modes in another way, and takes negative devices.
    SCENARIOS["restore swap"] = [("new" + l[3:] if re.match("tar -xvGf [12]", l) else l) for l in SCENARIOS["restore swap"]]
    SCENARIOS["formats"] = [l for l in SCENARIOS["formats"] if "oldgnu" not in l]
    SAME.remove("negative")
for name, text in OLD.items():
    SCENARIOS["old " + name] = [TREE, "printf '%b' '" + "".join("\\0%03o" % c for c in text) + "' > s", ("tar" if name in SAME else "new") + " -cvf 0.tar -g s t"]


def number(b):
    if b[:1] in (b"\x80", b"\xff"):
        return int.from_bytes(b[1:], "big")
    try:
        return int(b.strip(b"\0 ") or b"0", 8)
    except ValueError:
        return -1


class Run:
    """What a program does in a scenario."""

    def __init__(self, tool, lines, top):
        self.tool, self.top, self.began, self.log = tool, top, time.time() - 5, []
        self.ids = {}
        for line in lines:
            self.log.append((line, self.step(line)))

    def when(self, t):
        return "NOW" if t >= self.began - 5 else t

    def step(self, line):
        time.sleep(0.02)
        env = {"PATH": os.environ["PATH"], "LC_ALL": "C.UTF-8", "TZ": "UTC", "HOME": "/", "PWD": self.top}
        if line.startswith(("tar ", "gnu ", "new ")):
            words = ["tar"] + line.replace("$PWD", self.top).split(" ")[1:]
            r = subprocess.run(words, executable=gnu if line[0] == "g" else self.tool, cwd=self.top, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
        else:
            r = subprocess.run(["bash", "-c", line], cwd=self.top, env=env, capture_output=True, timeout=30)
        time.sleep(0.02)
        clean = lambda b: b.replace(self.top.encode(), b"$PWD").replace(self.top[1:].encode(), b"$PWD")
        # Files go in any order, and GNU tar says some things twice or needlessly.
        said = re.sub(rb"(?m)^(.*\n)\1", rb"\1", r.stderr)
        if " -d" in line:
            said = re.sub(rb"(?m)^tar: .*: (Directory is new|File removed before we read it)\n", b"", said)
        gone = lambda m: b"".join(sorted(m[0].splitlines(True)))
        r.stdout, r.stderr = re.sub(rb"(?m)(^tar: Deleting .*\n)+", gone, r.stdout), said
        out = {"status": r.returncode, "stdout": re.sub(rb"20\d\d-\d\d-\d\d \d\d:\d\d", b"NOW", clean(r.stdout)), "stderr": re.sub(rb"\([^()]*/s\)", b"", clean(r.stderr))}
        for base, dirs, files in os.walk(self.top):
            dirs.sort()
            for name in sorted(files) + dirs:
                p = os.path.join(base, name)
                s = os.lstat(p)
                key = os.path.relpath(p, self.top)
                if name.endswith(".tar") and s.st_size and stat.S_ISREG(s.st_mode) and s.st_mode & 0o400:
                    out[key] = self.archive(open(p, "rb").read())
                elif re.fullmatch(r"s\d?|s\w|s-\w+", key) and stat.S_ISREG(s.st_mode) and s.st_mode & 0o400:
                    out[key] = self.snapshot(open(p, "rb").read())
                else:
                    body = os.readlink(p) if stat.S_ISLNK(s.st_mode) else open(p, "rb").read()[:99] if stat.S_ISREG(s.st_mode) and s.st_mode & 0o400 else ""
                    out[key] = (stat.filemode(s.st_mode), body, s.st_nlink)
        return out

    def archive(self, d):
        """Its headers, without what differs."""
        if d[:2] == b"\x1f\x8b":
            import gzip
            d = gzip.decompress(d)
        out, i = [], 0
        while i + 512 <= len(d):
            h = d[i:i + 512]
            if h == bytes(512):
                out.append(("end", len(d) if len(d) < 30000 else 0))
                break
            size, kind, name = number(h[124:136]), h[156:157].decode("latin1"), h[:100].rstrip(b"\0")
            if kind in "123456":
                size = 0
            body = d[i + 512:i + 512 + size]
            times = [self.when(number(h[136:148]))]
            if h[257:265] == b"ustar  \0":
                times += [self.when(number(h[a:a + 12])) for a in (345, 357)]
            if kind in "xg":
                name = re.sub(rb"\.\d+/", b".N/", name)
                size = 0
                records = []
                while body:
                    n = int(body[:body.index(b" ")])
                    k, _, v = body[body.index(b" ") + 1:n - 1].partition(b"=")
                    records.append((k, self.when(float(v)) if k in (b"atime", b"mtime", b"ctime") else v))
                    body = body[n:]
                body = records
            else:
                body = body.replace(self.top[1:].encode(), b"$PWD")[:2000]
            owner = re.sub(rb"\0+", b" ", h[100:124] + h[265:329])
            out.append((kind, name.replace(self.top[1:].encode(), b"$PWD"), owner, size, times, h[157:257].rstrip(b"\0"), body))
            i += 512 + (number(h[124:136]) + 511 if kind not in "123456" else 0) // 512 * 512
        return out

    def snapshot(self, d):
        """Its directories, in the order of their names."""
        head, _, rest = d.partition(b"\n")
        if not head.startswith(b"GNU tar-") or not head.endswith(b"-2"):
            return d
        f = rest.replace(self.top.encode(), b"$PWD").split(b"\0")
        try:
            out, i = [], 2
            while i < len(f) - 1:
                entries, k = [], i + 6
                while f[k] != b"":
                    # GNU tar's have those that were left out as well.
                    if f[k][:1] != b"N":
                        entries.append(f[k])
                    k += 1
                out.append((f[i + 5], f[i], self.when(int(f[i + 1])), entries, f[k:k + 2]))
                i = k + 2
            return head, self.when(int(f[0])), sorted(out)
        except (ValueError, IndexError):
            return d


def show(key, v):
    if isinstance(v, list):
        return "\n".join([f"  {key}:"] + ["     " + repr(x) for x in v])
    if isinstance(v, tuple) and len(v) == 3 and isinstance(v[2], list):
        return "\n".join([f"  {key}: {v[0]} {v[1]}"] + ["     " + repr(x) for x in v[2]])
    return f"  {key}: {v!r}" if not isinstance(v, bytes) else f"  {key}:\n     " + v.decode("utf-8", "backslashreplace").rstrip("\n").replace("\n", "\n     ") if v else ""


def brief(key, v, out):
    """As above, for reading and without what's as expected."""
    text = lambda b: b.decode("utf-8", "backslashreplace")
    dumps = lambda e: " ".join(repr(text(x))[1:-1] for x in e) or "-"
    members = {}
    for k, a in out.items():
        if k.endswith(".tar") and isinstance(a, list):
            for x in a:
                if x[0] == "D":
                    members[x[1].rstrip(b"/")] = x[6].split(b"\0")[:-2] if x[6] != b"\0" else []
    if isinstance(v, list):
        names = [text(x[1]) for x in v if len(x) > 2]
        lines, plain = [], []
        for x in v:
            if len(x) == 2 or x[0] == "0" and not x[5]:
                plain.append(text(x[1]) if len(x) > 2 else f"end@{x[1]}")
                continue
            if plain:
                lines.append(" ".join(plain))
                plain = []
            times = "" if set(x[4]) == {"NOW"} else " " + "/".join(map(str, x[4]))
            lines.append(f"{x[0]} {text(x[1])!r}{times}{' -> ' + text(x[5]) if x[5] else ''}: {dumps(x[6].split(bytes(1))[:-2]) if x[0] == 'D' else x[6] or ''}")
        return "\n     ".join([f"  {key}:"] + lines + [" ".join(plain)])
    if isinstance(v, tuple) and len(v) == 3 and isinstance(v[2], list):
        odd = [f"{text(x[0])!r} {x[1].decode()} {x[2]}: {dumps(x[3])}{'' if x[4] == [b'', b''] else x[4]}" for x in v[2] if x[1] != b"0" or x[2] != "NOW" or x[4] != [b"", b""] or x[3] != members.get(x[0])]
        return "\n     ".join([f"  {key}: {v[0].decode()} {v[1]}, {len(v[2])} directories"] + odd)
    if key == "stdout":
        for a in out.values():
            if isinstance(a, list) and [text(x[1]) for x in a if len(x) > 2] == text(v).split("\n")[:-1]:
                return "  stdout: names"
    return show(key, v)


def compare(name):
    lines = SCENARIOS[name]
    runs = []
    for tool in (gnu,) if VERBOSE and btar == gnu else (gnu, btar):
        top = tempfile.mkdtemp(prefix="btar-incremental.")
        try:
            runs.append(Run(tool, lines, top).log)
        finally:
            subprocess.run(["chmod", "-R", "u+rwx", top])
            shutil.rmtree(top)
    text, same, count = [], 0, 0
    if VERBOSE:
        text.append(f"##### {name}")
        before = {}
        for line, out in runs[0]:
            text.append(f"$ {line}")
            text += [t for t in (brief(k, v, out) for k, v in out.items() if before.get(k) != v and not (k in ("status",) and v == 0) and not (isinstance(v, tuple) and len(v) == 3 and isinstance(v[2], int) and not name.startswith("restore"))) if t]
            text += [f"  gone: {k}" for k in before if k not in out and name.startswith("restore")]
            before = {k: v for k, v in out.items() if k not in ("stdout", "stderr", "status")}
    if len(runs) == 2:
        old = {}, {}
        for (line, want), (_, got) in zip(*runs):
            # What didn't change was looked at before.
            before, old = old, (want, got)
            same_as = [k for k in want if k[:3] != "std" and k in got and k in before[0] and k in before[1] and want[k] == before[0][k] and got[k] == before[1][k]]
            want, got = ({k: v for k, v in x.items() if k not in same_as} for x in (want, got))
            if not line.startswith("tar "):
                continue
            count += 1
            if want == got:
                same += 1
                continue
            text.append(f"--- {name}: {line}")
            for k in list(want) + [k for k in got if k not in want]:
                if want.get(k) != got.get(k):
                    # Lines with a minus are GNU tar's, those with a plus are btar's.
                    a, b = (show(k, x.get(k)).split("\n") for x in (want, got))
                    text += [f"  {k}:"] + ["  " + l for l in difflib.ndiff(a, b) if l[0] in "+-"]
    return "\n".join(text), same, count


names = [n for n in SCENARIOS if re.search(only, n)]
with ThreadPoolExecutor(6) as pool:
    results = list(pool.map(compare, names))
for text, _, _ in results:
    if text:
        print(text)
same, count = sum(r[1] for r in results), sum(r[2] for r in results)
print(f"{same} of {count} the same")
sys.exit(same != count)
