#!/bin/sh
# Install btar from its GitHub releases:
#   curl -fsSL https://raw.githubusercontent.com/smrdotgg/btar/main/install.sh | sh
#
# BTAR_DIR      where to put it (default: ~/.local/bin)
# BTAR_VERSION  a release such as v0.3.0 (default: the latest)
# BTAR_LINKS    yes: link tar to it, in the same place
set -eu

repo=https://github.com/smrdotgg/btar
dir=${BTAR_DIR:-$HOME/.local/bin}
version=${BTAR_VERSION:-latest}

die() { echo "btar install: $*" >&2; exit 1; }

case "$(uname -s)-$(uname -m)" in
    Linux-x86_64) name=linux-x86_64
        grep -qw avx2 /proc/cpuinfo || die "this build needs a CPU with AVX2 (2013 or newer)" ;;
    Linux-aarch64 | Linux-arm64) name=linux-arm64 ;;
    Darwin-arm64) name=macos-arm64 ;;
    *) die "there is no build for $(uname -s) on $(uname -m); see $repo#build-it-yourself" ;;
esac

if [ "$version" = latest ]; then from=$repo/releases/latest/download; else from=$repo/releases/download/$version; fi
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

file=btar-$name.tar.gz
curl -fsSL --retry 3 -o "$tmp/$file" "$from/$file" || die "can't download $from/$file"
curl -fsSL --retry 3 -o "$tmp/SHA256SUMS" "$from/SHA256SUMS" || die "can't download the checksums"
want=$(sed -n "s/^\([0-9a-f]*\)  $file\$/\1/p" "$tmp/SHA256SUMS")
if command -v sha256sum >/dev/null; then got=$(sha256sum "$tmp/$file"); else got=$(shasum -a 256 "$tmp/$file"); fi
[ -n "$want" ] && [ "${got%% *}" = "$want" ] || die "the download doesn't match its checksum"

tar xzf "$tmp/$file" -C "$tmp"
"$tmp/btar" --version >/dev/null || die "the program doesn't run here"
mkdir -p "$dir"
mv "$tmp/btar" "$dir/btar"
echo "Installed $("$dir/btar" --version | head -1) to $dir/btar"

if [ "${BTAR_LINKS:-no}" = yes ]; then
    if [ -L "$dir/tar" ] && [ "$(readlink "$dir/tar")" = btar ]; then :
    elif [ -e "$dir/tar" ] || [ -L "$dir/tar" ]; then echo "Left $dir/tar as it is"
    else ln -s btar "$dir/tar"; echo "Linked $dir/tar"; fi
fi

found=$(command -v btar || true)
case "$found" in
    "$dir/btar") ;;
    "") echo "Add it to your PATH:  export PATH=\"$dir:\$PATH\"" ;;
    *) echo "Note: 'btar' still runs $found, which comes first in your PATH." ;;
esac
if [ "${BTAR_LINKS:-no}" = yes ] && [ "$(command -v tar || true)" != "$dir/tar" ]; then
    echo "Note: 'tar' still runs $(command -v tar || echo nothing). Put $dir first in your PATH to change that."
fi
