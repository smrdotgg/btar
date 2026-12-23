#!/usr/bin/env python3
"""Restore incremental archives: restore.py BTAR [GNU] [-s FIRST] [-n RUNS]

A tree is changed at random, over and over: files and directories are made, changed, moved, swapped,
replaced and removed. After each round an incremental archive of it is made. Restored one after the
other, by btar and by GNU tar, these have to give the tree as it was each time. Archives by GNU tar
are restored by btar too, and have to give the tree in all cases where GNU tar itself gets that."""
import os, random, shutil, stat, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

args = sys.argv[1:]
first, runs = (int(args[args.index(o) + 1]) if o in args else n for o, n in (("-s", 0), ("-n", 60)))
for o in ("-s", "-n"):
    if o in args:
        del args[args.index(o):args.index(o) + 2]
btar = os.path.abspath(args[0])
gnu = os.path.abspath(args[1] if len(args) > 1 else "/usr/bin/tar")


class Tree:
    """A directory whose contents change, and what was done to it."""

    def __init__(self, top, seed):
        self.top, self.random, self.log, self.count = top, random.Random(seed), [], 0
        os.mkdir(top)

    def all(self, want):
        """All directories (with the top), or all other files."""
        out = [self.top] if want else []
        for base, dirs, files in os.walk(self.top):
            dirs.sort()
            links = [n for n in dirs if os.path.islink(os.path.join(base, n))]
            out += [os.path.join(base, n) for n in ([n for n in dirs if n not in links] if want else sorted(files + links))]
        return out

    def name(self):
        """Where something can be: few names, so that they're used again."""
        return os.path.join(self.random.choice(self.all(True)), self.random.choice("abcdefgh"))

    def write(self, p):
        self.count += 1
        with open(p, "w") as f:
            f.write(f"{self.count}\n")

    def change(self):
        r, p = self.random, self.name()
        dirs, files = self.all(True)[1:], self.all(False)
        what = r.choices(["file", "directory", "link", "hard", "edit", "remove", "clear", "move", "swap", "turn", "shift", "mode"], [6, 7, 1, 1, 3, 2, 1, 6, 3, 1, 1, 1])[0]
        inside = lambda a, b: (b + "/").startswith(a + "/")
        there = os.path.lexists(p)
        if what == "file" and not there:
            self.write(p)
        elif what == "directory" and not there:
            os.mkdir(p)
        elif what == "link" and not there:
            os.symlink(r.choice("abcdefgh"), p)
        elif what == "hard" and not there and files:
            q = r.choice(files)
            os.link(q, p, follow_symlinks=False)
            p = (q, p)
        elif what == "edit" and files:
            p = r.choice(files)
            if os.path.islink(p):
                return
            self.write(p)
        elif what == "remove" and files:
            p = r.choice(files)
            os.unlink(p)
        elif what == "clear" and dirs:
            p = r.choice(dirs)
            shutil.rmtree(p)
        elif what == "move" and dirs + files:
            q = r.choice(dirs + files if r.random() < 0.3 else dirs or files)
            if there or inside(q, p):
                return
            os.rename(q, p)
            p = (q, p)
        elif what == "swap" and len(dirs) > 1:
            q, p = r.sample(dirs, 2)
            if inside(q, p) or inside(p, q):
                return
            for a, b in ((q, self.top + ".x"), (p, q), (self.top + ".x", p)):
                os.rename(a, b)
            p = (q, p)
        elif what == "turn" and there and not os.path.islink(p):
            # A file where a directory was, or the other way round.
            if os.path.isdir(p):
                shutil.rmtree(p)
                self.write(p)
            else:
                os.unlink(p)
                os.mkdir(p)
                self.write(p + "/a")
        elif what == "shift" and dirs:
            # What was below a directory takes its place.
            p = r.choice(dirs)
            q = p + "/" + r.choice("abcdefgh")
            if not os.path.isdir(q) or os.path.islink(q):
                return
            os.rename(p, self.top + ".x")
            os.rename(self.top + ".x/" + os.path.basename(q), p)
            os.rename(self.top + ".x", p + "/" + r.choice(["x", "y"]))
        elif what == "mode" and dirs + files:
            p = r.choice(dirs + files)
            if os.path.islink(p):
                return
            os.chmod(p, r.choice([0o700, 0o750, 0o755, 0o644]) | (0o700 if os.path.isdir(p) else 0o600))
        else:
            return
        self.log.append(what + " " + " ".join(x[len(self.top) + 1:] or "." for x in ([p] if isinstance(p, str) else p)))


