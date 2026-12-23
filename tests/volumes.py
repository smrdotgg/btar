#!/usr/bin/env python3
"""Compare archives of several volumes: volumes.py BTAR [GNU] [-k TEXT] [-v]

Each scenario is a list of lines that are run in a new directory, once with btar and once with GNU
tar. A line that starts with "tar" runs the program, one with "gnu" runs GNU tar in any case, and any
other is for the shell. What comes after "<<<" is what's typed. After each "tar", what was printed and
all files have to be the same, except for the time in headers of volumes. "new" is like "tar", but btar
does better there, so nothing is compared. With -v, what GNU tar does is shown.

After that, archives of random files are cut into volumes of random sizes. Those by btar have to give
the files back with both programs, and those by GNU tar with btar if they do with GNU tar."""
import difflib, hashlib, os, random, re, shutil, stat, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

args = [a for a in sys.argv[1:] if not a.startswith("-")]
only = sys.argv[sys.argv.index("-k") + 1] if "-k" in sys.argv else ""
if only:
    args.remove(only)
VERBOSE = "-v" in sys.argv
btar = os.path.abspath(args[0])
gnu = os.path.abspath(args[1] if len(args) > 1 else "/usr/bin/tar")

ROUNDS = 100
W = "-f w/a -f w/b -f w/c -f w/d -f w/e -f w/f -f w/g -f w/h -f w/i"
T = "t/a t/b t/c"
PAX = "-H pax --pax-option=delete=atime,delete=ctime"
MADE = f"gnu -cM -L10 {W} {T}"
LABELLED = f"gnu -cM -L10 -V lab {W} {T}"
PAXED = f"gnu -cM -L10 {PAX} {W} {T}"
SCRIPT = """cat > scr <<'X'
#!/bin/sh
echo "vol=$TAR_VOLUME arch=$TAR_ARCHIVE bf=$TAR_BLOCKING_FACTOR sub=$TAR_SUBCOMMAND fmt=$TAR_FORMAT v=$TAR_VERSION args=$*" >&2
[ "$1" = name ] && echo "w/new-$TAR_VOLUME" >&$TAR_FD
# Both at once, as some shells' printf writes line by line, and tar may be gone after the first.
[ "$1" = two ] && cat >&$TAR_FD <<'Y'
w/one
w/two
Y
[ "$1" = bad ] && exit 3
exit 0
X
chmod +x scr"""
LONG = "n" * 150
SPARSE = """python3 -c "
f = open('sp', 'wb'); f.seek(100000); f.write(b'x' * 7000); f.seek(300000); f.write(b'y' * 9000); f.truncate(400000)
f = open('sp2', 'wb')
for i in range(6): f.seek(i * 20000); f.write(b'z' * 700)
f.truncate(150000)" && touch -t 202311142213.20 sp sp2"""

