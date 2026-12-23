#!/usr/bin/env python3
"""Time btar against other archivers on whole trees.

usage: bench.py [--rounds N] [--tasks TASK,...] [--also NAME=PATH]... [--out FILE.json] TREE...

Tools take turns within each round, so that a slow spell on a shared machine hits all of them. The
first round isn't counted. Archives and extracted trees are checked once per tool: an archive has to
list like GNU tar's, and a tree has to come out of GNU tar byte for byte like the original. Prints
Markdown tables. BTAR names the program to time; others take part if they are installed."""
import argparse, hashlib, json, os, random, shutil, statistics, subprocess, sys, time

parser = argparse.ArgumentParser()
parser.add_argument("--rounds", type=int, default=5)
parser.add_argument("--tasks", default="create,extract,list,create-gz,extract-gz,create-zst,extract-zst")
parser.add_argument("--also", action="append", default=[])
parser.add_argument("--only", default="", help="names of tools, with commas")
parser.add_argument("--slow", type=float, default=40, help="seconds after which a tool only runs once")
parser.add_argument("--out", default="bench.json")
parser.add_argument("trees", nargs="+")
args = parser.parse_args()
args.out = os.path.abspath(args.out)

BTAR = os.path.abspath(os.environ.get("BTAR", "build/btar"))
GNU = "/usr/bin/tar" if sys.platform == "linux" else "gtar"
CPUS = str(os.cpu_count())
ENV = {**os.environ, "LC_ALL": "C.UTF-8"}
OURS = [("btar", BTAR)] + [(n, os.path.abspath(p)) for n, p in (a.split("=", 1) for a in args.also)]


def tools(task):
    """(name, command). `A` is the archive, `T` the tree to pack and `D` where to extract to."""
    kind, _, coding = task.partition("-")
    flag = {"": [], "gz": ["-z"], "zst": ["--zstd"]}[coding]
    plain = {"create": ["-cf", "A", "T"], "extract": ["-xf", "A", "-C", "D"], "list": ["-tf", "A"]}[kind]
    for name, path in OURS:
        yield name, [path, *flag, *plain]
    yield "GNU tar", [GNU, *flag, *plain]
    if coding == "gz":
        yield "GNU tar + pigz", [GNU, "-I", "pigz", *plain]
    if coding == "zst" and kind == "create":
        yield "GNU tar + zstd -T0", [GNU, "-I", "zstd -T0", *plain]
    if kind == "create" and coding == "zst":
        yield "bsdtar", ["bsdtar", "--options", "zstd:threads=" + CPUS, *flag, *plain]
    else:
        yield "bsdtar", ["bsdtar", *flag, *plain]
    if coding != "zst":
        yield "busybox", ["busybox", "tar", *flag, *plain]
    if not coding:
        yield "uutils tar", ["uutar", *plain]
    if kind == "create" and coding != "zst":
        yield "vaar", ["vaar", "create", *(["-c", "gzip"] if coding else []), "A", "T"]
    if kind == "extract" and coding != "zst":
        yield "vaar", ["vaar", "extract", "-t", CPUS, *(["-c", "gzip"] if coding else []), "-d", "D", "A"]
    if task == "create":
        yield "fastar", ["fastar", "T", ">A"]
    if task == "extract":
        yield "puntar", ["puntar", "-workers", CPUS, "-file", "A", "-dir", "D"]
    if task == "create-zst":
        yield "rargz", ["rargz", "--no-progress", "T", ">A"]
    if task == "extract-zst":
        yield "rargz", ["rargz", "--no-progress", "--extract", "-o", "D", "<A"]


def start(command, names, weigh=False):
    """Run a command and return its seconds and processor seconds, or None if it failed. To weigh it
    is to find its peak memory instead. For the system, a process is as large as the one that started
    it was, so that has to be a small one."""
    words, stdin, stdout = [], subprocess.DEVNULL, subprocess.DEVNULL
    for w in command:
        if w in ("<A", ">A"):
            if w[0] == "<":
                stdin = open(names["A"], "rb")
            else:
                stdout = open(names["A"], "wb")
        else:
            words.append(names.get(w, w))
    weigh = weigh and os.path.exists("/usr/bin/time") and sys.platform == "linux"
    if weigh:
        words = ["/usr/bin/time", "-q", "-o", "weight", "-f", "%M"] + words
    begin = time.perf_counter()
    p = subprocess.Popen(words, stdin=stdin, stdout=stdout, stderr=subprocess.PIPE, env=ENV)
    said = p.stderr.read()
    _, status, use = os.wait4(p.pid, 0)
    took = time.perf_counter() - begin
    p.returncode = os.waitstatus_to_exitcode(status)
    if p.returncode != 0:
        print(f"{' '.join(words)[:200]}: exit status {p.returncode}: {said[-300:].decode(errors='replace')}", file=sys.stderr)
        return None
    if weigh:
        with open("weight") as f:
            memory[command[0]] = int(f.read()) * 1024
        os.unlink("weight")
    return took, use.ru_utime + use.ru_stime


def listing(archive):
    """What GNU tar finds in an archive, in no particular order."""
    out = subprocess.run([GNU, "--numeric-owner", "--full-time", "-tvf", archive], capture_output=True, env=ENV)
    lines = sorted(l.replace(b"/./", b"/").rstrip(b"/") for l in out.stdout.split(b"\n"))
    return hashlib.sha256(b"\n".join(lines)).hexdigest() if out.returncode == 0 else "unreadable"


