"""Archives put together by hand, many of them odd or damaged."""
import io, random, re, tarfile


def hdr(name=b"f", mode=b"0000644\0", uid=b"0001751\0", gid=b"0001751\0", size=0, mtime=b"07000000000\0", kind=b"0", link=b"", magic=b"ustar\x0000",
        uname=b"daemon", gname=b"daemon", maj=b"", minr=b"", prefix=b"", tail=(), sizef=None, checksum=None):
    h = bytearray(512)
    for at, field in ((0, name[:100]), (100, mode), (108, uid), (116, gid), (124, sizef if sizef is not None else b"%011o\0" % size), (136, mtime), (156, kind),
                      (157, link), (257, magic), (265, uname), (297, gname), (329, maj), (337, minr), (345, prefix)) + tuple(tail) + ((148, b" " * 8),):
        h[at:at + len(field)] = field
    h[148:156] = checksum if checksum is not None else b"%06o\0 " % sum(h)
    return bytes(h)


# What a number may look like. Not all of them are any use.
NUMBERS = [
    b" " * 8, b"       \0", bytes(8), b" 17\0    ", b"17 \0    ", b"17x\0    ", b"17 x    ", b"x\0      ", b" x\0     ", b"18\0     ", b"0000017x", b"00000017", b"  17    ", b"17\t\0    ",
    b"-1\0     ", b"+B\0     ", b"+B x    ", b"+B?     ", b"\x80\0\0\0\0\0\0\x05", b"\xff\xff\xff\xff\xff\xff\xff\xfe", b"\xc0\0\0\0\0\0\0\5", b"\x80\0\0\7\0\0\0\0", b"\x80\0\0\0\xc0\0\0\0",
    b"77777777", b"\t17\0    ", b"9\0      ", b"17\0x    ", b"\n\n\n\0    ", b" \0      ",
]


def data(b):
    return b + bytes(-len(b) % 512)


def pax(records, kind=b"x", name=b"PaxHeaders/f"):
    text = b""
    for k, v in records:
        n = len(k) + len(v) + 3
        size = n + 1
        while len(str(size)) + n != size:
            size = len(str(size)) + n
        text += b"%d %s=%s\n" % (size, k, v)
    return raw(text, kind, name)


def raw(text, kind=b"x", name=b"PaxHeaders/f"):
    return hdr(name, size=len(text), kind=kind) + data(text)


def settled(archive):
    """An archive without what depends on the process that made it."""
    out = bytearray(archive)
    for m in re.finditer(rb"GNUSparseFile\.(\d+)", archive):
        out[m.start(1):m.end(1)] = b"P" * len(m[1])
        block = m.start() // 512 * 512
        if archive[block + 257:block + 262] == b"ustar":
            out[block + 148:block + 156] = bytes(8)
    for m in re.finditer(rb"GlobalHead\.", archive):
        block = m.start() // 512 * 512
        out[block + 136:block + 156] = bytes(20)
    return bytes(out)


