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
curl -fsSL https://raw.githubusercontent.com/smrdotgg/btar/main/install.sh | BTAR_DIR=/usr/local/bin BTAR_VERSION=v0.1.0 sh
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
- Names with `..`, links that lead out of the directory, and archives that are damaged are handled
  with the same care as there.

Not there yet, and refused with a message: incremental archives (`-g`, `-G`), several volumes (`-M`),
extended attributes (`--xattrs`, `--acls`, `--selinux`) and archives on other machines (`host:file`).

Some things are better on purpose:

- `--verify` with `--remove-files` only removes files after it found them in the archive as they are.
- Damaged compressed archives are always reported, even if the damage comes after the last member.
- `--concatenate` works with compressed archives and with several at once, and `--delete` with
  archives from a pipe. GNU tar loses members there.

## Benchmarks

<!-- benchmarks: written by bench/report.py -->
<!-- end of benchmarks -->

[All results](bench/results.md) has each tool's times, processor time, memory and version. To repeat
them, run the [Bench workflow](.github/workflows/bench.yml) in a fork, or
`python3 bench/bench.py DIRECTORY` on a tree of your own.

## How it works

- **Creating**: Workers walk the tree together. Each makes pieces of the archive, headers and contents
  of many files at once, and hands directories that it has no time for to others. A board keeps the
  pieces in order, and one thread writes them. Large files are copied by that thread.
- **Extracting**: One thread reads headers and plans. It gives workers whole batches of files to make,
  each together with the part of the archive where they are, and keeps track of what depends on what:
  directories before files, files before links to them, an older file before a newer one of the same
  name. If the archive is a file, workers read large members from it themselves.
- **Compressing**: The archive is cut into parts that are compressed separately and still make one
  stream, as with `pigz` and `zstd -T0`. The codecs are those of
  [bgzip](https://github.com/smrdotgg/bgzip), also in Blood.
- **Decompressing** happens on a thread of its own, ahead of whoever reads the archive, and checksums
  on others.
- **Listing** jumps from header to header if that's possible, and reads on if the disk is too slow for that.

An archive that is so small that other threads wouldn't be worth it is done by one.

It has no C code of its own; it calls the system's C library for files and names. In Blood every array
access and every sum is checked, unless the compiler can prove that it won't fail.

## Tests

`tests/` has thousands of command lines, trees and archives, many of them odd or damaged. Each goes to
GNU tar and to btar, and what they print, return, write and extract has to be the same.
[CI](https://github.com/smrdotgg/btar/actions/workflows/ci.yml) runs them on Linux x86-64, Linux ARM64 and
macOS. `blood test` runs the unit tests.

btar is new code: it follows GNU tar's manual, POSIX and what the program does, and not its source.

## Build it yourself

You need [Blood](https://blood-lang.org) 0.0.19.

```sh
git clone https://github.com/smrdotgg/btar && cd btar
blood pkg fetch
blood build -o build/btar
```

On x86-64 the program needs AVX2 by default. For an older CPU, build with `BLOOD_CPU=generic`.

[MIT license](LICENSE)
