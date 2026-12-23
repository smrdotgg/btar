#!/bin/sh
# Install other archivers to compare with, on Ubuntu. Those that can't be had are left out.
set -u
into=${1:-$HOME/.local/bin}
mkdir -p "$into"
sudo apt-get install -yq --no-install-recommends libarchive-tools busybox pigz zstd liblzo2-dev >/dev/null
arch=$(uname -m)
try() { "$@" || echo "left out: $*"; }

uutils() {
  # The project's own build, or one from source where there's none.
  if [ "$arch" = x86_64 ]; then
    curl -fsSL --retry 3 https://github.com/uutils/tar/releases/download/latest-commit/tar-x86_64-unknown-linux-gnu.zst | zstd -dq > "$into/uutar" && chmod +x "$into/uutar"
  else
    cargo install --quiet --git https://github.com/uutils/tar --root /tmp/uutils && cp "$(find /tmp/uutils/bin -type f | head -1)" "$into/uutar"
  fi
}
rust() { RUSTFLAGS="-C target-cpu=native" cargo install --quiet "$1" --root "/tmp/$1" && cp "/tmp/$1/bin/$1" "$into/"; }
golang() { GOBIN=$into go install "$1"; }

try uutils
try rust rargz
try rust fastar
try golang github.com/moycat/vaar/cmd/vaar@latest
try golang github.com/hackworks/puntar@latest
ls -l "$into"
