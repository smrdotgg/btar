#!/usr/bin/env python3
"""Compare what btar and GNU tar say about files, all of which have a colon in their names.

usage: messages.py BTAR [GNU_TAR]

Both go through the same steps, each in a directory of its own. Lines that start with `$` are for the
shell, and the others are arguments for tar. What comes after a `<` are the lines that it gets to read."""
import concurrent.futures, os, re, shlex, shutil, subprocess, sys, tempfile

btar = os.path.abspath(sys.argv[1])
gnu = shutil.which(sys.argv[2] if len(sys.argv) > 2 else "tar")
LONG, LONGER = "n:" + "n" * 120, "n:" + "n" * 300

SETUP = f"""
echo a > a:b; mkdir d:d; echo b > d:d/f:f; ln a:b h:h; ln -s a:b s:s; mkfifo p:p; echo z > z:z
mkdir r:r; echo Signature: 8a477f597d28d172789f06886806bc55 > r:r/CACHEDIR.TAG; echo z > r:r/z
echo 1 > u:u; chmod 0 u:u; mkdir l:l; chmod 0 l:l; echo > {LONG}; ln -s {LONG} q:q; ln -s {LONGER} w:w; echo > o:o; echo > m:m; echo > y:y
"""

STEPS = {"making": f"""
-cf x.tar --exclude-caches r:r
-cf x.tar --exclude-caches-all r:r
-cf x.tar --exclude-tag=z r:r
-cf x.tar u:u
-cf x.tar l:l
-cf x.tar --ignore-failed-read u:u l:l
-cf ./x:y ./x:y a:b
-cvf x.tar --newer=2021-01-01 a:b
-cvvf x.tar --newer=2021-01-01 ./a:b
-clf x.tar a:b
-cf x.tar -C no:dir a
-cf x.tar -C d:d f:f -C ../no:p x
-cf x.tar -X no:x a:b
-cf x.tar -T no:t
-cf ./no:dir/x a:b
--force-local -cf no:dir/x a:b
-cf x.tar --format=v7 {LONG}
-cf x.tar --format=v7 q:q
-cf x.tar --format=ustar w:w
-cf x.tar --format=v7 p:p
-cf x.tar --format=ustar o:o
-cf x.tar --remove-files no:pe
-cf x.tar --index-file=no:d/i a:b
-cf x.tar --owner-map=no:m a:b
-cf x.tar --quoting-style=shell no:pe
-cf x.tar --quoting-style=literal no:pe
-cf x.tar --quoting-style=c no:pe
-cf x.tar --quoting-style=locale no:pe
-cf x.tar --no-quote-chars=: no:pe
-cvf x.tar --quote-chars=b a:b no:pe
-cvWf x.tar -C d:d f:f -C .. a:b
-cWf x.tar --mtime=2020-01-01 a:b
""", "changing": """
-cf ./all a:b d:d h:h s:s p:p
-Af ./all no:arch
-f ./all --delete no:pe
-f ./all --delete a:b
-rf ./all no:pe
-uvf ./all a:b
""", "taking": """
-cf all.tar a:b d:d h:h s:s p:p z:z
$ mkdir e:e
-xf all.tar -C e:e
-xkf all.tar -C e:e
-xf all.tar -C e:e --skip-old-files
-xvf all.tar -C e:e --keep-newer-files
-xvf all.tar -C e:e --backup=simple a:b
-xf all.tar no:member
-xf all.tar --occurrence=3 -C e:e z:z
-tf all.tar --show-omitted a:b
-xvf all.tar -C e:e --show-omitted a:b
-tf all.tar -K no:p
-xf all.tar -C no:g
$ mkdir f; chmod 555 f
-xf all.tar -C f
$ mkdir g; echo > g/d:d
-xf all.tar -C g d:d/f:f
-xkf all.tar -C g d:d
-xf all.tar -C g --unlink-first
-xf all.tar -C g --recursive-unlink
-xf all.tar -C g --to-command='exit 3' z:z
-xf all.tar -C g --one-top-level=t:t
-cf m.tar m:m
-cf y.tar --format=posix y:y
-xf m.tar -C g
-xf y.tar -C g
-xf k.tar -C g
-tvf k.tar
-xf sp.tar -C g
""", "comparing": """
-cf all.tar a:b d:d h:h s:s p:p z:z
$ mkdir e; echo b > e/a:b; echo 1 > e/d:d; echo q > e/h:h; ln -s zz e/s:s; mkfifo e/p:p; echo > e/z:z
-df all.tar -C e
$ echo cc > e/a:b; chmod 700 e/a:b
-df all.tar -C e
$ rm e/a:b e/s:s e/p:p; mkdir e/a:b e/s:s e/p:p
-df all.tar -C e
-xf all.tar -C e
$ rm e/a:b; mkdir e/a:b; echo > e/a:b/x
-xf all.tar -C e
$ mkdir g; echo > g/k:k; echo > g/7:7
-df k.tar -C g
-df all.tar -C no:g
""", "asking": """
$ mkdir t; mkdir t/d t/e; echo a > t/a; echo b > t/d/b; echo c > t/e/c; ln t/a t/h; touch -d 2020-01-01T00:00:00Z t/a t/d/b t/e/c t/d t/e t; mkdir o
-cf 0.tar --sort=name t
-cwf w.tar --sort=name t < y n yes Y  x
-tf w.tar
-cwvf w.tar --sort=name t < y n yes Y  x
-cwvf w.tar --sort=name t < y y y y y y y y
-tf w.tar
-cwf w.tar t <
-cwf w.tar t/a nope t/d < y yes n
-cwf w.tar --exclude=a --sort=name t < y n yes Y  x
-cwvf w.tar --index-file=i0 t/a < y
-cwvf w.tar --exclude-tag=a t < y y
-cwvf w.tar --exclude-tag=a t < y n
-cwvf w.tar --exclude-tag=d --sort=name t < y y y
-cwvf w.tar --exclude-tag-under=a t < y y
-cwvf w.tar --exclude-tag-all=a t < y y
$ cat i0
-xwvf 0.tar -C o < y n yes Y  x
-xwf 0.tar -C o < y n yes Y  x
-xwvf 0.tar -C o < y y y y y y y y
-xwOf 0.tar < y n yes Y  x
-xwf 0.tar -C o <
-xwf 0.tar --transform=s,t,T, -C o < y n yes Y  x
-xwf 0.tar -C o t/a < y
-twf 0.tar <
-dwf 0.tar <
-xwkf 0.tar -C o < y y y y y y y y
-tf 0.tar --index-file=i1
$ cat i1
-xvf 0.tar -C o --index-file=i2
$ cat i2
-xvf 0.tar -C o --index-file=no/x
-tf no.tar --index-file=i2
$ cat i2
-dvf 0.tar -C o --index-file=i3
$ cat i3
-xvOf 0.tar --index-file=i5 t/a
$ cat i5
--delete -vf 0.tar --index-file=i8 t/a
$ cat i8
-rvf 0.tar --index-file=i9 t/a
$ cat i9; echo more >> t/d/b; touch -d 2020-01-01T00:00:00Z t/d/b
-df 0.tar --index-file=i10
$ cat i10
-Af 0.tar w.tar --index-file=i11
$ cat i11
"""}