def look(top):
    """All there is below a directory."""
    out, links = {}, {}
    for base, dirs, files in os.walk(top):
        for n in dirs + files + [""]:
            p = os.path.join(base, n)
            s = os.lstat(p)
            body = os.readlink(p) if stat.S_ISLNK(s.st_mode) else open(p).read() if stat.S_ISREG(s.st_mode) else ""
            out[os.path.relpath(p, top)] = [stat.filemode(s.st_mode), body, 0 if stat.S_ISLNK(s.st_mode) else int(s.st_mtime)]
            if not stat.S_ISDIR(s.st_mode):
                links.setdefault(s.st_ino, []).append(os.path.relpath(p, top))
    for names in links.values():
        for n in names:
            out[n].append(sorted(names))
    return out


def differences(want, got):
    # Hard links to files that weren't stored again are lost in an incremental archive.
    short = lambda x: x and x[:3]
    return [f"{k}: {want.get(k)} but {got.get(k)}" for k in sorted({*want, *got}) if short(want.get(k)) != short(got.get(k))]


def run(seed):
    top = tempfile.mkdtemp(prefix="btar-restore.")
    said, counts = [], [0, 0, 0]
    env = {"PATH": os.environ["PATH"], "LC_ALL": "C.UTF-8", "TZ": "UTC"}

    def tar(tool, *words):
        r = subprocess.run([tool, *words], cwd=top, env=env, capture_output=True, timeout=60)
        return r.returncode, r.stdout + r.stderr
    try:
        tree = Tree(top + "/t", seed)
        form = tree.random.choice(["gnu", "gnu", "pax"])
        # Which tool made the archives, and which one restored them.
        pairs = [(m, x) for m in ("b", "g") for x in ("g", "b")]
        tools = {"b": btar, "g": gnu}
        right = dict.fromkeys(pairs, True)
        for m, x in pairs:
            os.mkdir(f"{top}/{m}{x}")
        for level in range(tree.random.randint(3, 7)):
            tree.log.append(f"-- {level}")
            for _ in range(tree.random.choice([3, 8, 20]) if level else 30):
                tree.change()
            want = look(top + "/t")
            for m in "bg":
                status, text = tar(tools[m], "-cf", f"{m}{level}.tar", "-g", f"s{m}", "-H", form, "t")
                if status and m == "b":
                    said.append(f"{seed}: making {level}: {text.decode()}")
            for m, x in pairs:
                if not right[m, x]:
                    continue
                status, text = tar(tools[x], "-xpGf", f"{m}{level}.tar", "-C", f"{m}{x}")
                wrong = differences(want, look(f"{top}/{m}{x}/t"))
                if status or wrong:
                    right[m, x] = False
                    # GNU tar gets some of its own archives wrong.
                    if m == "g" and (x == "g" or not right["g", "g"]):
                        continue
                    said.append(f"{seed}: level {level} ({form}) made by {m}, restored by {x}: status {status} {text.decode()[:600]}\n  " + "\n  ".join(wrong[:12]) + "\n  " + "; ".join(tree.log))
        counts = [right["b", "b"], right["b", "g"], right["g", "b"], right["g", "g"]]
    finally:
        subprocess.run(["chmod", "-R", "u+rwx", top])
        shutil.rmtree(top)
    return said, counts


with ThreadPoolExecutor(6) as pool:
    results = list(pool.map(run, range(first, first + runs)))
bad = [r for r in results if r[0]]
for said, _ in bad[:8]:
    print("\n".join(said))
sums = [sum(r[1][i] for r in results) for i in range(4)]
print(f"{runs - len(bad)} of {runs} right; by btar and restored by btar {sums[0]}, by GNU tar {sums[1]}; by GNU tar and restored by btar {sums[2]}, by itself {sums[3]}")
sys.exit(bool(bad))
