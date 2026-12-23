# btar

GNU `tar`, rewritten from scratch in [Blood](https://blood-lang.org) to use every CPU. It takes the same
options, writes the same archives and says the same things, only sooner.

[Install](#install) · [In place of tar](#in-place-of-tar) · [Benchmarks](#benchmarks) · [How it works](#how-it-works) · [Tests](#tests)

`tar` reads one file after the other and writes one file after the other, on one CPU. btar walks
directories, reads files, compresses, decompresses and creates files on all of them, while the
archive stays what it would have been.

## Install

```sh
curl -fsSL https://raw.githubusercontent.com/smrdotgg/btar/main/install.sh | sh
```

| Platform | Needs |
|---|---|
| Linux x86-64 | glibc 2.28 (Ubuntu 20.04, Debian 10, RHEL 8 or newer) and a CPU with AVX2 |
| Linux ARM64 | glibc 2.28 |
| macOS on Apple silicon | macOS 15 or newer |

The script checks the download against its SHA-256 sum and puts one file in `~/.local/bin`. To
choose another place or version:

```sh
curl -fsSL https://raw.githubusercontent.com/smrdotgg/btar/main/install.sh | BTAR_DIR=/usr/local/bin BTAR_VERSION=v0.2.0 sh
```

You can also take an archive from the [releases page](https://github.com/smrdotgg/btar/releases).

## In place of tar

Options, archives, messages and exit statuses are those of GNU tar 1.35, the one in Ubuntu 24.04. So
btar can be called `tar`, and scripts needn't know:

```sh
curl -fsSL https://raw.githubusercontent.com/smrdotgg/btar/main/install.sh | BTAR_LINKS=yes sh
```

That takes effect where `~/.local/bin` comes before `/usr/bin` in your `PATH`. To go back, delete the link.

- An archive has the same bytes as GNU tar's, in each of its formats, if the files come in the same
  order. Without `--sort`, both take them as the file system lists them.
- gzip and Zstandard are built in, for both directions. For other formats btar runs the program that
  GNU tar would. Compressed archives have other bytes than those from `gzip` and `zstd`, and
  slightly other sizes.
- Names with `..`, links that lead out of the directory, and damaged archives are handled with the same
  care as there. Nothing is extracted through a link that was there before and leads out of the
  directory (CVE-2025-45582), which many GNU tars in use still do. `-h` or `-P` allow it.

On macOS btar doesn't keep extended attributes and access control lists, and says so if you ask for them.

Some things are better on purpose:

- `--verify` with `--remove-files` only removes files after it found them in the archive as they are.
- Damaged compressed archives are always reported, even if the damage comes after the last member.
- `--concatenate` works with compressed archives and with several at once, and `--delete` with
  archives from a pipe. GNU tar loses members there.
- With several volumes (`-M`), sparse files in pax archives can go on from one to the next, which GNU
  tar writes but can't read. A volume that starts with a new file can be read on its own.
- Incremental archives (`-g`) restore the tree also after directories were moved into each other or
  swapped, with btar as well as with GNU tar. Those that GNU tar makes then often don't. Files that
  were left out of one archive, by `--exclude` for example, are in the next that wants them.
- Archives on other machines (`-f host:file`, through `rsh` or `ssh`) take a fraction of the time, as btar
  doesn't wait for one record to arrive before it sends the next. Every host that `ssh` knows will do,
  and `--rsh-command` may have options (`"ssh -p 2222"`).
- Long lists of names cost next to nothing. GNU tar compares each member with each name: with 30,000 names
  after `-T`, it needs 54 seconds to list an archive of 100,000 files, and btar 0.1. The same goes for
  extracting and `--delete`.
- `--one-top-level` is for all members, as GNU tar's manual says. GNU tar 1.35 does without it if some are
  named on the command line.
- An archive on standard input may start anywhere in the file. GNU tar gives up if it isn't at the start.
- `-d` compares the modes of directories in incremental archives, too.
- `-u` with a directory adds what's new in it, whatever the archive has of it. If that has only some of the
  files, GNU tar adds nothing at all. With `--wildcards`, the members that a pattern matches are updated, each of
  them once.

## Benchmarks

<!-- benchmarks: written by bench/report.py -->
Seconds, the median of several runs, on GitHub's runners with 4 CPUs. In brackets: how many times as long as btar it takes.

**Linux 6.12** (86,668 files, 1,477 MB), x86-64

|  | btar | GNU tar | bsdtar | Best of the others |
|---|---:|---:|---:|---:|
| `-cf` | **0.52** | 1.18 (2.3×) | 1.65 (3.2×) | 1.14 (2.2×), busybox |
| `-xf` | **1.02** | 1.99 (2.0×) | 2.65 (2.6×) |  |
| `-tf` | **0.11** | 0.16 (1.5×) | 0.31 (2.8×) | 0.12 (1.1×), busybox |
| `-czf` | **6.21** | 11.65 (1.9×) | 32.48 (5.2×) | 36.45 (5.9×), busybox |
| `-xzf` | **1.48** | 4.66 (3.1×) | 5.88 (4.0×) |  |
| `--zstd -cf` | 2.43 | 2.77 (1.1×) | **2.26** (0.9×) |  |
| `--zstd -xf` | **1.56** | 2.73 (1.7×) | 3.80 (2.4×) |  |

**Linux 6.12** (86,668 files, 1,477 MB), ARM64

|  | btar | GNU tar | bsdtar | Best of the others |
|---|---:|---:|---:|---:|
| `-cf` | **0.41** | 1.24 (3.1×) | 1.84 (4.5×) | 1.15 (2.8×), busybox |
| `-xf` | **0.77** | 1.97 (2.6×) | 2.96 (3.8×) |  |
| `-tf` | **0.11** | 0.16 (1.5×) | 0.29 (2.7×) | 0.13 (1.2×), busybox |
| `-czf` | **3.34** | 7.11 (2.1×) | 25.92 (7.8×) | 25.73 (7.7×), busybox |
| `-xzf` | **1.03** | 2.82 (2.7×) | 4.79 (4.6×) |  |
| `--zstd -cf` | **1.54** | 1.90 (1.2×) | 1.78 (1.2×) |  |
| `--zstd -xf` | **1.09** | 2.37 (2.2×) | 4.04 (3.7×) |  |

**`node_modules`** (91,643 files, 688 MB), x86-64

|  | btar | GNU tar | bsdtar | Best of the others |
|---|---:|---:|---:|---:|
| `-cf` | **0.27** | 1.13 (4.3×) | 1.89 (7.1×) | 1.19 (4.5×), busybox |
| `-xf` | **1.49** | 2.70 (1.8×) | 4.13 (2.8×) |  |
| `-tf` | **0.05** | 0.13 (2.7×) | 0.24 (5.0×) | 0.14 (3.0×), uutils tar |
| `-czf` | **3.09** | 6.91 (2.2×) | 21.04 (6.8×) | 21.79 (7.1×), busybox |
| `-xzf` | **1.84** | 3.97 (2.2×) | 5.68 (3.1×) |  |
| `--zstd -cf` | **1.24** | 1.69 (1.4×) | 2.17 (1.7×) |  |
| `--zstd -xf` | **1.86** | 3.13 (1.7×) | 4.65 (2.5×) |  |

**`node_modules`** (91,643 files, 688 MB), ARM64

|  | btar | GNU tar | bsdtar | Best of the others |
|---|---:|---:|---:|---:|
| `-cf` | **0.25** | 0.78 (3.1×) | 1.39 (5.5×) | 0.82 (3.3×), busybox |
| `-xf` | **0.97** | 1.69 (1.7×) | 2.61 (2.7×) |  |
| `-tf` | **0.06** | 0.12 (1.9×) | 0.25 (4.0×) | 0.13 (2.1×), busybox |
| `-czf` | **2.08** | 5.02 (2.4×) | 18.20 (8.7×) | 18.06 (8.7×), busybox |
| `-xzf` | **1.18** | 2.63 (2.2×) | 3.91 (3.3×) |  |
| `--zstd -cf` | **1.06** | 1.31 (1.2×) | 1.70 (1.6×) |  |
| `--zstd -xf` | **1.17** | 1.95 (1.7×) | 3.22 (2.7×) |  |

**Four large files** (4 files, 2,694 MB), x86-64

|  | btar | GNU tar | bsdtar | Best of the others |
|---|---:|---:|---:|---:|
| `-cf` | 1.59 | 2.17 (1.4×) | 2.04 (1.3×) | **1.18** (0.7×), busybox |
| `-xf` | **0.49** | 2.28 (4.6×) | 1.26 (2.6×) |  |
| `-tf` | 2 ms | 2 ms (0.9×) | 3 ms (1.8×) | **1 ms** (0.5×), busybox |
| `-czf` | **12.40** | 19.40 (1.6×) | 55.05 (4.4×) | 58.49 (4.7×), busybox |
| `-xzf` | **1.75** | 5.60 (3.2×) | 4.62 (2.6×) |  |
| `--zstd -cf` | 3.03 | 4.36 (1.4×) | **2.70** (0.9×) |  |
| `--zstd -xf` | **1.51** | 3.63 (2.4×) | 2.57 (1.7×) |  |

**Four large files** (4 files, 2,694 MB), ARM64

|  | btar | GNU tar | bsdtar | Best of the others |
|---|---:|---:|---:|---:|
| `-cf` | **0.66** | 1.38 (2.1×) | 1.25 (1.9×) | 0.77 (1.2×), busybox |
| `-xf` | **0.36** | 1.43 (4.0×) | 0.89 (2.5×) |  |
| `-tf` | 1 ms | 1 ms (1.0×) | 3 ms (2.0×) | **1 ms** (0.7×), busybox |
| `-czf` | **6.24** | 11.71 (1.9×) | 41.64 (6.7×) | 44.43 (7.1×), busybox |
| `-xzf` | **1.47** | 3.57 (2.4×) | 3.33 (2.3×) |  |
| `--zstd -cf` | 1.96 | 2.55 (1.3×) | **1.88** (1.0×) |  |
| `--zstd -xf` | **1.15** | 2.21 (1.9×) | 2.14 (1.9×) |  |

GNU tar has the help of `pigz` or `zstd -T0` wherever that's faster. Others count if what they make is right: tools whose archives or trees differ from the original are left out here. The CPUs were AMD EPYC 7763 64-Core Processor (x86-64) and Neoverse-N2 (ARM64).
<!-- end of benchmarks -->

[All results](bench/results.md) has each tool's times, processor time, memory and version. To repeat
them, run the [Bench workflow](.github/workflows/bench.yml) in a fork, or
`python3 bench/bench.py DIRECTORY` on a tree of your own.

## How it works

- **Creating**: Workers walk the tree together. Each makes pieces of the archive, headers and contents
  of many files at once, and hands directories that it has no time for to others. A board keeps the
  pieces in order, and one thread writes them. Large files are copied by that thread too, which
  gets help from a second one, so that one can read while the other writes.
- **Extracting**: One thread reads headers and plans. It gives workers whole batches of files to make,
  each together with the part of the archive where they are, and keeps track of what depends on what:
  directories before files, files before links to them, an older file before a newer one of the same
  name. If the archive is a file, workers read large members from it themselves.
- **Compressing**: The archive is cut into parts that are compressed separately and still make one
  stream, as with `pigz` and `zstd -T0`. Whoever is done with the part that comes next writes it. The
  codecs are those of [bgzip](https://github.com/smrdotgg/bgzip), also in Blood, with [a few
  changes](vendor/bgzip/README.md) to make Zstandard faster.
- **Decompressing** happens on a thread of its own, ahead of whoever reads the archive, and checksums
  on others.
- **Other machines**: The archive is a pipe for everything above. At its other end, a second process talks
  to `rmt` on the other machine, with up to 4 MB on their way at any time.
- **Listing**, or looking for a few members, jumps from header to header if that's possible, and reads on if
  the disk is too slow for that. In large archives, scouts go ahead: they start at places all over the
  archive, look for something like a header, and follow the sizes from there. What they find only counts
  once the reader gets to the same place on its own way from the start, so nothing in the files can mislead
  it.

An archive that is so small that other threads wouldn't be worth it is done by one.

It has no C code of its own; it calls the system's C library for files and names. In Blood every array
access and every sum is checked, unless the compiler can prove that it won't fail.

## Tests

`tests/` has thousands of command lines, trees and archives, many of them odd or damaged. Each goes to
GNU tar and to btar, and what they print, return, write and extract has to be the same. Where versions of
GNU tar differ, or btar does better, `tests/scenes.py` has what btar has to do.
[CI](https://github.com/smrdotgg/btar/actions/workflows/ci.yml) runs them on Linux x86-64, Linux ARM64 and
macOS. `blood test` runs the unit tests.

btar is new code: it follows GNU tar's manual, POSIX and what the program does, and not its source.

## Build it yourself

You need [Blood](https://blood-lang.org) 0.0.19.

```sh
git clone https://github.com/smrdotgg/btar && cd btar
blood build -o build/btar
```

On x86-64 the program needs AVX2 by default. For an older CPU, build with `BLOOD_CPU=generic`.

[MIT license](LICENSE)