SCENARIOS = {
    "plain": [f"tar -cvM -L10 {W} {T}", f"tar -tM {W}", f"tar -tvM {W}", f"tar -dvM {W}", f"tar -xvM {W} -C o", f"tar -xvM {W} -C o t/c", f"tar -xOM {W} t/c", "tar -tvf w/b", "tar -tf w/a"],
    "label": [f"tar -cvM -L10 -V lab {W} {T}", f"tar -tvM {W}", f"tar -tM -V lab {W}", f"tar -tM -V lab* {W}", f"tar -tM -V lap {W}", f"tar -tM -V {'l' * 82} {W}", f"tar -cM -V {'l' * 81} {W} t/c", f"tar -c -V {'l' * 100} -f w/a t/c", f"tar -tMf w/a -V {'l' * 81}", f"tar --test-label -M {W}", "tar --test-label -M -f w/a lab", "tar --test-label -M -V lab -f w/a", "tar -tf w/a -V lab", f"tar -xvM {W} -C o"],
    "pax": [f"tar -cvM -L10 {PAX} {W} {T}", f"tar -tvM {W}", f"tar -xvM {W} -C o", "tar -tvf w/b", "tar -tf w/a", f"tar -dM {W}"],
    "pax label": [f"tar -cvM -L10 {PAX},comment=bar,comment:=baz -V lab {W} {T}", f"new -tvM -V lab {W}", f"new -xvM {W} -C o", f"tar --test-label -M {W}"],
    "pax names": [f"tar -cvM -L10 {PAX},globexthdr.name=/x/%n,exthdr.name=%d/h/%f {W} {T}", f"tar -tvM {W}"],
    "oldgnu": [f"tar -cvM -L10 -H oldgnu {W} {T}", f"tar -tvM {W}"],
    "others": [f"tar -cvM -L10 -H {f} {W} {T}" for f in ("ustar", "v7")] + [f"tar -cM -V lab {o} {W} {T}" for o in ("-z", "-W -L10", "-j")] + [f"tar -tMz {W}", f"tar -cf w/a -f w/b {T}", "tar -tf w/a -f w/b", "tar -cM t/a"],
    "lengths": [f"tar -cM -L {n} {W} {T}" for n in ("1", "9", "10", "11", "15", "20", "21", "30", "100", "20b", "0", "10k", "1M")] + [f"tar -cM -L {n} {W} {T}" for n in ("-1", "x", "1.5", "''")],
    "small records": [l for n in ("2k", "9", "10", "11", "21", "30", "20b") for l in (f"tar -cM -b 2 -L {n} {W} {T}", f"tar -tM {W}")],
    "large records": [f"tar -cM -b 40 -L 20 {W} {T}", f"tar -tvM {W}", f"tar -tvM -b 1 {W}", f"tar -xM {W} -C o"],
    "exact": [l for n in (9728, 9216, 8704, 8192, 10240) for l in (f"head -c {n} /dev/zero > t/e; touch -t 202311142213.20 t/e", f"tar -cM -L10 {W} t/e", f"tar -tvM {W}", f"tar -xM {W} -C o")],
    "long names": [f"head -c 3000 /dev/zero > t/{LONG}; touch -t 202311142213.20 t/{LONG}", f"tar -cvM -L10 {W} t/{LONG} t/a t/b t/{LONG}", f"tar -tvM {W}", f"tar -xM {W} -C o", f"tar -cvM -L10 {PAX} {W} t/{LONG} t/a t/b t/{LONG}", f"tar -tvM {W}", f"tar -xM {W} -C o"],
    "sparse": [SPARSE] + [l for f in ("gnu", "oldgnu") for l in (f"tar -cSvM -L10 -H {f} {W} sp sp2 t/a", f"tar -tvM {W}", f"tar -xM {W} -C o")],
    "sparse pax": [SPARSE] + [l for v in ("0.0", "0.1", "1.0") for l in (f"new -cSvM -L10 {PAX} --sparse-version={v} {W} sp sp2 t/a", f"tar -tvM {W}", f"new -xM {W} -C o")],
    "types": ["ln -s a t/s; ln t/b t/h; mkfifo t/p; mkdir t/d; touch -h -t 202311142213.20 t/*", f"tar -cvM -L10 {W} --sort=name t", f"tar -tvM {W}", f"tar -xvM {W} -C o"],
    "incremental": ["mkdir t/d; for i in $(seq 100 700); do : > t/d/some-long-name-$i; done", "gnu -cGM -L200 --sort=name -f w/a -f w/b -f w/c t/d", f"tar -tM -f w/a -f w/b -f w/c", f"tar -xM -f w/a -f w/b -f w/c -C o"],
    "script": [SCRIPT, f"tar -cM -L10 -F ./scr -f w/a {T}", f"tar -cvM -L10 -F './scr name' -f w/a {T}", f"tar -c -L10 -F './scr name x' -f w/a -f w/b {T}", f"tar -cM -L10 -F './scr two' -f w/a {T}", f"tar -cM -L10 -F './scr bad' -f w/a {T}", f"tar -cM -L10 -F ./nothere -f w/a {T}", f"tar -cM -L10 -F 'echo hi; exit 0' -f w/a {T}",
               f"tar -cM -L10 --info-script=./scr --new-volume-script='./scr name' {PAX} -f w/a {T}", MADE, f"tar -tF ./scr {W}", "tar -tF './scr bad' -f w/a", "for i in 2 3 4; do cp w/$(echo $i | tr 234 bcd) w/new-$i; done", "tar -xvF './scr name' -f w/a -C o", f"tar -cf w/a -F ./scr {T}"],
    "typed": [f"tar -cM -L10 -f w/a {T}<<<\\n\\n\\n", f"tar -cvM -L10 -f w/a {T}<<<n w/b\\nn w/c\\nn  w/x y \\n", f"tar -cvM -L10 -f w/a {T}<<<?\\nq\\n", f"tar -cM -L10 -f w/a {T}<<<x\\ny w/b\\nn\\nn \\nn w/b\\nq", f"tar -cM -L10 -f w/a {T}<<<!\\nn w/b\\n", f"tar -cM -L10 -f w/a {T}<<<n nodir/x\\n\\n", f"tar -cM -L10 -f w/a {T}<<<n nodir/x\\nn w/b\\nn w/c\\nq",
              f"tar -cM --restrict -L10 -f w/a {T}<<<?\\n!\\nq\\n", f"tar -cM -L10 -f w/a -f w/b {T}<<<n w/c\\n\\n", f"tar -c -L10 -f w/a {T}", MADE, "tar -tMf w/a<<<n w/b\\nn w/c\\nn w/d\\n", "tar -tvMf w/a<<<n w/c\\nn w/b\\nn w/c\\nn w/d\\n", "tar -tMf w/a<<<q\\n", "tar -tMf w/a", "tar -xvMf w/a -C o<<<n w/b\\nn w/c\\nn w/d\\n", f"tar -cM -L10 -f w/a {T}<<<y\\nY\\nyes\\n", f"tar -cM -L10 -f w/a {T}<<<Q\\nq", f"tar -cM -L10 -f w/a {T}<<<n w/b"],
    "wrong": [MADE, "tar -tvM -f w/a -f w/c", "tar -tvM -f w/a -f w/a", "tar -tvM -f w/a -f nothere", "tar -tvM -f w/a -f w/b -f w/b", "tar -tvM -f w/a -f w/c -f w/b -f w/c -f w/d", "tar -tvM -f nothere -f w/a", "tar -xvM -f w/a -f w/c -f w/b -f w/c -f w/d -C o t/c", "tar -xvM -f w/a -f w/c -f w/b -f w/c -f w/d -C o", "tar -xvMf w/d -C o", "tar -xvf w/b -C o", "tar -dvM -f w/a -f w/c -f w/b -f w/c -f w/d", "new -xvM -f w/b -f w/c -f w/d -C o"],
    "short": [MADE, "head -c 9000 w/a > w/s", "tar -tM -f w/s -f w/b", "head -c 9216 w/a > w/s", "tar -tM -f w/s -f w/b", "head -c 700 w/a > w/s", "tar -tM -f w/s -f w/b", ": > w/s", "new -tM -f w/a -f w/s -f w/b -f w/c -f w/d", "head -c 5000 w/b > w/s", "tar -tM -f w/a -f w/s -f w/b -f w/c -f w/d"],
    "plain cut": ["gnu -cf w/p t/c t/b", "head -c 10240 w/p > w/a; tail -c +10241 w/p > w/b", "tar -tM -f w/a -f w/b", f"gnu -cf w/p t/a t/c t/b", "head -c 3584 w/p > w/a; tail -c +3585 w/p > w/b", "tar -tvM -f w/a -f w/b", "tar -xvM -f w/a -f w/b -C o"],
    "single": [f"gnu -cf w/p {T}", "tar -tMf w/p", "tar -xvMf w/p -C o", "tar -dMf w/p", f"gnu -czf w/z {T}", "new -tMf w/z", "new -tMf -", "tar -tMf nothere", "tar -tMf t"],
    "zeros": [MADE, f"tar -tMi {W}", f"tar -tMi {W}<<<q\\n"],
    "piped": [f"tar -cM -L10 -f - -f w/b -f w/c -f w/d {T}", MADE, "tar -tM -f - -f w/b -f w/c -f w/d<<w/a", "tar -xvM -f - -f w/b -f w/c -f w/d -C o<<w/a"],
    "full": [f"tar -cMf /dev/full {T}<<<n w/b\\n", f"tar -cvMf /dev/full -f w/b {T}", f"tar -cM -f w/a -f /dev/full -L10 {T}<<<n w/x\\nn w/y\\nn w/z\\n"] if sys.platform == "linux" else [],
    "number": ["echo 7 > w/v", f"tar -cM -L10 --volno-file=w/v -f w/a -f w/b -f w/c {T}", f"tar -cM -L10 --volno-file=w/v -V lab {W} {T}", f"tar -tM --volno-file=w/v {W}", f"tar -xM --volno-file=w/v {W} -C o", f"tar -dM --volno-file=w/v {W}"] + [l for v in ("x", "-3", "3 4", "", "0", "99999999999999999999", " 12x", "2147483648") for l in (f"printf -- '{v}' > w/v", f"tar -cM -L10 --volno-file=w/v {W} {T}")]
              + ["rm w/v", f"tar -cM -L10 --volno-file=w/v {W} {T}", f"tar -cM -L10 --volno-file=w/no/v {W} {T}", f"tar -cM --volno-file=w {W} {T}", "echo 5 > w/v", f"tar -cf w/p --volno-file=w/v {T}", "tar -tf w/p --volno-file=w/v", "tar -rf w/p --volno-file=w/v t/a", f"tar -cf w/p --volno-file=w/none {T}", "printf x > w/v", "tar -tf w/p --volno-file=w/v"],
    "append": [f"tar -cM -L10 {W} t/a", f"tar -rM -L10 {W} t/b", f"tar -tvM {W}", MADE, f"tar -rvM -L10 {W} t/c t/a", f"tar -tvM {W}", f"tar -xM {W} -C o", MADE, f"tar -uvM -L10 {W} t/c", "touch -t 202701150800.00 t/c", f"tar -uvM -L10 {W} {T}", f"tar -tvM {W}", LABELLED, f"tar -rvM -L10 -V lab {W} t/a t/b", f"tar -tvM {W}", PAXED, f"tar -rvM -L10 {W} t/a", f"tar -tvM {W}", f"new -rM -L10 -f w/x {T}<<<n w/y\\nn w/z\\nn w/zz\\n"],
    "totals": [f"tar -cM -L10 --totals {W} {T}", f"new -tM --totals {W}", f"new -cM -L10 --checkpoint=1 {W} {T}", f"new -tvMR {W}", f"new -cvMR -L10 {W} {T}"],
    "refused": [f"new --delete -M {W} t/a", f"new -AM {W} w/z"],
    "interactive": [f"tar -cwM -L10 -f w/a {T}<<<y\\ny\\nn w/b\\nn w/c\\ny\\nn w/d\\n"],
}


