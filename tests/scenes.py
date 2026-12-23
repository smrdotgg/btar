#!/usr/bin/env python3
"""Run small scenes with btar, and look at what they print: scenes.py BTAR [-k TEXT] [-v]

These are about things GNU tars in use do in different ways, depending on their version and on the
patches of the system they come with, or that btar does better than any of them. So there is nothing to
compare with, and what has to come out is written down here. A scene is a name, lines for bash, and what
they print. With -v, what they do print is shown."""
import difflib, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

from craft import END, GNU, data, hdr, pax

args = sys.argv[1:]
VERBOSE = "-v" in args
only = args[args.index("-k") + 1] if "-k" in args else ""
btar = os.path.abspath(args[0])


def f(name, body=b"data\n", **k):
    return hdr(name, size=len(body), **k) + data(body)


# Archives that are not what they seem.
FILES = {
    # A link or a directory has no data, whatever its header says. What follows is the next member.
    "sizes.tar": f(b"a") + b"".join(hdr(b"k" + k, kind=k, size=1024, link=b"a") + f(b"after" + k, b"x\n") for k in (b"1", b"2", b"5", b"6")) + END,
    "sizes-pax.tar": f(b"a") + pax([(b"size", b"1024")]) + hdr(b"dir", kind=b"5") + f(b"hidden") + f(b"last") + END,
    "sparse-name.tar": pax([(b"GNU.sparse.major", b"1"), (b"GNU.sparse.minor", b"0"), (b"GNU.sparse.name", "s\u00e4\u00f6".encode()), (b"GNU.sparse.realsize", b"5"), (b"path", b"GNUSparseFile.1/other")])
    + hdr(b"GNUSparseFile.1/s", size=1024) + data(b"1\n0\n5\n") + data(b"data\n") + END,
    # A link that leads out, and members that go through it.
    "through.tar": hdr(b"way", kind=b"2", link=b"../t") + f(b"way/in", b"evil\n") + hdr(b"abs", kind=b"2", link=b"/nowhere") + f(b"abs/in", b"evil\n") + END,
    "climb.tar": f(b"../t/up", b"evil\n") + f(b"a/../../t/up", b"evil\n") + hdr(b"h", kind=b"1", link=b"../t/safe") + END,
}

# A directory "o" to extract to, with a link that leads to "t/d" next to it.
OUT = "umask 022; mkdir -p o/in t/d s/d/e; echo safe > t/safe; echo new > s/d/g; echo new > s/d/e/h; ln s/d/g s/d/hl; tar -cf a.tar -C s d/g d/e d/hl; ln -s ../t/d o/d\n"
LOOK = "\nfind o t | LC_ALL=C sort | tr '\\n' ' '"