# Standard input, output or error may be closed or full. Nothing that's meant for them gets into the archive.
STEPS["losing"] = "$ mkdir a e; echo x > a/f; tar -cf y.tar a\n" + "\n".join(f"$ [ -e /dev/full ] || exit 0; exec 2>&1; (tar {c}); echo $?; tar -tf w.tar; true" for c in [
    f"{c} {to}" for to in (">&-", ">/dev/full") for c in (
        "-tf y.tar", "-tvf y.tar a gone", "-cvf w.tar a", "-rvf w.tar a", "-xvf y.tar -C e", "-xOvf y.tar", "-tf y.tar --index-file=i", "-cf - a", "-cvf - a", "-dvf y.tar", "-cvvf w.tar -g snap a",
        "-vf w.tar --delete a/f", "-xf y.tar -C e --to-command=cat", "--show-defaults", "--show-snapshot-field-ranges", "--version", "--help", "--usage")] + [
    "-cf w.tar /dev/null 2>&-", "-cf w.tar /dev/null 2>/dev/full", "-cvf w.tar gone a 2>&-", "-cf w.tar a --totals 2>&-", "-tf y.tar --checkpoint=1 2>/dev/full", "-tf y.tar --checkpoint=1 --checkpoint-action=totals 2>&-",
    "-xOvf y.tar 2>&-", "-tvf y.tar <&- >&- 2>&-", "-cvf w.tar a <&- >&- 2>&-", "-tf - <&-", "-cf w.tar a <&-", "-xwf y.tar <&-", "-xvf y.tar -C e <&- 2>&-"])