if sys.platform == "darwin":
    # There, GNU tar has the kind of file in the mode of this format.
    SCENARIOS = {k: [l for l in v if "-H oldgnu" not in l] for k, v in SCENARIOS.items() if k != "oldgnu"}


def clean(d):
    """An archive without the times at which its volumes were made."""
    d = bytearray(d)
    for i in range(0, len(d) - 511, 512):
        if d[i + 156:i + 157] in (b"V", b"g") and not d[i + 99] and d[i + 154:i + 156] == b"\0 ":
            d[i + 136:i + 156] = bytes(20)
        elif d[i:i + 100].find(b"GNUSparseFile.") >= 0:
            d[i:i + 100] = re.sub(rb"(?<=GNUSparseFile.)\d+", lambda m: b"0" * len(m[0]), d[i:i + 100])
            d[i + 148:i + 156] = bytes(8)
    return bytes(d)


def confused(out):
    """Whether a volume starts with a member that GNU tar takes for one that goes on there."""
    return any(k[:2] == "w/" and isinstance(v, bytes) and re.search(r"(?s)^(0: V[^\n]*\n)?(\d+: M [^\n]* at 0\n\d+: |0: g [^\n]*GNU.volume.offset=0\\n\n+(\d+: x [^\n]*\n+)?\d+: 0 [^\n]*/GNUFileParts/[^\n]*\n+\d+: )", show(v)) for k, v in out.items())


