#!/usr/bin/env python3
"""Compare what btar and GNU tar do at checkpoints.

usage: checkpoint.py BTAR [GNU_TAR] [-k TEXT]

Speeds and times differ, so they are left out."""
import array, concurrent.futures, fcntl, itertools, os, random, re, shutil, signal, subprocess, sys, tempfile, termios, time

args = sys.argv[1:]
only = ""
if "-k" in args:
    i = args.index("-k")
    only = args[i + 1]
    del args[i:i + 2]
btar = os.path.abspath(args[0])
gnu = shutil.which(args[1] if len(args) > 1 else "tar")
work = tempfile.mkdtemp(prefix="btar-checkpoint.")
random.seed(23)

# `A` stands for an archive that's made, `OLD` for one that's there, and `COPY` for a copy of that.
CASES = []
for options in (["--checkpoint=30"], ["--checkpoint"], ["--checkpoint=.40"], ["--checkpoint=1", "--checkpoint-action=echo=%u %s %T"], ["--checkpoint=7", "--checkpoint-action=dot"],
                ["--checkpoint=50", "--checkpoint-action=totals", "--checkpoint-action=echo"], ["--checkpoint=20", "--checkpoint-action=exec=env | grep ^TAR_ | sort >&2"]):
    CASES += [(options + rest, None) for rest in (
        ["-cf", "A", "t"], ["-cvf", "A", "--sort=name", "t"], ["-cf", "A", "-b1", "t/1"], ["-cf", "A", "-b7", "--format=pax", "t"], ["-cf", "-", "t"], ["-cvf", "-", "--sort=name", "t"],
        ["-tf", "OLD"], ["-tvf", "OLD"], ["-tf", "OLD", "--no-seek"], ["-tf", "OLD", "-b1"], ["-xf", "OLD", "-C", "OUT"], ["-xvf", "OLD", "-C", "OUT"], ["-xvf", "OLD", "-C", "OUT", "t/2"],
        ["-df", "OLD"], ["-rf", "COPY", "t/2"], ["-uf", "COPY", "t"], ["-xOf", "OLD"],
    )]
    CASES += [(options + rest, "OLD") for rest in (["-tf", "-", "-i"], ["-xf", "-", "-C", "OUT"], ["-tvf", "-", "--no-seek"])]
    CASES += [(options + rest, None) for rest in (["-czf", "A", "t"], ["-tzf", "OLD.gz"], ["-xvf", "OLD.gz", "-C", "OUT"])]
FORMS = ("a%*b|%{30}*|%{5}*c%zd%{x}q%{%Y}t%5u|%{ab}u|%-5u|%{a}s", "%{open", r"\t|\n|\a|\101|%%", "%{}T|%{R}T|%{,X}T|%{,}T|%{r,w,d}T", "", "%{%%}t|%{%s}t".replace("%s", "%Y"), "%{0}*x%{80}*y%*z")
CASES += [([m, "OLD" if m == "-tf" else "A", "--no-seek", "--checkpoint=60", "--checkpoint-action=echo=" + f] + ["t"] * (m == "-cf"), None) for f in FORMS for m in ("-tf", "-cf")]
CASES += [(["-cf", "A", *o, "t"], None) for o in (
    ["--checkpoint=x"], ["--checkpoint=.x"], ["--checkpoint=."], ["--checkpoint=0"], ["--checkpoint=0", "--checkpoint-action=dot"], ["--checkpoint-action=dot"], ["--checkpoint-action=dotty"], ["--checkpoint-action=exec"],
    ["--checkpoint-action=sleep=x"], ["--checkpoint-action=sleep=0"], ["--checkpoint-action=wait=FOO"], ["--checkpoint-action=wait=SIGUSR9"], ["--checkpoint-action=exec=exit 3"], ["--checkpoint-action=exec="],
    ["--checkpoint-action=bell"], ["--checkpoint-action=ttyout=x"], ["--checkpoint-action=ttyout"], ["--checkpoint-action=echo=a", "--checkpoint-action=dot", "--checkpoint-action=echo"], ["-v", "--index-file=INDEX", "--checkpoint-action=dot"],
)]


def plain(text):
    text = re.sub(rb"[\d.]+[KMGT]?i?B/s", b"SPEED", text)
    return text


