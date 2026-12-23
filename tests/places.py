#!/usr/bin/env python3
"""Compare how btar and GNU tar put together where files are: places.py BTAR [GNU_TAR]

Names in archives may be absolute, and count from the directory given with --directory otherwise. Both
programs do the same things in the same directory, one after the other, and what they print and what
they leave behind has to be the same."""
import difflib, os, subprocess, sys, tempfile

btar = os.path.abspath(sys.argv[1])
gnu = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else "/usr/bin/tar"

# A command for tar and what comes before it on each line. "A" is the absolute name of "s".
LINES = r"""
tar -cPf a.tar -C s/d f A/d/h g A/d/sub A/d/y
tar -tvPf a.tar --exclude=y
tar -dPf a.tar -C s/d
tar -df a.tar -C s/d
tar -xPf a.tar -C s/d
tar -xf a.tar -C s/d
tar -xPUf a.tar -C s/d
tar -xPkf a.tar -C s/d
tar -xPf a.tar --overwrite -C s/d
tar -xPhf a.tar -C s/d
tar -cPWf b.tar -C s/d f A/d/h g
tar -cPf b.tar -C s/d A/d/h f g; tar -tPvf b.tar; rm -r s/d/h s/d/f; tar -xPf b.tar -C s/d
tar -xf a.tar -C o --one-top-level=t
tar -xf a.tar -C o --one-top-level=A/../o/i/t
tar -df a.tar -C o --one-top-level=A/d
tar -xPf a.tar -C o --strip-components=1
tar -xPf a.tar -C o --transform s,^A,A/../o/i,
tar -xPf a.tar -C o --transform s,^,A/../o/i/,RSH
tar -xPf a.tar -C o --transform s,^,A/../o/i/,
tar -xPf a.tar -C o A/d/sub f
tar -xPf a.tar -C o A/d/h -C i f
tar -xPf a.tar -C o -C i A/d/h f
tar -xPf a.tar -C none A/d/h
tar -xPOf a.tar -C o
tar -xPf a.tar -C o --to-command=cat
tar -xPvf a.tar -C o --keep-newer-files
tar -cPf c.tar -g one -C s A/d; mv s/d/sub s/d/other; echo new > s/d/new; tar -cPf d.tar -g one -C s A/d; mv s/d/other s/d/sub; rm s/d/new; tar -xPf c.tar -g /dev/null -C o; tar -xPvf d.tar -g /dev/null -C o
echo newer > s/d/g; tar -uvPf a.tar -C s/d A/d/f g
tar --delete -Pf a.tar A/d/h; tar -tPf a.tar
"""


def tree(at):
    """What there is in the directories, a line each."""
    out = []
    for top in ("s", "o"):
        for path, dirs, files in sorted(os.walk(f"{at}/{top}")):
            for name in sorted([*dirs, *files]):
                st = os.lstat(f"{path}/{name}")
                link = os.readlink(f"{path}/{name}") if os.path.islink(f"{path}/{name}") else ""
                time = "now" if st.st_mtime > 2000 else int(st.st_mtime)
                size = "" if os.path.isdir(f"{path}/{name}") else f"{st.st_size} bytes, {st.st_nlink} links"
                out.append(f"{path}/{name} {st.st_mode:o} {time} {size} {link}\n")
    return out


def play(program):
    """What comes of all lines."""
    out = []
    with tempfile.TemporaryDirectory(prefix="btar-places.") as top:
        at = "/tmp/btar-places." + str(os.getpid())
        os.symlink(top, at)
        try:
            os.mkdir(top + "/bin")
            os.symlink(program, top + "/bin/tar")
            env = {"PATH": f"{top}/bin:{os.environ['PATH']}", "LC_ALL": "C", "TZ": "UTC", "HOME": "/"}
            run = lambda line: subprocess.run(["bash", "-c", "umask 022; " + line], cwd=at, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
            new = "rm -rf s o; mkdir -p s/d/sub o/i; cd s/d; echo one > f; echo two > g; ln f h; ln -s f y; echo three > sub/z; touch -h -t 197001010016.40 * sub/z .; "
            for line in LINES.strip().split("\n"):
                assert run(new).returncode == 0
                r = run(line.replace("A", at + "/s"))
                out += [f"--- {line}\n", *r.stdout.decode(errors="replace").splitlines(True), f"= {r.returncode}\n", *tree(at)]
        finally:
            os.unlink(at)
    return [l.replace(at, "TOP").replace(program, "tar") for l in out]


if __name__ == "__main__":
    a, b = play(gnu), play(btar)
    lines = len(LINES.strip().split("\n"))
    diff = list(difflib.unified_diff(a, b, "GNU tar", "btar", n=6))
    print("".join(diff[:80]), end="")
    print(f"{lines} lines, everything the same" if not diff else f"{lines} lines, with differences")
    sys.exit(bool(diff))