def show(d):
    """What headers an archive has."""
    out, i = [], 0
    number = lambda b: int(b.strip(b"\0 ") or b"0", 8) if not b.strip(b"\0 01234567") else -1
    while i + 512 <= len(d):
        h = d[i:i + 512]
        kind = h[156:157].decode("latin1")
        if h == bytes(512):
            out.append("-")
        elif number(h[148:156]) == sum(h[:148]) + 256 + sum(h[156:]) or kind in "Vg" and not any(h[136:156]):
            size = number(h[124:136])
            out.append(f"\n{i}: {kind} {h[:100].rstrip(bytes(1)).decode()} {size} {hashlib.md5(h).hexdigest()[:6]}" + (f" at {number(h[369:381])}" if kind == "M" else ""))
            if kind in "xg":
                out.append(" " + repr(d[i + 512:i + 512 + size].decode())[1:-1] + "\n")
                i += (size + 511) // 512 * 512
        else:
            out.append(h[:1].decode("latin1"))
        i += 512
    return re.sub(r"(.)\1{5,}", lambda m: f"{m[1]}*{len(m[0])}", "".join(out)).strip()


class Run:
    def __init__(self, tool, lines, top):
        self.top, self.tool, self.log = top, tool, []
        subprocess.run(["bash", "-c", "mkdir t w; for x in a:3000 b:25000 c:100; do head -c ${x#*:} /dev/zero | tr '\\0' ${x%:*} > t/${x%:*}; done; touch -t 202311142213.20 t/* t; chmod 644 t/*; chmod 755 t"], cwd=top, check=True)
        for line in lines:
            self.log.append((line, self.step(line)))

    def step(self, line):
        env = {"PATH": os.environ["PATH"], "LC_ALL": "C.UTF-8", "TZ": "UTC", "HOME": "/", "SHELL": "/bin/true" if os.path.exists("/bin/true") else "/usr/bin/true", "TMPDIR": "/tmp"}
        os.makedirs(self.top + "/o", exist_ok=True)
        if line[:4] in ("tar ", "gnu ", "new "):
            line, _, typed = line.partition("<<")
            given = open(os.path.join(self.top, typed), "rb").read() if typed and typed[0] != "<" else typed[1:].replace("\\n", "\n").encode()
            tool = gnu if line[0] == "g" else self.tool
            r = subprocess.run(["bash", "-c", f'exec -a tar "$0" {line[4:]}', tool], cwd=self.top, env=env, input=given, capture_output=True, timeout=30)
            if line[0] == "g" and r.returncode:
                raise Exception(f"{line}: {r.stderr.decode()}")
        else:
            r = subprocess.run(["bash", "-c", line], cwd=self.top, env=env, capture_output=True, timeout=30, check=True)
        out = {"status": r.returncode, "stdout": clean(r.stdout), "stderr": re.sub(rb"\([^()]*/s\)", b"", r.stderr)}
        out["stdout"] = re.sub(rb"(V-.* 0 )20\S+ \S+", rb"\1NOW", out["stdout"])
        for base, dirs, files in os.walk(self.top):
            dirs.sort()
            for name in sorted(files) + dirs:
                p = os.path.join(base, name)
                s = os.lstat(p)
                key = os.path.relpath(p, self.top)
                if key.startswith("w/") and stat.S_ISREG(s.st_mode):
                    out[key] = clean(open(p, "rb").read())
                else:
                    body = os.readlink(p) if stat.S_ISLNK(s.st_mode) else hashlib.md5(open(p, "rb").read()).hexdigest() if stat.S_ISREG(s.st_mode) else ""
                    out[key] = (stat.filemode(s.st_mode), s.st_size if body else 0, body, s.st_nlink)
        shutil.rmtree(self.top + "/o")
        return out


