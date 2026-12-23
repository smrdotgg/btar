# Changelog

## Unreleased

- gzip archives from a pipe (`curl … | tar -xz`) are decompressed on all CPUs from the start, and
  archives go to pipes in larger pieces.
- `--zstd -cf` takes 15 to 30% less time, for archives that are 0.1% larger, and `-czf` 2 to 5% less.
- Archives of large files are made in 35 to 45% less time. Files from 4 MB on are copied by two threads, one of which
  reads while the other writes.
- Replacing an existing archive no longer waits until the new one is on the disk, which ext4 and XFS
  have programs do when they close the file. As with archives that are new, that happens within the
  next half minute.
- Archives with several large files are extracted in a third less time, as two of the files are written at the
  same time. Before, one file followed the other.
- Extracting uses all CPUs also if there's a `..` in the directory given with `-C`, or a symbolic link on
  the way to it (as `/tmp` is on macOS). Before, it used one, and took up to three times as long.
- Extracting takes a fifth of the memory it did.
- Small archives, of up to about 30 MB, are extracted in 5 to 30% less time, as the work is shared out in smaller pieces,
  and among no more threads than are of use.
- Large files can be extracted to mounts that take writes in order only, as some for storage on the net
  do (`rclone mount`, for example).
- With `-P`, members with absolute names are extracted to and compared with files of just that name. Before,
  they were looked for in the directory given with `-C`.
- Restoring from an incremental archive no longer goes on forever if a directory can't be renamed and
  there are absolute names.
- `-P` with `--one-top-level` is refused, as GNU tar does.
- Any number of names to leave out (`--exclude`, `-X`) takes hardly longer than one. Before, each file was
  compared with each name.
- Large archives are listed 2 to 3 times as fast, as several threads look for the headers. The same goes for
  extracting a few members, and for finding the end to add more. Small ones take less time than before, too.
- A listing that can't be written, to a full disk for example, is an error, as is a message. Before, the exit
  status didn't tell.
- What comes after an archive on standard input is left for the next program, so
  `cat a.tar b.tar | (tar -x; tar -x)` and `(tar -x; cat > rest) < file` work. Before, it was lost, or the same
  archive was read twice.
- The last record of an archive from a pipe is read to its end. Before, the program that writes it could be killed for
  writing to nobody, which `set -o pipefail` takes for a failure.
- Devices are in the archive also with `fakeroot`. Before, they were left out without a word.
- The environment variable `TAPE` names the archive if there's no `-f`.
- If standard output or error is closed (`2>&-`), messages can't end up in the archive.
- A file that others make links to while it is read hasn't changed. What counts is what the archive tells of it.
- Directories that changed while they were archived are reported, with exit status 1, as files are. A new file in
  them may not be in the archive.
- `-xzf` takes archives made by `compress` (`.tar.Z`), and `--zstd` those made by `xz`, as GNU tar's helpers do.
- Many small differences from GNU tar are gone, which random options and archives brought to light:
  - `--exclude-tag`, `--exclude-caches`, `--exclude-ignore`, `--exclude-vcs-ignores` and their variants are for
    the names that come after them. In incremental archives, all that says what to leave out is for all names.
  - Contradictions such as `--keep-old-files --overwrite` are refused.
  - `--backup` gives files their names back if nothing could be put in their place, and goes before
    `--keep-newer-files`.
  - `--one-top-level=x` doesn't add another `x` to members like `./x/file`.
  - Hard links that lead out of the directory aren't lost if they are in the archive twice.
  - With `--ignore-failed-read`, files that change or shrink while they are read don't matter to the exit status.
  - Tags for `--exclude-tag` and `--exclude-caches` that are symbolic links only count with `-h`.
  - `--exclude-backups` doesn't leave out a file that's asked for because of the directory it is in.
  - `--newer` is for directories, too, when an archive is read. `-K` finds what's in the directory it names.
  - `flags=` in `--transform` starts anew, and is for the rules of later options as well.
  - A long name isn't given to another member if the header it belongs to is damaged.
  - Pipes and devices are stored as such each time, and not as links to each other.
  - `-tRi` shows every empty block, `--utc` implies a long listing, and `--warning=missing-zero-blocks` works.

## 0.2.0

- Archives of several volumes: `-M`, `-L`, `-F`, `--volno-file` and more than one `-f`.
- Archives on other machines: `-f [user@]host:file`, `--rsh-command` and `--rmt-command`.
- Tapes and other devices get one whole record at a time.
- Security: members are no longer extracted through a link that was there before and leads out of the
  directory, unless `-h` or `-P` is given. Sizes in the headers of links and directories are ignored,
  so that nobody can hide members behind them.
- It works with as few as 10 open files (`ulimit -n`).
- `-h` when extracting follows links that are there. `--show-transformed` shows the names below
  `--one-top-level`. Targets of hard links are transformed and cut as names are. Owner maps may have
  quotes, backslashes and comments, and mistakes in them are reported.
- `-u --wildcards` updates the members that a pattern matches.
- Incremental archives: a directory that's given on its own as well as within another one has the name it
  was given, and is stored once. With `--one-file-system`, places where others are mounted are stored
  as empty directories.
- Directories from the command line that are gone when btar gets to them are an error.
- Labels that are too long for the format are refused, and unknown keywords in global extended headers
  no longer lead to a warning for each member.

## 0.1.0

The first release: GNU tar's operations and options, on every CPU.

- Creates, extracts, lists, compares, appends to, updates, joins and deletes from archives in the v7,
  ustar, GNU, old GNU and pax formats. `--verify` reads archives again.
- Incremental archives with `-g` and `-G`, and with GNU tar's snapshot files.
- gzip and Zstandard are built in, in parallel. Other formats go through their programs.
- Sparse files, hard links, extended attributes, access control lists, SELinux contexts, ignore files,
  owner maps, name transformations, backups, checkpoints and most of what else GNU tar 1.35 has. Not
  yet several volumes and archives on other machines.
