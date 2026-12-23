# Changelog

## Unreleased

- Archives of several volumes: `-M`, `-L`, `-F`, `--volno-file` and more than one `-f`.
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
