"""Trees of files to make archives of."""
import os, random, socket, sys, time

random.seed(5)


def write(path, data=b"", mtime=None):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def settle(top):
    """Give everything a time that reading it won't change."""
    now = time.time_ns()
    n = 0
    for base, dirs, files in os.walk(top, topdown=False):
        for name in files + dirs:
            n += 1
            mtime = 1_600_000_000_000_000_000 + n * 3_333_333_333_337
            if n % 5 == 0:
                mtime -= mtime % 1_000_000_000
            os.utime(os.path.join(base, name), ns=(now, mtime), follow_symlinks=False)
    os.utime(top, ns=(now, 1_600_000_000_000_000_000))


def make_mixed(t):
    os.mkdir(t)
    for size in (0, 1, 511, 512, 513, 10240, 262143, 262144, 262145, 300000, 700000):
        write(f"{t}/size/{size}", random.randbytes(size))
    for n in (98, 99, 100, 101, 102, 154, 155, 156, 157, 200, 254, 255):
        write(f"{t}/names/{'n' * n}", b"x")
        os.symlink("t" * n, f"{t}/names/link{n}")
        if n < 200:
            os.makedirs(f"{t}/names/{'d' * n}/{'e' * (n - 40)}")
            write(f"{t}/names/{'d' * n}/{'e' * (n - 40)}/f", b"deep")
    for name in ("tab\there", "new\nline", "quo'te", 'dou"ble', "back\\slash", "sp ace", "caf\u00e9", "\u65e5\u672c", "col:on", "*", "?", "[a]", "-dash", "~", "#", "$HOME"):
        write(f"{t}/odd/{name}", name.encode())
    if sys.platform != "darwin":
        write(f"{t}/odd/" + os.fsdecode(b"bad\xff\xfe"), b"not text")
    write(f"{t}/links/a", b"first")
    for name in ("b", "c", "sub/d"):
        os.makedirs(os.path.dirname(f"{t}/links/{name}"), exist_ok=True)
        os.link(f"{t}/links/a", f"{t}/links/{name}")
    write(f"{t}/links/big1", random.randbytes(900_000))
    os.link(f"{t}/links/big1", f"{t}/links/big2")
    os.symlink("a", f"{t}/links/soft")
    os.link(f"{t}/links/soft", f"{t}/links/soft2", follow_symlinks=False)
    os.symlink("nowhere", f"{t}/links/dangling")
    os.symlink("sub", f"{t}/links/todir")
    os.makedirs(f"{t}/special")
    os.mkfifo(f"{t}/special/fifo")
    s = socket.socket(socket.AF_UNIX)
    here = os.getcwd()
    os.chdir(f"{t}/special")
    s.bind("sock")
    os.chdir(here)
    for mode in (0o000, 0o400, 0o644, 0o755, 0o4755, 0o2755, 0o1777, 0o7777, 0o111):
        write(f"{t}/modes/{mode:o}", b"m")
        os.chmod(f"{t}/modes/{mode:o}", mode)
        os.makedirs(f"{t}/modes/d{mode | 0o500:o}", exist_ok=True)
        os.chmod(f"{t}/modes/d{mode | 0o500:o}", mode | 0o500)
    settle(t)


def make_many(t):
    os.mkdir(t)
    for i in range(60):
        d = t + "".join(f"/{random.randrange(4)}" for _ in range(random.randrange(5)))
        for j in range(random.randrange(40)):
            write(f"{d}/f{i}-{j}", random.randbytes(random.choice((0, 10, 1000, 5000, 20000))))
    for i in range(3000):
        write(f"{t}/flat/{i:x}", b"%d" % i)
    settle(t)


def make_tags(t):
    os.mkdir(t)
    for name in ("cache/x", "cache/sub/y", "tagged/x", "tagged/sub/y", "plain/x", "plain/TAG/z"):
        write(f"{t}/{name}", b"1")
    write(f"{t}/cache/CACHEDIR.TAG", b"Signature: 8a477f597d28d172789f06886806bc55\n# comment\n")
    write(f"{t}/plain/CACHEDIR.TAG", b"Signature: nope")
    write(f"{t}/tagged/TAG")
    # Tags that are links only count with -h.
    for tag, to in (("TAG", "tagged"), ("CACHEDIR.TAG", "cache")):
        write(f"{t}/linked{to}/x", b"1")
        os.symlink(f"../{to}/{tag}", f"{t}/linked{to}/{tag}")
    for name in ("#a#/d/f", "#a#/#b#", ".#c/f", "d~/f", ".git/w/f"):
        write(f"{t}/kept/{name}", b"b")
    settle(t)


def make_times(t):
    os.mkdir(t)
    for i, ns in enumerate((0, 1, -1, -1_000_000_000, -1_500_000_000, 1_500_000_000, 10, 100_000_000, 8_589_934_591_000_000_000, 8_589_934_592_000_000_000, 9_000_000_000_123_000_000, 1_234_567_890_120_000_000)):
        write(f"{t}/{i}", b"t")
        os.utime(f"{t}/{i}", ns=(time.time_ns(), ns))