def run(tool, case, n, which):
    argv, stdin = case
    here = f"{work}/{n}.{which}"
    os.mkdir(here)
    names = {"A": f"{here}/a", "OLD": f"{work}/old.tar", "OLD.gz": f"{work}/old.tar.gz", "COPY": f"{here}/copy", "OUT": here}
    if "COPY" in argv:
        shutil.copy(f"{work}/old.tar", f"{here}/copy")
    argv = [names.get(a, a.replace("INDEX", here + "/index")) for a in argv]
    env = {"PATH": os.environ["PATH"], "LC_ALL": "C.UTF-8", "TZ": "Europe/Berlin", "HOME": "/", **({"COLUMNS": "47"} if n % 2 else {})}
    with open(names[stdin] if stdin else os.devnull, "rb") as f:
        r = subprocess.run(["tar"] + argv, executable=tool, cwd=f"{work}/w", env=env, capture_output=True, timeout=60, stdin=f)
    index = open(f"{here}/index", "rb").read() if os.path.exists(f"{here}/index") else b""
    out = r.stdout if len(r.stdout) < 100_000 else b"%d bytes" % len(r.stdout)
    shutil.rmtree(here)
    return plain(out).replace(here.encode(), b"HERE"), plain(r.stderr).replace(here.encode(), b"HERE"), index, b"%d" % r.returncode


def check(job):
    n, case = job
    want, got = run(gnu, case, n, "gnu"), run(btar, case, n, "btar")
    return case, [f"  {what}:\n    GNU  {a[-700:]!r}\n    btar {b[-700:]!r}" for what, a, b in zip(("stdout", "stderr", "index", "exit status"), want, got) if a != b]


def signalled(tool, args):
    """What `tool` says when it's asked for totals while it waits for more of the archive."""
    p = subprocess.Popen(["tar", "--totals=USR1"] + args, executable=tool, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    data = open(f"{work}/old.tar", "rb").read()
    said, at = b"", 0
    for to in (600_000, 1_000_000, 2_700_000):
        p.stdin.write(data[at:to])
        p.stdin.flush()
        at, left = to, array.array("i", [1])
        while left[0] > 0 and p.poll() is None:
            time.sleep(0.05)
            fcntl.ioctl(p.stdin, termios.FIONREAD, left)
        time.sleep(0.05)
        p.send_signal(signal.SIGUSR1)
        said += p.stderr.readline()
    p.stdin.write(data[at:])
    p.stdin.close()
    said += p.stderr.read()
    return plain(said) + b"%d" % p.wait()


def check_signals():
    """As `check`, for some that are asked by a signal."""
    if not sys.platform.startswith("linux"):
        return
    os.makedirs(f"{work}/s")
    for args in (["-tf", "-"], ["-xf", "-", "-C", f"{work}/s"], ["-tf", "-", "--totals"]):
        if only not in " ".join(args):
            continue
        want, got = signalled(gnu, args), signalled(btar, args)
        yield (["--totals=USR1"] + args, "OLD"), [] if want == got else [f"  GNU  {want!r}\n  btar {got!r}"]


try:
    os.makedirs(f"{work}/w/t/d")
    os.chdir(f"{work}/w")
    for name, size in (("1", 300_000), ("2", 300_000), ("3", 9728), ("d/4", 100_000), ("d/5", 0), ("d/6", 20_000), ("7", 2_000_000)):
        with open(f"t/{name}", "wb") as f:
            f.write(random.randbytes(size))
    subprocess.run([gnu, "-cf", f"{work}/old.tar", "--sort=name", "t"], check=True)
    subprocess.run(["gzip", "-k", f"{work}/old.tar"], check=True)
    jobs = [(n, c) for n, c in enumerate(CASES) if only in " ".join(c[0])]
    count = failed = 0
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for case, wrong in itertools.chain(pool.map(check, jobs), check_signals()):
            count += 1
            if wrong:
                failed += 1
                print("tar " + " ".join(case[0]) + (f" < {case[1]}" if case[1] else ""))
                print("\n".join(wrong))
    print(f"{count - failed} of {count} the same")
    sys.exit(failed > 0)
finally:
    shutil.rmtree(work)