END = bytes(1024)
GNU = b"ustar  \0"
F = hdr(b"f", size=3) + data(b"hi\n")
G = hdr(b"g", size=2) + data(b"g\n")
CRAFTED = {
    "empty": b"", "zeros": bytes(10240), "one": bytes(512), "short": b"x" * 100, "text": b"This is no archive.\n" * 200, "short2": F + G[:100], "short3": F[:512] + b"hi",
    "unknown": hdr(b"u", kind=b"Z", size=2) + data(b"z\n") + F + END,
    "contiguous": hdr(b"c", kind=b"7", size=2) + data(b"z\n") + F + END,
    "globals": pax([(b"uname", b"glo"), (b"mtime", b"5")], b"g") + F + pax([(b"gname", b"grp")], b"g") + F + pax([(b"comment", b"x")], b"g") + pax([(b"gid", b"7")]) + F + END,
    "keyword": pax([(b"foo", b"1"), (b"path", b"longer"), (b"mtime", b"5.25"), (b"size", b"3"), (b"uid", b"77"), (b"uname", b"zed")]) + F + G + END,
    "badkeyword": pax([(b"mtime", b"abc"), (b"uid", b"-7"), (b"size", b"x"), (b"gid", b"99999999999"), (b"atime", b"1.x"), (b"size", b"99999999999999999999")]) + F + G + END,
    "global": pax([(b"uname", b"glo"), (b"comment", b"x")], b"g") + F + pax([(b"uname", b"loc")]) + G + F + pax([(b"uname", b"two"), (b"gname", b"g")], b"g") + F + END,
    "cutdata": hdr(b"f", size=100000) + b"x" * 5000, "cutdata2": F + hdr(b"g", size=700) + b"x" * 512, "cutpax": F + hdr(b"p", kind=b"x", size=1500) + b"x" * 512,
    "noend": F + G, "halfend": F + G + bytes(512), "alone": F + bytes(512) + G + END, "after": F + END + b"rubbish" * 100, "after2": F + END + G + END,
    "slash": hdr(b"dir/", size=0) + hdr(b"dir2/", kind=b"\0", magic=b"", uname=b"", gname=b"") + hdr(b"dir3", kind=b"5") + hdr(b"dir4//", kind=b"5") + END,
    **{f"field-{field}{i}": hdr(uname=b"", gname=b"", kind=b"3" if field in ("maj", "minr") else b"0", **{field: v if field not in ("mtime", "sizef") else v + (b"    " if v[7:] == b" " else bytes(4))})
       + hdr(b"g") + END for field in ("uid", "gid", "mode", "mtime", "maj", "minr", "sizef") for i, v in enumerate(NUMBERS)},
    "strangers": hdr(uid=b"17x", gid=b"18\0", uname=b"nosuchuser", gname=b"nosuchgroup") + hdr(b"g", uname=b"nosuchuser") + END,
    "known": hdr(uid=b"17x", gid=b"18\0") + pax([(b"uid", b"77"), (b"uname", b"nosuchuser")]) + hdr(uid=b" " * 8) + END,
    "blank": hdr(b"f", mode=b"       \0", uid=b"        ", gid=b"1x34567\0") + G + END,
    "negative": hdr(b"f", mtime=b"\xff" * 11 + b"\xfe", uid=b"\x80\0\0\0\0\x30\0\0") + hdr(b"h", mtime=b"-1         \0") + G + END,
    "bigsize": hdr(b"f", sizef=b"\x80" + b"\0" * 6 + b"\x01\0\0\0\0") + G + END, "negsize": hdr(b"f", sizef=b"\xff" * 12) + G + END, "badsize": hdr(b"f", sizef=b"zzz\0") + G + END,
    "badsize2": F + hdr(b"f", sizef=b"zzz\0") + G + END, "hugesize": hdr(b"f", sizef=b"\x80" + b"\x7f" * 11) + G + END,
    "badmodes": hdr(b"f", mode=b"zz\0") + hdr(b"g", uid=b"9\0", uname=b"") + hdr(b"h", gid=b"-5\0", gname=b"") + hdr(b"i", mtime=b"8\0") + hdr(b"j", mode=b"7777777\0") + END,
    "prefix": hdr(b"n", prefix=b"pre/fix") + hdr(b"n", prefix=b"pre/fix", magic=GNU) + hdr(b"n", prefix=b"pre", magic=b"\0" * 8) + hdr(b"n", prefix=b"pre", tail=((508, b"tar\0"),)) + END,
    "device": hdr(b"c", kind=b"3", maj=b"0000005\0", minr=b"0000006\0") + hdr(b"b", kind=b"4", maj=b"0000007\0", minr=b"0000010\0") + hdr(b"p", kind=b"6")
              + hdr(b"l", kind=b"1", link=b"p", size=5) + hdr(b"s", kind=b"2", link=b"tgt") + END,
    "label": hdr(b"lab", kind=b"V", magic=GNU) + F + END, "label2": F + hdr(b"lab", kind=b"V", magic=GNU) + G + END,
    "continued": hdr(b"f", kind=b"M", size=100, magic=GNU, tail=((369, b"00000000100\0"),)) + data(b"x" * 100) + G + END,
    "names": hdr(b"") + hdr(b"n\0o") + hdr(b"a\nb") + hdr(b"x" * 100, prefix=b"y" * 155) + hdr(b"/abs") + hdr(b"../up") + hdr(b"a/../b") + hdr(b"./r") + hdr(b"a//b") + END,
    "slashes": b"".join(hdr(n, kind=b"5", mode=b"0000755\0") for n in (b"a", b"b/", b"c//", b"d/e", b"f/g/", b"h//i", b"./", b".", b"j/.", b"k/./", b"/", b"//", b"/a/", b"//b//", b"x/")) + END,
    "changed": hdr(b"/abs/x") + hdr(b"d/e/f", kind=b"5") + hdr(b"d/", kind=b"5") + hdr(b"../u/v/w") + hdr(b"h", kind=b"1", link=b"/abs/x") + hdr(b"h2", kind=b"1", link=b"../u/v/w")
               + hdr(b"s", kind=b"2", link=b"/abs/x") + hdr(b"") + hdr(b"//a//b/c") + hdr(b"/", kind=b"5") + hdr(b"..", kind=b"5") + hdr(b"h", kind=b"1") + END,
    "dumpdir": hdr(b"dd/", kind=b"D", size=12, magic=GNU) + data(b"Yf\0Nx\0Dg\0\0\0\0") + G + END, "old": hdr(b"o", magic=b"\0" * 8, uname=b"", gname=b"") + END,
    "oldname": hdr(b"N", kind=b"N", size=5) + data(b"abcde") + F + END, "longname": hdr(b"././@LongLink", kind=b"L", size=200, magic=GNU) + data(b"n" * 199 + b"\0") + F + G + END,
    "longboth": hdr(b"././@LongLink", kind=b"K", size=151, magic=GNU) + data(b"k" * 150 + b"\0") + hdr(b"././@LongLink", kind=b"L", size=121, magic=GNU) + data(b"n" * 120 + b"\0") + hdr(b"s", kind=b"2", link=b"kk", magic=GNU) + END,
    "badsum": F + hdr(b"bad", checksum=b"000001\0 ") + G + END, "badsum1": hdr(b"bad", size=1000, checksum=b"000001\0 ") + data(b"x" * 1000) + G + END, "badsums": F + b"\1" * 2048 + G + b"\2" * 512 + F + END,
    "signed": hdr(b"caf\xc3\xa9", checksum=b"%06o\0 " % (sum(hdr(b"caf\xc3\xa9", checksum=b" " * 8)) - 512)) + F + END, "sumspaces": hdr(b"f", checksum=b"  %05o\0" % sum(hdr(b"f", checksum=b" " * 8))) + END,
    "sparse": hdr(b"s", kind=b"S", size=1024, magic=GNU, tail=((386, b"%011o\0%011o\0%011o\0%011o\0%011o\0%011o\0" % (512, 512, 4096, 512, 9000, 0)), (483, b"%011o\0" % 9000))) + b"a" * 512 + b"b" * 512 + G + END,
    "sparse2": hdr(b"s", kind=b"S", size=2560, magic=GNU, tail=((386, b"".join(b"%011o\0%011o\0" % (i * 1024, 512) for i in range(4))), (482, b"\1"), (483, b"%011o\0" % 9000)))
               + data(b"%011o\0%011o\0%011o\0%011o\0" % (8192, 512, 9000, 0)) + b"a" * 2560 + G + END,
    "sparsepax0": pax([(b"GNU.sparse.major", b"0"), (b"GNU.sparse.minor", b"1"), (b"GNU.sparse.name", b"real"), (b"GNU.sparse.numblocks", b"3"), (b"GNU.sparse.size", b"9000"), (b"GNU.sparse.map", b"512,512,4096,512,9000,0")])
                  + hdr(b"GNUSparseFile.0/s", size=1024) + b"a" * 1024 + G + END,
    "sparsepax00": pax([(b"GNU.sparse.size", b"9000"), (b"GNU.sparse.numblocks", b"3"), (b"GNU.sparse.offset", b"512"), (b"GNU.sparse.numbytes", b"512"), (b"GNU.sparse.offset", b"4096"), (b"GNU.sparse.numbytes", b"512"),
                        (b"GNU.sparse.offset", b"9000"), (b"GNU.sparse.numbytes", b"0")])
                   + hdr(b"s", size=1024) + b"a" * 1024 + G + END,
    "sparsepax1": pax([(b"GNU.sparse.major", b"1"), (b"GNU.sparse.minor", b"0"), (b"GNU.sparse.name", b"real"), (b"GNU.sparse.realsize", b"9000")])
                  + hdr(b"GNUSparseFile.0/s", size=1536) + data(b"3\n512\n512\n4096\n512\n9000\n0\n") + b"a" * 1024 + G + END,
    "paxlong": pax([(b"path", b"p" * 3000), (b"linkpath", b"l" * 2000)]) + hdr(b"s", kind=b"2") + END, "paxdir": pax([(b"path", b"dir/")]) + hdr(b"x", kind=b"5") + pax([(b"path", b"d2/")]) + hdr(b"x") + END,
    "twopax": pax([(b"uname", b"a")]) + pax([(b"gname", b"b")]) + F + END, "paxend": F + pax([(b"uname", b"a")]) + END, "paxcut": F + pax([(b"uname", b"a")]),
    "paxnul": pax([(b"path", b"a\0b"), (b"uname", b"")]) + F + END, "paxX": pax([(b"path", b"solaris")], b"X") + F + END,
}
for i, text in enumerate((b"x y=z\n", b"9999 a=b\n", b"6 ab\n", b"7 a=b\nz", b"5 a=\n", b"10 a=b\ncde\n", b"7 a=b\nq", b"0 a=b\n", b"7  a=b\n", b"\n", b"6 a=b\n5 b=\n", b"99999999999999999999999 a=b\n", b"5a=b\n", b"6 =b\n\n", b"")):
    CRAFTED[f"malformed{i}"] = raw(text) + F + G + END