def make_sparse(t):
    """Files with holes. They are in no other tree because some are too big to be stored in full."""
    def make(name, size, *parts):
        os.makedirs(os.path.dirname(f"{t}/{name}"), exist_ok=True)
        with open(f"{t}/{name}", "wb") as f:
            for at, length in parts:
                f.seek(at)
                f.write(random.randbytes(length))
            f.truncate(size)
    make("all", 1 << 20)
    make("start", 1 << 20, (0, 100))
    make("end", 300_000, (262_144, 37_856))
    make("mid", 1 << 20, (0, 5000), (600_000, 3000))
    make("tiny", 5000, (4500, 3))
    make("four", 1 << 20, *((i << 16, 4096) for i in range(4)))
    make("five", 1 << 20, *((i << 16, 4096) for i in range(4)), ((1 << 20) - 10, 10))
    make("many", 8 << 20, *((i << 16, 1000) for i in range(100)))
    make("large", 30 << 20, (0, 300_000), (10 << 20, 3 << 20), (20 << 20, 1_000_001))
    if sys.platform != "darwin":
        # There, GNU tar reads all of it.
        make("vast", 20 << 30, (12345, 1), (9 << 30, 5000))
    make("full", 100_000, (0, 100_000))
    make("empty", 0)
    make("caf\u00e9", 100_000, (50_000, 10))
    make("/".join(("n" * 60, "m" * 60, "f")), 100_000, (50_000, 10))
    for name in ("mid", "large"):
        os.link(f"{t}/{name}", f"{t}/{name}2")
    write(f"{t}/zeros", bytes(100_000))
    write(f"{t}/runs", b"a" * 700 + bytes(5000) + b"b" * 9000 + bytes(1024) + b"c")
    settle(t)


def make_ignored(t):
    """Directories with ignore files of all kinds, and names for them to match."""
    names = ("a", "b", "a.o", "b.o", "ab", "sub", "#h", "!a", "sp ace", "x\\y", ".hid", "A", "lib", "aa")
    word = lambda: random.choice(names + ("*", "*.o", "?", "[ab]", "a*", "*b", "s*", ".*", "[!a]*", "b.?", "\\#h", "\\!a", "sub/a", "d1/*", "*/a", "/a", "sub/", "**", "[", "a\\"))
    regular = lambda: random.choice(("a", "^a$", "(a|b)$", "\\.o$", "[ab]", ".*\\.o", "b*", "^s.b", "sub/[ab]$", "(", "*a", "^x\\\\y$", "a{2}", "^[.]", "[A-Z]", "#h", "^ignored/.*/(a)$"))
    lines = {
        "I": lambda: random.choice(("", " ", "\t", "")) + word() + random.choice(("", "", " ", "\r")),
        ".gitignore": lambda: random.choice(("", "", "!", "# ")) + word(),
        ".cvsignore": lambda: " ".join(word() for _ in range(random.randrange(4))),
        ".bzrignore": lambda: random.choice(("", "", "!", "!!", "#", " ")) + random.choice((word, lambda: "RE:" + regular()))(),
        ".hgignore": lambda: random.choice((word, regular, regular, lambda: random.choice(("syntax: glob", "syntax: regexp", "syntax:glob", "syntax: odd", "# no"))))(),
    }
    def fill(d, depth):
        for name in random.sample(names, random.randrange(3, len(names))):
            write(f"{d}/{name}", b"")
        for name, line in lines.items():
            if random.random() < (0.15 if depth else 1):
                write(f"{d}/{name}", "\n".join(line() for _ in range(random.randrange(1, 4))).encode() + random.choice((b"", b"\n")))
        for i in range(4) if depth < 4 else ():
            fill(f"{d}/{random.choice(('d', 'lib', 'sub.'))}{i}", depth + 1)
    fill(t, 0)
    for name in lines:
        # Or little would be left.
        write(f"{t}/{name}", b"aa\n")
    settle(t)


def make_unignored(t):
    """Ignore files that aren't files, or can't be read."""
    for name in ("directory/I/x", "dangling/a", "loop/a", "link/a", "nul/a", "locked/a", "plain/a", "plain/b"):
        write(f"{t}/{name}", b"")
    os.symlink("nowhere", f"{t}/dangling/I")
    os.symlink("I", f"{t}/loop/I")
    os.symlink("../plain/I", f"{t}/link/I")
    write(f"{t}/plain/I", b"a\n")
    write(f"{t}/nul/I", b"a\0b\nb\n")
    write(f"{t}/locked/I", b"a\n")
    os.chmod(f"{t}/locked/I", 0)
    settle(t)


TREES = {"mixed": make_mixed, "many": make_many, "tags": make_tags, "times": make_times, "ignored": make_ignored, "unignored": make_unignored}