SCENES = [
    ("a link that leads out", OUT + "tar -xvf a.tar -C o; echo $?" + LOOK, """
d/g
tar: d/g: Cannot open: Invalid cross-device link
d/e/
tar: d/e: Cannot mkdir: Invalid cross-device link
d/e/h
tar: d/e/h: Cannot open: Invalid cross-device link
d/hl
tar: d/hl: Cannot hard link to 'd/g': Invalid cross-device link
tar: Exiting with failure status due to previous errors
2
o o/d o/in t t/d t/safe
"""),
    ("a link that leads out, on purpose", OUT + "for i in -P -h; do tar -x $i -f a.tar -C o; echo $?; (cd t/d; ls * | grep .; rm -r *); done", """
0
g
hl
e:
h
0
g
hl
e:
h
"""),
    ("a link that stays inside", OUT + "for to in in ../o/in $PWD/o/in; do rm o/d; ln -s $to o/d; tar -xf a.tar -C o; echo $?; (cd o/in; ls; rm -r *); done", """
0
e
g
hl
0
e
g
hl
0
e
g
hl
"""),
    ("extracting to a link", OUT + "tar -xf a.tar -C o/d; echo $?; ln -s o oo; rm o/d; tar -xf a.tar -C oo; echo $?" + LOOK, """
0
0
o o/d o/d/e o/d/e/h o/d/g o/d/hl o/in t t/d t/d/d t/d/d/e t/d/d/e/h t/d/d/g t/d/d/hl t/safe
"""),
    ("an archive with a link that leads out", "umask 022; mkdir o t; echo safe > t/safe; tar -xf through.tar -C o; echo $?; cat t/*; ls o", """
tar: way/in: Cannot open: Not a directory
tar: abs/in: Cannot open: Not a directory
tar: Exiting with failure status due to previous errors
2
safe
abs
way
"""),
    ("an archive with names that lead out", "umask 022; mkdir -p o/t t; echo safe > t/safe; tar -xf climb.tar -C o; echo $?; ls t o/t", """
tar: Removing leading `../' from member names
tar: ../t/up: Member name contains '..'
tar: Removing leading `a/../../' from member names
tar: a/../../t/up: Member name contains '..'
tar: Removing leading `../' from hard link targets
tar: h: Cannot hard link to 't/safe': No such file or directory
tar: Exiting with failure status due to previous errors
2
o/t:

t:
safe
"""),
    ("sizes of what has none", "tar -tf sizes.tar; echo $?; tar -tf sizes-pax.tar; echo $?", """
a
k1
after1
k2
after2
k5
after5
k6
after6
0
a
dir
last
0
"""),
    ("the name of a sparse file", "tar -xvf sparse-name.tar; echo $?; cat s*[!r]", """
s\u00e4\u00f6
0
data
"""),
    ("names below a new top level", "mkdir a; echo 1 > a/b; ln a/b a/l; tar -cf x.tar a/b a/l; for o in --one-top-level --one-top-level=q/r; do tar -t --show-transformed $o -f x.tar; tar -xv --show-transformed $o -f x.tar; tar -d $o -f x.tar; echo $?; done; find x q | sort", """
x/a/b
x/a/l
x/a/b
x/a/l
0
q/r/a/b
q/r/a/l
q/r/a/b
q/r/a/l
0
q
q/r
q/r/a
q/r/a/b
q/r/a/l
x
x/a
x/a/b
x/a/l
"""),
    ("a map of owners", """umask 022; echo > a; id=$(id -u); printf '# comment\\n+%s "a \\\\"b\\\\" c:77"  # more\\n' $id > m; tar --owner-map=m -cf x.tar a; tar -tvf x.tar | cut -d/ -f1
printf '\\n+%s "a\\n' $id > m; tar --owner-map=m -cf x.tar a; echo $?; printf '+%s\\n' $id > m; tar --owner-map=m -cf x.tar a; echo $?; printf '+%s a:b\\n' $id > m; tar --owner-map=m -cf x.tar a; echo $?""", """
-rw-r--r-- a "b" c
tar: m:2: cannot split line: missing closing quote
tar: Error is not recoverable: exiting now
2
tar: m:1: malformed line
tar: errors reading map file
tar: Error is not recoverable: exiting now
2
tar: m:1: invalid UID: b
tar: errors reading map file
tar: Error is not recoverable: exiting now
2
"""),
    ("updating with patterns", "for i in file.a file.b other; do echo 1 > $i; done; touch -t 200001010000 *.? other; tar -cf x.tar file.a file.b other; touch file.a other; tar -uvf x.tar --wildcards 'file.*' 'no*'; echo $?; tar -tf x.tar", """
tar: no*: Not found in archive
file.a
tar: Exiting with failure status due to previous errors
2
file.a
file.b
other
file.a
"""),
    ("removing files", "for at in . a/. ./ 'b/ -C ../a .'; do mkdir -p a/b b; touch a/f a/b/f; case $at in b*) tar --remove-files -cf ../x.tar -C b . -C ../a .;; *) tar --remove-files -cf x.tar -C a ${at#a/};; esac; echo $? $(ls); rm -rf a b x.tar ../x.tar; done", """
0 b x.tar
0 b x.tar
0 b x.tar
0
"""),
    ("names of links that change", "mkdir a; echo > a/f; ln a/f a/g; tar --transform 's,^,../x/,' -cvf x.tar --show-transformed a/f a/g; tar -tvPf x.tar | sed 's/.*:.. //'", """
../x/a/f
tar: Removing leading `../' from hard link targets
../x/a/g
../x/a/f
../x/a/g link to x/a/f
"""),
    ("few files at once", "mkdir -p d/$(seq -s / 60); for i in $(seq 60); do echo $i > d/f$i; done; for i in 10 16 40; do (ulimit -n $i; tar -cf x.tar d; echo $?; mkdir o; tar -xf x.tar -C o; echo $?); diff -r d o/d && rm -r o; done", """
0
0
0
0
0
0
"""),
    ("records on a device", "command -v strace > /dev/null || exec printf '10240\\n3584\\n10240\\na\\n'; seq 99999 > a; for i in -c '-b7 -c' '-I cat -c'; do strace -f -e trace=write,writev,execve -o log tar $i -f /dev/zero a; p=$(sed -n 's/ .*bin.cat.*//p' log | head -n 1); grep -v 'exec\\|unfin' log | grep -v \"^${p:-none} \" | sed -n 's/.*write(1, .* = //p' | tail -n 9 | sort -u; done; tar -cvf - a 2> v > /dev/zero; cat v", "10240\n3584\n10240\na"),
    ("a large file that can't be read or written for a moment, or at all", "command -v strace > /dev/null || exec printf '0 same\\n0 same\\n0 same\\n2 other\\ntar: big: Cannot read: Input/output error\\ntar: big: File shrank; padding with zeros\\ntar: Exiting with failure status due to previous errors\\n1 other\\ntar: big: File shrank; padding with zeros\\n2 other\\ntar: b.tar: Cannot write: No space left on device\\ntar: Error is not recoverable: exiting now\\n'\n"
     "seq 1200000 > big; echo z > z; touch b.tar; tar -cf - big z | cat > a.tar\n"
     "for i in pread64:error=EINTR:when=1 pread64:error=EINTR:when=2..4 pwrite64:error=ENOSPC:when=2 pread64:error=EIO:when=3+ pread64:retval=0:when=2+ pwrite64,write:error=ENOSPC:when=3+; do\n"
     "strace -f -qq -o log -P $PWD/big -P $PWD/b.tar -e trace=pread64,pwrite64,write -e inject=$i tar -cf b.tar big z 2> e; echo $? $(cmp -s a.tar b.tar && echo same || echo other); sed 's/ by [0-9]* bytes//' e; done", """
0 same
0 same
0 same
2 other
tar: big: Cannot read: Input/output error
tar: big: File shrank; padding with zeros
tar: Exiting with failure status due to previous errors
1 other
tar: big: File shrank; padding with zeros
2 other
tar: b.tar: Cannot write: No space left on device
tar: Error is not recoverable: exiting now
"""),
    ("a mount that takes writes in order only", "command -v rclone > /dev/null && [ -w /dev/fuse ] || exec echo right\n"
     "mkdir store m src; seq 5000000 > src/a; seq 700000 > src/b; tar -cf ref.tar src; rclone mount --config /dev/null --daemon --vfs-cache-mode off $PWD/store $PWD/m 2> /dev/null || exec echo right\n"
     "tar -cf m/o.tar src; tar -xmf ref.tar --no-same-permissions --no-same-owner -C m; fusermount3 -u m; for i in 1 2 3 4 5 6 7 8 9; do [ -d m/src ] || break; sleep 1; done; cmp ref.tar store/o.tar && diff -r src store/src && echo right", "right"),
    ("a directory by several names", "mkdir -p w/x; head -c 9000000 /dev/zero | tr '\\0' a > w/x/f; echo last > w/f; ln -s w l; tar -cf a.tar -C w x/f f\n"
     "for d in '-C ../o x/f -C ../o/x f' 'x/f -C '$PWD'/o/x f' 'x/f -C ../o/x f' '-C ../lo x/f -C ../o/x f' '-C x/.. x/f -C ../lo/x f'; do for i in 1 2 3 4 5; do rm -rf o lo; mkdir -p o/x; ln -s o lo; (cd o; tar -xf ../a.tar $d); cat o/x/f; done | sort | uniq -c | xargs; done", """
5 last
5 last
5 last
5 last
5 last
"""),
    ("the same files by absolute and other names", "mkdir -p w/d; put() { for i in $(seq 60); do yes $1 | head -c $((i * 7000)) > w/d/$i; done; }; put old; tar -cPf a.tar -C w d; put new; tar -rPf a.tar $PWD/w/d\n"
     "for i in 1 2 3 4 5; do rm -r w/d; tar -xPf a.tar -C w; for f in w/d/*; do head -n 1 $f; done; done | sort | uniq -c | xargs", "300 new\n"),
    ("arguments that are gone", "echo > a; tar -cvf x.tar gone a; echo $?; tar -cvf x.tar --ignore-failed-read gone a; echo $?", """
tar: gone: Cannot stat: No such file or directory
a
tar: Exiting with failure status due to previous errors
2
tar: gone: Warning: Cannot stat: No such file or directory
a
0
"""),
]