def text_of(key, v):
    if isinstance(v, bytes):
        v = show(v) if key.startswith("w/") and len(v) >= 512 or key == "stdout" and len(v) > 5000 else v.decode("utf-8", "backslashreplace")
        return [f"{key}:"] + ["  " + l for l in v.split("\n")]
    return [f"{key}: {v}"]


def compare(name):
    runs = []
    for tool in (gnu, btar) if not VERBOSE else (gnu,):
        top = tempfile.mkdtemp(prefix="btar-volumes.")
        try:
            runs.append(Run(tool, SCENARIOS[name], top).log)
        finally:
            shutil.rmtree(top)
    text, same, count = [], 0, 0
    if VERBOSE:
        before = {}
        for line, out in runs[0]:
            text.append(f"$ {line}")
            for k, v in out.items():
                if before.get(k) != v and k[:2] != "t/" and v not in (0, b""):
                    text += ["  " + l for l in text_of(k, v)]
            before = {k: v for k, v in out.items() if k[:2] == "w/"}
        return "\n".join(text), 0, 0
    before = {}, {}
    for (line, want), (_, got) in zip(*runs):
        # What didn't change was looked at before.
        old, before = before, (want, got)
        want, got = ({k: v for k, v in x.items() if k[:2] != "w/" or want.get(k) != old[0].get(k) or got.get(k) != old[1].get(k)} for x in before)
        if line[:4] != "tar " or confused(want):
            continue
        # The names of members may come before the label of a volume they're on.
        if "-cv" in line and "-V" in line or "-rv" in line:
            for x in want, got:
                x["stdout"] = b"\n".join(sorted(x["stdout"].split(b"\n")))
        count += 1
        if want == got:
            same += 1
            continue
        text.append(f"--- {name}: {line}")
        for k in sorted({*want, *got}):
            if want.get(k) != got.get(k):
                # Lines with a minus are GNU tar's, those with a plus are btar's.
                a, b = (text_of(k, x.get(k)) for x in (want, got))
                text += [f"  {k}:"] + ["  " + l[:300] for l in difflib.ndiff(a, b) if l[0] in "+-"][:40]
    return "\n".join(text), same, count


