#!/usr/bin/env python3
"""Read and make compressed archives with btar and GNU tar, and compare what comes out.

usage: packed.py BTAR [GNU_TAR] [-k TEXT]

What GNU tar's helper programs say in their own words isn't compared, only that there is trouble.
Decoders give up at different places in damaged data, so there it's enough if one gets as far as the
other, or further."""
import concurrent.futures, gzip, hashlib, os, random, re, shutil, subprocess, sys, tempfile

args = sys.argv[1:]
only = ""
if "-k" in args:
    i = args.index("-k")
    only = args[i + 1]
    del args[i:i + 2]
btar = os.path.abspath(args[0])
gnu = shutil.which(args[1] if len(args) > 1 else "tar")
work = tempfile.mkdtemp(prefix="btar-packed.")
random.seed(7)
ENV = {"PATH": os.environ["PATH"], "LC_ALL": "C.UTF-8", "TZ": "UTC", "HOME": "/"}
WORDS = [bytes(random.choices(b"abcdefghijklmnopqrstuvwxyz", k=random.randint(2, 9))) for _ in range(3000)]


def prose(size):
    out = []
    while size > 0:
        out.append(random.choice(WORDS) + b" ")
        size -= len(out[-1])
    return b"".join(out)


def write(path, body):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(body)


def pack(program, body):
    return subprocess.run(program, input=body, stdout=subprocess.PIPE, check=True).stdout