STEPS["losing"] += "\n$ [ -e /dev/full ] || exit 0; exec 2>&1; mkdir z; cd z; rmdir ../z; tar -cvf ../z.tar .; echo $?; tar -xf ../y.tar; echo $?"

# A question leaves the time to change something that's being read.
STEPS["changing"] = "$ mkdir -p t/d; echo 1 > t/f; echo 2 > t/d/g\n" + "\n".join(f"$ exec 2>&1; (echo y; echo y; sleep 0.2; {act}; yes | head -n 9) | (tar -cwf w.tar --sort=name t {o}; echo $?); tar -tf w.tar" for act, o in (
    ("touch t/new", ""), ("touch t/d/new", ""), ("touch t/new t/d/new", "--warning=no-file-changed"), ("touch t/new t/d/new", "--ignore-failed-read"), ("chmod 700 t", "-b1"), ("chmod 700 t", ""), ("ln t/f f; touch -d 2020-01-01T00:00:00Z t", "") if sys.platform != "darwin" else ("ln t/f f", ""), ("rm f", ""), ("touch t/d/new", "t/f"), ("rm t/d/new", "--exclude-tag=g"),
    ("mv t/f t/g", ""), ("touch t/d/h", "--remove-files; ls t")))

# Someone else may read what comes after an archive, and whoever writes it should get to the end of its last record.
STEPS["sharing"] = "$ mkdir e; head -c 30000 /dev/zero > z; touch -t 202001010000 z; tar -cf 1.tar a:b z p:p; tar -cf 2.tar -b 7 d:d; tar -cf 3.tar s:s; cat 1.tar 2.tar 3.tar > all.tar\n$ gzip < all.tar > all.gz; (tar -tzf -; echo $?; cat | cksum) < all.gz; cat all.gz | (tar -tzf -; echo $?; cat | cksum)\n" + "\n".join(
    f"$ exec 2>&1; {before}(for i in 1 2; do tar {o}; echo $?; done; cat | cksum){after}" for o in (
        "-tf -", "-xvf - -C e", "-xOf -", "-dvf -", "-tvRf -", "-tMf -", "-b7 -tf -", "-b1 -tf -", "-tf - z", "-tf - no:pe", "-tf - --occurrence=1 z", "-xf - -C e --to-command=cat", "-tf - --totals=USR1", "--test-label -f -")
    for before, after in (("cat all.tar | ", ""), ("", " < all.tar"))) + "\n" + "\n".join(
    f"$ exec 2>&1; (head -c {n} 3.tar; sleep 0.1; tail -c +{n + 1} 3.tar || echo broken) | tar {o}; echo $?" for n in (1024, 1536, 2048) for o in (
        "-tf -", "-xvf - -C e", "-xOf -", "-df -", "-tMf -", "-xMf - -C e", "-tf - no:pe", "-tf - --occurrence=1 s:s", "--test-label -f -", "-Af 1.tar /dev/stdin"))

STEPS["fakeroot"] = """$ command -v fakeroot > /dev/null || exit 0; exec 2>&1; fakeroot sh -c 'mkdir a x y; echo 1 > a/f; chown 5:6 a/f; mknod a/n c 1 3; mknod a/b b 8 1; mkfifo a/p; ln a/f a/h; ln -s f a/l; chown -h 7:8 a/l; cd a; tar --sort=name -cf ../w.tar f n b p h l; tar --numeric-owner -tvvf ../w.tar; tar -xf ../w.tar -C ../x; cd ../x; stat -c "%n %A %u:%g %t,%T" *; tar -df ../w.tar; echo $?; tar --numeric-owner -cvvf ../w.tar --sort=name n .; tar -xf ../w.tar -C ../y --owner=3 --strip=1; stat -c "%n %A %u:%g %t,%T" *; tar -g ../g -cf ../w.tar .; tar --numeric-owner -tvvf ../w.tar | sort'"""
STEPS["tape"] = "$ mkdir -p e v; exec 2>&1; TAPE=all.tar tar -cv a:b h:h; TAPE=all.tar tar -t -f- < /dev/null; ls all.tar\n" + "\n".join(f"$ exec 2>&1; TAPE={tape} tar {o}; echo $?; ls . e v" for tape in ("all.tar", "-", "nope.tar") for o in (
    "-t < /dev/null", "-xC e < all.tar", "-r p:p", "-cM -L 20 p:p | cksum", "--show-defaults | sed 's/ --rmt.*//'", "-t -f all.tar"))


