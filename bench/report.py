#!/usr/bin/env python3
"""Write a Bench run's numbers into README.md and bench/results.md: report.py RUN

RUN is the id of a finished run of the Bench workflow with all trees and tasks. Its results are
downloaded with `gh`. In the README, only the text between the two `benchmarks` marks changes."""
import glob, json, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = "smrdotgg/btar"
TREES = {"kernel": "Linux 6.12", "node": "`node_modules`", "big": "Four large files", "small": "`lodash`"}
TASKS = {"create": "`-cf`", "extract": "`-xf`", "list": "`-tf`", "create-gz": "`-czf`", "extract-gz": "`-xzf`", "create-zst": "`--zstd -cf`", "extract-zst": "`--zstd -xf`", "list-zst": "`--zstd -tf`"}


def load(folder):
    """The run's tables as text, and its rows, by tree and architecture."""
    out = {}
    for path in sorted(glob.glob(f"{folder}/*/result.md")):
        text = open(path).read().strip()
        tree, arch, cpu = re.match(r"### (\w+) on (\w+), (.*)", text).groups()
        rows = json.load(open(os.path.dirname(path) + "/bench.json"))["rows"]
        files, size = re.search(r"([\d,]+) files, ([\d,]+) MB", text).groups()
        out[tree, arch] = dict(text=text, cpu=cpu, rows=rows, files=files, size=size)
    return out


def cell(row, ours, least):
    """A time, in bold if it's the least of its line, all of which has the unit that suits btar's time."""
    if not row:
        return ""
    ms = row["median"] * 1000
    time = f"{row['median']:.2f}" if ours >= 0.1 else f"{ms:.0f} ms" if ours >= 0.02 else f"{ms:.1f} ms"
    return (f"**{time}**" if row["median"] == least else time) + (f" ({row['median'] / ours:.1f}×)" if row["tool"] != "btar" else "")


def table(run):
    """A line for each task: btar, GNU tar with the best help it can get, bsdtar, and the best of the others."""
    lines = ["|  | btar | GNU tar | bsdtar | Best of the others |", "|---|---:|---:|---:|---:|"]
    for task, name in TASKS.items():
        # btar's own releases are timed too, but this is about others.
        rows = {r["tool"]: r for r in run["rows"] if r["task"] == task and not re.match(r"v\d", r["tool"])}
        if "btar" not in rows:
            continue
        btar = rows.pop("btar")
        gnu = min((r for t, r in rows.items() if t.startswith("GNU tar")), key=lambda r: r["median"], default=None)
        others = [r for t, r in rows.items() if not t.startswith("GNU tar") and t != "bsdtar" and r["result"] == ""]
        best = min(others, key=lambda r: r["median"], default=None)
        shown = [btar, gnu, rows.get("bsdtar"), best]
        least = min(r["median"] for r in shown if r)
        lines.append(f"| {name} | " + " | ".join(cell(r, btar["median"], least) for r in shown) + (f", {best['tool']}" if best else "") + " |")
    return "\n".join(lines)


def ahead(runs):
    """Say which of the tools that are left out took less time than btar, and where."""
    found = []
    for tree, name in TREES.items():
        for arch, kind in (("x86_64", "x86-64"), ("aarch64", "ARM64")):
            for task, what in TASKS.items():
                rows = {r["tool"]: r for r in runs[tree, arch]["rows"] if r["task"] == task}
                for tool, r in rows.items():
                    if r["result"] and not re.match(r"v\d", tool) and r["median"] < rows["btar"]["median"]:
                        found.append(f"{tool} with {what} ({name}, {kind}: {r['median']:.3g} s, btar {rows['btar']['median']:.3g} s)")
    return "Of those, these took less time than btar: " + ", ".join(found) + "." if found else "None of those took less time than btar."


run = sys.argv[1]
with tempfile.TemporaryDirectory() as d:
    subprocess.run(["gh", "run", "download", run, "-R", REPO, "-D", d], check=True)
    runs = load(d)
about = json.loads(subprocess.run(["gh", "run", "view", run, "-R", REPO, "--json", "headSha,createdAt,url"], capture_output=True, check=True).stdout)
x86, arm = (next(r["cpu"] for (_, a), r in runs.items() if a == arch) for arch in ("x86_64", "aarch64"))
parts = [f"Seconds if there's no unit, the median of several runs, on GitHub's runners with 4 CPUs. In brackets: how many times as long as btar it takes.\n"]
for tree, name in TREES.items():
    for arch, kind in (("x86_64", "x86-64"), ("aarch64", "ARM64")):
        r = runs[tree, arch]
        parts.append(f"**{name}** ({r['files']} files, {r['size']} MB), {kind}\n\n{table(r)}\n")
parts.append(f"GNU tar has the help of `pigz` or `zstd -T0` wherever that's faster. Others count if what they make is right: tools whose archives or trees differ from the original are left out here. {ahead(runs)} The CPUs were {x86} (x86-64) and {arm} (ARM64).")
readme = open(f"{HERE}/../README.md").read()
start, end = "<!-- benchmarks: written by bench/report.py -->\n", "<!-- end of benchmarks -->"
i, j = readme.index(start) + len(start), readme.index(end)
open(f"{HERE}/../README.md", "w").write(readme[:i] + "\n".join(parts) + "\n" + readme[j:])
head = f"""# Benchmark results

From [run {run}]({about['url']}) of the Bench workflow on {about['createdAt'][:10]}, at commit {about['headSha'][:7]}.

Tools take turns within each round. What they write stays in memory meanwhile, so that this times
programs and not disks. "result differs" means that an archive lists differently from GNU tar's, or that
an extracted tree isn't the same as the original in names, modes, times, links and contents.
"""
with open(f"{HERE}/results.md", "w") as f:
    f.write(head + "\n" + "\n\n".join(re.sub(r"^### (\w+) on", r"## \1 on", runs[k]["text"]) for k in sorted(runs)) + "\n")