def make():
    for i in range(160):
        write(f"t/small/{i % 20}/{i}", prose(i * 27))
    write("t/prose", prose(1_500_000))
    write("t/noise", random.randbytes(700_000))
    write("t/zeros", bytes(2_000_000))
    write("t/one", b"1\n")
    for base, dirs, files in os.walk("t"):
        for n in dirs + files:
            os.utime(os.path.join(base, n), (0, 1_500_000_000))
    os.utime("t", (0, 1_500_000_000))
    subprocess.run([gnu, "--sort=name", "-cf", "full.tar", "t"], check=True)
    subprocess.run([gnu, "--sort=name", "-cf", "tiny.tar", "t/one", "t/small/7"], check=True)
    # Large enough for several threads to help with it.
    for i in range(30):
        write(f"l/{i}", b"".join(random.choice((prose, prose, random.randbytes, bytes))(int(10 ** random.uniform(1, 5.7))) for _ in range(5)))
    subprocess.run([gnu, "--sort=name", "--mtime=@1500000000", "-cf", "large.tar", "l"], check=True)
    # A name that looks like compressed data.
    write("./BZh91AY", b"x")
    subprocess.run([gnu, "-cf", "sly.tar", "BZh91AY"], check=True)
    full, tiny = open("full.tar", "rb").read(), open("tiny.tar", "rb").read()
    packers = {"gz": ["gzip"], "gz0": ["pigz", "-0"], "pgz": ["pigz", "-9"], "zst": ["zstd", "-q"], "zst19": ["zstd", "-q", "-15", "--long=25"], "zstn": ["zstd", "-q", "--no-check"], "bz2": ["bzip2"], "xz": ["xz", "-1"], "lzma": ["xz", "--format=lzma", "-1"]}
    names = []
    def add(name, body):
        with open(name, "wb") as f:
            f.write(body)
        names.append(name)
    for end, program in packers.items():
        if not shutil.which(program[0]):
            continue
        for name, body in ("full", full), ("tiny", tiny):
            packed = pack(program, body)
            add(f"{name}.{end}", packed)
            if name == "full" and end not in ("gz", "zst"):
                continue
            for cut in (1, 9, 20, 700, len(packed) // 2, len(packed) - 9, len(packed) - 1):
                add(f"{name}-cut{cut}.{end}", packed[:cut])
            add(f"{name}-garbage.{end}", packed + b"garbage")
            if end != "gz" or sys.platform != "darwin":
                # The gzip there doesn't mind.
                add(f"{name}-zeros.{end}", packed + bytes(3000))
            for at in (3, len(packed) // 3, len(packed) - 6):
                add(f"{name}-bad{at}.{end}", packed[:at] + bytes([packed[at] ^ 0x55]) + packed[at + 1:])
    large = open("large.tar", "rb").read()
    part = len(large) // 4 + 1
    parts = [large[i:i + part] for i in range(0, len(large), part)]
    for end, program in ("gz", ["gzip", "-1"]), ("gz9", ["gzip", "-9"]), ("pgz", ["pigz"]), ("zst", ["zstd", "-q", "-1"]), ("zst19", ["zstd", "-q", "-12", "--long=24"]), ("zstm", ["zstd", "-q", "-T0", "-5"]):
        if shutil.which(program[0]):
            packed = pack(program, large)
            add(f"large.{end}", packed)
            add(f"large-parts.{end}", b"".join(pack(program, p) for p in parts))
            for cut in random.sample(range(len(packed) // 5, len(packed)), 2):
                add(f"large-cut{cut}.{end}", packed[:cut])
            for at in random.sample(range(len(packed) // 5, len(packed)), 4):
                add(f"large-bad{at}.{end}", packed[:at] + bytes([packed[at] ^ 0x55]) + packed[at + 1:])
    half = len(tiny) // 1024 * 512
    add("joined.gz", b"".join(pack(["gzip"], tiny[i:i + 1000]) for i in range(0, len(tiny), 1000)))
    add("joined.zst", b"".join(pack(["zstd", "-q"], tiny[i:i + 1000]) for i in range(0, len(tiny), 1000)))
    add("skip.zst", b"\x53\x2a\x4d\x18\5\0\0\0hello" + pack(["zstd", "-q"], tiny[:half]) + b"\x50\x2a\x4d\x18\0\0\0\0" + pack(["zstd", "-q"], tiny[half:]))
    add("named.gz", gzip.compress(tiny)[:3] + b"\x1c" + gzip.compress(tiny)[4:10] + b"\4\0abcdname\0" + b"comment" * 50000 + b"\0" + gzip.compress(tiny)[10:])
    add("half.gz", pack(["gzip"], tiny[:half]))
    add("half.zst", pack(["zstd", "-q"], tiny[:half]))
    add("noend.gz", pack(["gzip"], tiny[:-10240 - len(tiny) % 10240] if len(tiny) % 10240 else tiny.rstrip(b"\0") + bytes(-len(tiny.rstrip(b"\0")) % 512)))
    add("text.gz", pack(["gzip"], b"not an archive\n" * 100))
    add("text", b"not an archive\n" * 100)
    add("empty.gz", pack(["gzip"], b""))
    add("few.gz", pack(["gzip"], b"12345"))
    add("empty", b"")
    add("twice.gz", pack(["gzip"], pack(["gzip"], tiny)))
    for end in "tgz", "taz", "tzst", "tbz2", "txz", "tlz", "tar.gz":
        add("words." + end, b"hello")
        add("odd." + end, b"hello" + tiny[5:])
        add("late." + end, tiny[512:])
        add("void." + end, b"")
        add("nil." + end, bytes(10240))
    add("wrong.gz", pack(["zstd", "-q"], tiny))
    # What `compress` makes: nine bits for each byte, and a fresh start before that isn't enough.
    codes = [c for i in range(0, len(tiny), 200) for c in [*tiny[i:i + 200], 256, *[0] * (-(len(tiny[i:i + 200]) + 1) % 8)]]
    add("tiny.Z", b"\x1f\x9d\x90" + b"".join(sum(c << 9 * k for k, c in enumerate(codes[i:i + 8])).to_bytes(9, "little") for i in range(0, len(codes), 8)))
    names.append("sly.tar")
    names.append("tiny.tar")
    return names


def read_cases(names):
    for n in names:
        yield ["-tf", n]
        yield ["-xf", n]
        if n.startswith(("full", "large")) and DAMAGED.search(n):
            continue
        if n.startswith(("tiny", "sly", "half", "joined")):
            yield ["-tvf", n, "t/one"]
            yield ["-xOf", n, "t/small/7/7", "nope"]
        option = {"gz": "-z", "gz0": "-z", "gz9": "-z", "pgz": "-z", "bz2": "-j", "xz": "-J", "zst": "--zstd", "zst19": "--zstd", "zstn": "--zstd", "zstm": "--zstd", "lzma": "--lzma"}.get(n.rpartition(".")[2])
        if option:
            yield ["<", n, option, "-tf", "-"]
            yield ["<", n, option, "-xf", "-"]
            yield ["|", n, option, "-t"]
            # How GNU tar takes it when a decoder is stopped depends on which one it is.
            if not DAMAGED.search(n) and "garbage" not in n and "zeros" not in n and (sys.platform != "darwin" or not n.startswith(("full.zst", "large.zst", "large-parts.zst"))):
                yield ["-t", option, "-f", n, "--occurrence", "t/one"]
        elif "." not in n or n.endswith(".tar"):
            yield ["-tzf", n]
            yield ["--zstd", "-tf", n]
            yield ["-tjf", n]
    yield ["-I", "gzip", "-tf", "tiny.gz"]
    yield ["-I", "gzip -v", "-tf", "tiny.gz"]
    yield ["-I", "nonesuch", "-tf", "tiny.gz"]
    yield ["-I", "false", "-tf", "tiny.gz"]
    yield ["-I", "sh -c 'gzip -d'", "-xf", "tiny.gz"]
    yield ["-tzf", "missing"]
    yield ["-tzf", "."]
    yield ["-tzf", "tiny.zst"]
    yield ["--zstd", "-tf", "tiny.gz"]
    # Not every zstd knows these.
    more = [("--zstd", end) for end in ("xz", "lzma") if os.path.exists(f"tiny.{end}") and subprocess.run(["zstd", "-qdc", f"tiny.{end}"], capture_output=True).returncode == 0]
    for option, end in [("-z", "Z"), *more]:
        yield [option, "-tf", f"tiny.{end}"]
        yield [option, "-xf", f"tiny.{end}", "t/one"]
    yield ["--test-label", "-zf", "tiny.gz"]
    yield ["-tRzf", "tiny.gz"]
    yield ["--totals", "-tf", "tiny.gz"]


OURS = re.compile(rb"ompressed data|: Not in |Child |\(child\)|Error is not recoverable|Exiting with failure|: Needs |Compressed with |Cannot run|Cannot open|Cannot read")


DAMAGED = re.compile("cut|bad")


def tell(text):
    """What `tar` itself says, without what's about decoders and how it gives up."""
    return [l for l in re.sub(rb", [0-9.]+[KMGT]?i?B/s", b", SPEED", text).split(b"\n") if l.startswith(b"tar: ") and not OURS.search(l)]


def tree(path):
    out = {}
    for base, dirs, files in os.walk(path):
        for d in dirs:
            out[os.path.join(base, d)] = None
        for f in files:
            p = os.path.join(base, f)
            out[p] = hashlib.md5(open(p, "rb").read()).hexdigest() + f" {os.stat(p).st_mtime}"
    return out


def run(tool, case, n, which):
    here = f"{n}.{which}"
    os.mkdir(here)
    source = subprocess.DEVNULL
    feeder = None
    argv = list(case)
    if argv[0] == "<":
        source = open(argv[1], "rb")
        argv = argv[2:]
    elif argv[0] == "|":
        feeder = subprocess.Popen(["dd", "bs=7001", "status=none", "if=" + argv[1]], stdout=subprocess.PIPE)
        source = feeder.stdout
        argv = argv[2:]
    argv = [os.path.join("..", a) if os.path.isfile(a) and i > 0 and argv[i - 1].endswith("f") else a for i, a in enumerate(argv)]
    try:
        r = subprocess.run(["tar"] + argv, executable=tool, env=ENV, stdin=source, capture_output=True, timeout=40, cwd=here)
    except subprocess.TimeoutExpired:
        return b"timed out", [], -1, {}
    if feeder:
        feeder.stdout.close()
        feeder.wait()
    made = {k.replace(here, "", 1): v for k, v in tree(here).items()}
    shutil.rmtree(here)
    return r.stdout, tell(r.stderr), r.returncode, made


def check_read(job):
    n, case = job
    want, got = run(gnu, case, n, "gnu"), run(btar, case, n, "btar")
    wrong = []
    if DAMAGED.search(" ".join(case)):
        differ = sorted(k for k in want[3].keys() & got[3].keys() if want[3][k] != got[3][k])
        if want[0].startswith(got[0]) or got[0].startswith(want[0]):
            # GNU tar may take damaged data for the end of the archive, and leave it at that.
            got = want[0], want[1], want[2] if got[2] == 2 else got[2], want[3] if len(differ) < 2 else got[3]
    for what, a, b in zip(("stdout", "stderr", "exit status"), want, got):
        if a != b:
            wrong.append(f"  {what}: GNU {str(a)[-300:]}\n    btar {str(b)[-300:]}")
    if want[3] != got[3]:
        differ = sorted(k for k in want[3].keys() | got[3].keys() if want[3].get(k, 0) != got[3].get(k, 0))
        wrong.append(f"  files: {len(want[3])} and {len(got[3])}, different: {differ[:5]}")
    return " ".join(case), wrong


# How to get at what's in an archive, by how it starts.
OPENERS = {b"\x1f\x8b": ["gzip", "-dc"], b"\x28\xb5": ["zstd", "-qdc"], b"BZ": ["bzip2", "-dc"], b"\xfd7": ["xz", "-dc"], b"]\0": ["xz", "-dc"]}


def make_cases():
    trees = ["one", "small", "prose", "zeros", "."], ["one"], ["small/7"], ["noise", "small"]
    for tree in trees:
        for coding in ["-z"], ["--zstd"], ["-j"], ["-J"], ["--lzma"], ["-I", "gzip -1"], ["-I", "cat | gzip"]:
            if coding[0] in ("-j", "-J", "--lzma") and "prose" in tree:
                continue
            for cores in 1, 0:
                yield {}, cores, ["-c", *coding, "-f", "OUT", *tree]
            yield {}, 0, ["-cv", *coding, "-f", "-", *tree]
        for v in "-1", "-9", "--best", "-n -3", "":
            yield {"GZIP": v}, 0, ["-czf", "OUT", *tree]
        for v in "1", "4", "5", "9", "12", "16", "-5", "x", "":
            yield {"ZSTD_CLEVEL": v}, 0, ["-c", "--zstd", "-f", "OUT", *tree]
    for end in "gz", "tgz", "taz", "bz2", "tz2", "tbz2", "tbz", "xz", "txz", "zst", "tzst", "tar", "GZ", "gz.bak", "Zz", "":
        yield {}, 0, ["-caf", "OUT." + end, "one"]
        yield {}, 0, ["-cajf", "OUT." + end, "one"]
    yield {}, 0, ["-czf", "missing/OUT", "one"]
    yield {}, 0, ["-czf", "OUT", "one", "missing"]
    yield {}, 0, ["-czf", "/dev/full", "prose"]
    yield {}, 0, ["-cJf", "/dev/full", "noise"]
    yield {}, 0, ["-czf", "/dev/null", "prose"]
    for program in "nonesuch", "false", "exit 3", "gzip; exit 5", "kill -9 $$":
        yield {}, 0, ["-I", program, "-cf", "OUT", "one"]
        yield {}, 0, ["-I", program, "-cf", "OUT", "prose", "noise", "zeros"]


def check_make(job):
    n, (env, cores, case) = job
    results = []
    for tool in gnu, btar:
        here = f"m{n}.{'gnu' if tool == gnu else 'btar'}"
        os.mkdir(here)
        argv = [a.replace("OUT", f"{work}/{here}/OUT") for a in case]
        argv[-1:-1] = ["--sort=name"]
        limit = (lambda: os.sched_setaffinity(0, {n % os.cpu_count()})) if cores and hasattr(os, "sched_setaffinity") else None
        try:
            r = subprocess.run(["tar"] + argv, executable=tool, env={**ENV, **env}, stdin=subprocess.DEVNULL, capture_output=True, timeout=60, cwd="t", preexec_fn=limit)
        except subprocess.TimeoutExpired:
            results.append(("timed out",) * 5)
            continue
        made = sorted(os.listdir(here))
        body = open(os.path.join(here, made[0]), "rb").read() if made else r.stdout
        kind, size = "", len(body)
        opener = OPENERS.get(body[:2])
        if opener:
            kind = body[:2]
            whole = subprocess.run(opener, input=body, capture_output=True)
            body = whole.stdout if whole.returncode == 0 else b"damaged: " + whole.stderr
        shutil.rmtree(here)
        results.append((made, kind, r.returncode, b"" if r.returncode or env else r.stderr, hashlib.md5(body).hexdigest() if r.returncode == 0 else "", size, len(body)))
    a, b = results
    if "--lzma" in case and a[1] != b[1]:
        # Some systems have an `lzma` that writes xz data.
        a = a[0], b[1], *a[2:]
    wrong = [f"  {what}: GNU {str(x)[:300]}\n    btar {str(y)[:300]}" for what, x, y in zip(("files", "coding", "exit status", "stderr", "contents"), a, b) if x != y]
    if not wrong and b[2] == 0 and b[1] and b[5] > a[5] * 1.03 + 200:
        wrong.append(f"  size: GNU {a[5]}, btar {b[5]}")
    return " ".join([f"{k}={v!r}" for k, v in env.items()] + case) + " (one core)" * bool(cores), wrong


def check(job):
    return check_read(job) if isinstance(job[1], list) else check_make(job)


try:
    os.chdir(work)
    names = make()
    jobs = [(n, c) for n, c in enumerate([*make_cases(), *read_cases(names)]) if only in str(c)]
    failed = 0
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for case, wrong in pool.map(check, jobs):
            if wrong:
                failed += 1
                print("tar " + case)
                print("\n".join(wrong))
    print(f"{len(jobs) - failed} of {len(jobs)} the same")
    sys.exit(failed > 0)
finally:
    os.chdir("/")
    shutil.rmtree(work)