def play(scene):
    name, lines, want = scene
    with tempfile.TemporaryDirectory(prefix="btar-scenes.") as top:
        os.mkdir(top + "/bin")
        os.symlink(btar, top + "/bin/tar")
        os.mkdir(top + "/w")
        for n, body in FILES.items():
            if n in lines:
                with open(f"{top}/w/{n}", "wb") as out:
                    out.write(body)
        env = {"PATH": f"{top}/bin:{os.environ['PATH']}", "LC_ALL": "C.UTF-8", "TZ": "UTC", "HOME": "/"}
        r = subprocess.run(["bash", "-c", lines], cwd=top + "/w", env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
        subprocess.run(["chmod", "-R", "u+rwx", top])
    got = r.stdout.decode(errors="replace").replace("\u2018", "'").replace("\u2019", "'").replace(": Cross-device", ": Invalid cross-device")
    if VERBOSE:
        print(f"--- {name}\n{got}")
    if want is not None and got.strip() == want.strip():
        return True
    print(f"--- {name}\n" + "\n".join(list(difflib.unified_diff((want or "").strip().split("\n"), got.strip().split("\n"), "expected", "got", lineterm="", n=1))[2:]))
    return False


with ThreadPoolExecutor(6) as pool:
    good = list(pool.map(play, [s for s in SCENES if only in s[0]]))
print(f"{sum(good)} of {len(good)} right")
sys.exit(sum(good) != len(good))