def contents(where, tree):
    """A digest of a tree with all names, modes, times, links and contents."""
    p = subprocess.Popen([GNU, "--sort=name", "--format=posix", "--pax-option=delete=atime,delete=ctime", "--mtime=@0", "-cf", "-", "-C", where, tree], stdout=subprocess.PIPE, env=ENV)
    digest = hashlib.sha256()
    while part := p.stdout.read(1 << 20):
        digest.update(part)
    p.wait()
    times = subprocess.run(["find", tree, "-printf", "%p %Ts\n"], cwd=where, capture_output=True, env=ENV) if sys.platform == "linux" else None
    if times:
        digest.update(b"\n".join(sorted(times.stdout.split(b"\n"))))
    return digest.hexdigest()


def version(command):
    out = subprocess.run(command, capture_output=True, text=True)
    return (out.stdout or out.stderr).splitlines()[0]


memory = {}
chosen = set(filter(None, args.only.split(",")))
results = []
print(f"{CPUS} CPUs; {version([GNU, '--version'])}" + (f", {version(['bsdtar', '--version'])}" if shutil.which("bsdtar") else ""), "\n")
for path in args.trees:
    parent, tree = os.path.split(os.path.abspath(path))
    os.chdir(parent)
    files = sum(len(f) for _, _, f in os.walk(tree))
    size = sum(os.lstat(os.path.join(b, f)).st_size for b, _, fs in os.walk(tree) for f in fs)
    print(f"#### {tree}: {files:,} files, {size / 1e6:,.0f} MB\n", flush=True)
    given = {}
    for end, flag in ("", []), ("gz", ["-z"]), ("zst", ["--zstd"]):
        if any(t.partition("-")[2] == end for t in args.tasks.split(",")):
            given[end] = f"given.tar.{end}".strip(".")
            subprocess.run([GNU, *flag, "-cf", given[end], tree], check=True, env=ENV)
    like = {end: listing(name) for end, name in given.items()}
    original = contents(".", tree)
    for task in args.tasks.split(","):
        kind, _, coding = task.partition("-")
        times, sizes, fine, heavy = {}, {}, {}, {}
        for round in range(args.rounds + 1):
            # Nobody should always come after the same one, whose files the disk may still be busy with.
            order = list(tools(task))
            random.Random(round).shuffle(order)
            for name, command in order:
                if chosen and name not in chosen or not shutil.which(command[0]) or fine.get(name) == "failed":
                    continue
                if times.get(name) and min(times[name])[0] > args.slow:
                    continue
                names = {"A": given[coding], "T": tree, "D": "into"}
                if kind == "create":
                    names["A"] = "made.tar"
                if kind == "extract":
                    os.mkdir("into")
                memory.clear()
                took = start(command, names, round == 0)
                heavy.update({name: m for m in memory.values()})
                if took is None:
                    fine[name] = "failed"
                elif name not in fine:
                    if kind == "create":
                        fine[name] = "" if listing("made.tar") == like[coding] else "different"
                        sizes[name] = os.path.getsize("made.tar")
                    elif kind == "extract":
                        fine[name] = "" if contents("into", tree) == original else "different"
                    else:
                        fine[name] = ""
                # The first round finds everything cold.
                if took and (round > 0 or took[0] > args.slow):
                    times.setdefault(name, []).append(took)
                if kind == "create" and os.path.exists("made.tar"):
                    os.unlink("made.tar")
                if kind == "extract":
                    subprocess.run(["rm", "-rf", "into"], check=True)
        print(f"| {task} | seconds, median | best | against btar | CPU seconds | memory, MB |" + (" size, MB |" if sizes and coding else ""))
        print("|---|---:|---:|---:|---:|---:|" + ("---:|" if sizes and coding else ""))
        base = statistics.median(t[0] for t in times["btar"]) if "btar" in times else None
        digits = 3 if max(t[0] for ts in times.values() for t in ts) >= 0.1 else 5
        for name in sorted(times, key=lambda n: statistics.median(t[0] for t in times[n])):
            middle = statistics.median(t[0] for t in times[name])
            row = dict(tree=tree, task=task, tool=name, median=middle, best=min(t[0] for t in times[name]), cpu=statistics.median(t[1] for t in times[name]),
                       memory=heavy.get(name, 0), size=sizes.get(name), result=fine[name], rounds=len(times[name]))
            results.append(row)
            note = " (result differs)" if fine[name] == "different" else ""
            print(f"| {name}{note} | {middle:.{digits}f} | {row['best']:.{digits}f} | " + (f"{middle / base:.2f}×" if base else "") + f" | {row['cpu']:.2f} | {row['memory'] / 1e6:.0f} |" + (f" {sizes[name] / 1e6:.1f} |" if sizes and coding else ""))
        for name, what in fine.items():
            if what == "failed":
                print(f"| {name} | failed |")
        print(flush=True)
    for name in given.values():
        os.unlink(name)
    os.chdir("/")
with open(args.out, "w") as f:
    json.dump(dict(cpus=os.cpu_count(), rows=results), f, indent=1)