def header(name, kind=b"0", size=0, link=b"", more=()):
    h = bytearray(512)
    for at, data in ((0, name), (100, b"0000644\0"), (108, b"0001750\0"), (116, b"0001750\0"), (124, b"%011o\0" % size), (136, b"%011o\0" % 0), (156, kind), (157, link), (257, b"ustar  \0"), *more):
        h[at:at + len(data)] = data
    h[148:156] = b" " * 8
    h[148:156] = b"%06o\0 " % sum(h)
    return bytes(h)


ODD = header(b"k:k", b"Q") + header(b"7:7", b"7") + header(b"../x:x") + header(b"/y:y") + header(b"a:l", b"1", link=b"/no:no") + header(b"b:l", b"1", link=b"no:no") + header(b"m:v", b"M") + bytes(1024)
SPARSE = header(b"s:p", b"S", 512, more=((386, b"%011o\0" % 1000), (398, b"%011o\0" % 100_000), (483, b"%011o\0" % 5))) + bytes(1536)


def plain(text, here):
    text = text.replace(here.encode(), b"HERE")
    text = re.sub(rb"is [\d.]+ s in the future", b"is SOME s in the future", text)
    text = re.sub(rb"[\d.]+[KMG]?iB/s", b"SPEED", text)
    return re.sub(rb"tar: \d+: Child", b"tar: PID: Child", text)


def go(tool, part):
    here = f"{work}/{part}.{'gnu' if tool == gnu else 'btar'}"
    os.mkdir(here)
    os.mkdir(f"{here}.bin")
    os.symlink(tool, f"{here}.bin/tar")
    env = {"PATH": f"{here}.bin:{os.environ['PATH']}", "LC_ALL": "C.UTF-8", "TZ": "UTC", "HOME": "/"}
    subprocess.run(["sh", "-ec", SETUP], cwd=here, env=env, check=True)
    for name, data in (("k.tar", ODD), ("sp.tar", SPARSE)):
        with open(f"{here}/{name}", "wb") as f:
            f.write(data)
    times = {"o:o": 99_999_999_999, "m:m": 2_209_000_000, "y:y": -5}
    for d, names, files in os.walk(here, topdown=False):
        for name in names + files + ["."]:
            os.utime(f"{d}/{name}", (0, times.get(name, 1_600_000_000)), follow_symlinks=False)
    said = []
    for line in STEPS[part].strip().split("\n"):
        if line.startswith("$ "):
            r = subprocess.run(["sh", "-c", line[2:]], cwd=here, env=env, check=True, capture_output=True)
            said.append((line, plain(r.stdout, here), b"", 0))
            continue
        line, _, answers = line.partition(" <")
        answers = "".join(a + "\n" for a in answers.strip().split(" ")) if answers.strip() else ""
        r = subprocess.run(["tar"] + shlex.split(line), executable=tool, cwd=here, env=env, input=answers.encode(), capture_output=True, timeout=30)
        said.append((line, plain(r.stdout, here), plain(r.stderr, here), r.returncode))
    return said


work = tempfile.mkdtemp(prefix="btar-messages.")
try:
    count = failed = 0
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        both = [(pool.submit(go, gnu, part), pool.submit(go, btar, part)) for part in STEPS]
    for want, got in both:
        for a, b in zip(want.result(), got.result()):
            count += 1
            if a != b:
                failed += 1
                print(f"tar {a[0]}")
                for what, x, y in zip(("stdout", "stderr", "exit status"), a[1:], b[1:]):
                    if x != y:
                        print(f"  {what}:\n    GNU  {x!r}\n    btar {y!r}")
    print(f"{count - failed} of {count} the same")
    sys.exit(failed > 0)
finally:
    subprocess.run(["chmod", "-R", "u+rwx", work], stderr=subprocess.DEVNULL)
    shutil.rmtree(work)
