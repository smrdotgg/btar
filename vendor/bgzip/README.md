The codecs of [bgzip](https://github.com/smrdotgg/bgzip), from commit
`ccad579643e5fc6ebcc6b8252c687ea992a3f8b2` of its branch `fastest`: everything but the command line
and what belongs to it. They are here, rather than fetched, because btar needs changes to them that
bgzip doesn't have yet:

- Zstandard levels 3 and 4 (`src/zstd/finder.blood`): entries of the hash tables have eight more bits of
  their hash, so that nearly all candidates that don't match are ruled out without loading their bytes.
  One multiplication gives both hashes, and the first loop of a search has fewer variables.
- Level 3 has half as many entries for short matches, which takes less time and costs about 0.1% of the size.
- `code_sequences` in `src/zstd/sequences_encode.blood` has no branches that are hard to predict.

To see them all: `git diff --no-index BGZIP/src vendor/bgzip/src`.