# Headers that say something about a member that isn't there.
_l, _k = (hdr(b"././@LongLink", kind=c, size=200, magic=GNU) + data(c * 199 + b"\0") for c in (b"L", b"K"))
_bad = bytearray(F)
_bad[100] ^= 1
_x, _g = pax([(b"path", b"zz")]), pax([(b"comment", b"zz")], b"g")
for name, body in {"L": _l, "LK": _l + _k, "x": _x, "g": _g, "xL": _x + _l, "Lx": _l + _x, "gL": _g + _l, "badL": _bad + _l}.items():
    CRAFTED[f"lost-{name}"] = F + body + _bad + G + END
    CRAFTED[f"void-{name}"] = F + body + bytes(512) + G + END
    CRAFTED[f"last-{name}"] = F + body
CRAFTED |= {"lost-first": _l + _bad + _l + F + END, "twice-L": F + _l + _l + F + END, "twice-LKL": F + _l + _k + _l + F + END}


def legion(seed, pax, count=11000, depth=0):
    """An archive of so many members that several threads look for them, with archives in it."""
    r = random.Random(seed)
    out = io.BytesIO()
    t = tarfile.open(fileobj=out, mode="w", format=tarfile.PAX_FORMAT if pax else tarfile.GNU_FORMAT)
    for i in range(count):
        m = tarfile.TarInfo(f"{i % 7}/{i}" + "x" * r.choice((0, 0, 1, 9, 95, 180)))
        m.mtime = r.randrange(10 ** 9)
        k = r.random()
        body = b""
        if k < 0.1:
            m.type = tarfile.DIRTYPE
        elif k < 0.2:
            m.type, m.linkname = r.choice((tarfile.SYMTYPE, tarfile.LNKTYPE)), "y" * r.choice((2, 100, 101, 300))
        elif k < 0.3 and depth < 2:
            # Some of them are cut off, some start anywhere, and some have nothing at their end.
            body = legion(r.random(), not pax, r.choice((1, 4, 12)), depth + 1)
            body = r.choice((b"", b"", b"junk")) + body[:r.choice((len(body), len(body) - 1024, r.randrange(len(body))))]
        else:
            body = bytes([i % 256]) * r.choice((0, 1, 511, 512, 513, 3000, 5000, 9000))
        m.size = len(body)
        t.addfile(m, io.BytesIO(body))
    t.close()
    return out.getvalue()