def tree_of(top):
    """All files there, with their contents and other names."""
    out, links = {}, {}
    for base, dirs, files in os.walk(top):
        for name in files + dirs:
            p = os.path.join(base, name)
            s = os.lstat(p)
            key = os.path.relpath(p, top)
            links.setdefault(s.st_ino, []).append(key)
            out[key] = [stat.filemode(s.st_mode), os.readlink(p) if stat.S_ISLNK(s.st_mode) else open(p, "rb").read() if stat.S_ISREG(s.st_mode) else b"", s.st_ino]
    for v in out.values():
        v[2] = sorted(links[v[2]])
    return out


def restore(seed):
    """Cut an archive of random files into volumes, and put it together again."""
    r = random.Random(seed)
    top = tempfile.mkdtemp(prefix="btar-volumes.")
    env = {"PATH": os.environ["PATH"], "LC_ALL": "C.UTF-8", "TZ": "UTC"}
    form, sparse = r.choice(["gnu", "gnu", "oldgnu", "pax"]), r.random() < 0.3
    record, label = r.choice([1, 2, 3, 20]), ["-V", "some"] if r.random() < 0.3 else []
    length = r.randint(max(record, 24), 200) * 512
    options = ["-M", "-H", form, f"-b{record}", "-L", f"{length // 512}b", *label, *["-S"][:sparse], *r.choice([[], ["-v"], ["--totals"]])]
    problems, right = [], {}
    try:
        os.mkdir(top + "/t")
        places = ["t"]
        for i in range(r.randint(1, 30)):
            name = f"{r.choice(places)}/{i}" + "x" * r.choice([0, 0, 5, 90, 97, 98, 99, 100, 101, 200])
            p = os.path.join(top, name)
            what = r.random()
            if what < 0.1:
                os.mkdir(p)
                places.append(name)
            elif what < 0.2:
                os.symlink("y" * r.choice([1, 99, 100, 101, 150]), p)
            elif what < 0.3 and i:
                old = [os.path.join(b, f) for b, _, fs in os.walk(top + "/t") for f in fs]
                if old:
                    os.link(r.choice(sorted(old)), p, follow_symlinks=False)
            else:
                with open(p, "wb") as f:
                    if r.random() < 0.4 and sparse:
                        for _ in range(r.randint(1, 30)):
                            f.seek(r.randint(1, 20) * 4096, 1)
                            f.write(bytes([r.randint(1, 255)]) * r.choice([1, 512, 700, 4096, 9000]))
                        f.truncate(f.tell() + r.randint(0, 9999))
                    else:
                        f.write(r.randbytes(r.choice([0, 1, 511, 512, 513, 1024, r.randint(0, 40000)])))
        want = tree_of(top + "/t")
        for made in gnu, btar:
            volumes = []
            for i in range(400):
                volumes += ["-f", f"{'bg'[made == gnu]}{i}"]
            a = subprocess.run([made, "-c", *options, *volumes, "t"], cwd=top, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
            if a.returncode and made == btar:
                problems.append(f"making them: {a.stderr.decode()[-500:]}")
                continue
            for used in gnu, btar:
                out = top + "/out"
                os.mkdir(out)
                b = subprocess.run([used, "-xM", *volumes, "-C", "out"], cwd=top, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
                right[made, used] = not b.returncode and tree_of(out + "/t") == want
                # GNU tar can't put some of its own archives together: sparse files whose map a volume
                # ends with, and in the pax format any sparse file, and volumes with nothing but a label
                # before the header of a member.
                known = used == gnu and (sparse and not right[gnu, gnu] or (sparse or label) and form == "pax")
                if not right[made, used] and not known and not (made == gnu and (used == gnu or not right[gnu, gnu])):
                    problems.append(f"made by {made}, restored by {used}: status {b.returncode} {b.stderr.decode()[-500:]}")
                shutil.rmtree(out)
    finally:
        shutil.rmtree(top)
    return "\n".join(f"--- {seed} ({' '.join(options)}): {p}" for p in problems), not problems, sum(right.get((gnu, x), False) for x in [gnu])


names = [n for n in SCENARIOS if re.search(only, n)]
with ThreadPoolExecutor(6) as pool:
    results = list(pool.map(compare, names))
for text, _, _ in results:
    if text:
        print(text)
same, count = sum(r[1] for r in results), sum(r[2] for r in results)
if not only:
    with ThreadPoolExecutor(6) as pool:
        again = list(pool.map(restore, range(ROUNDS)))
    for text, _, _ in again:
        if text:
            print(text)
    good = sum(r[1] for r in again)
    print(f"{good} of {ROUNDS} restored, and {sum(r[2] for r in again)} of GNU tar's own")
print(f"{same} of {count} the same")
sys.exit(same != count or not only and good != ROUNDS)
