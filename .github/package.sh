#!/bin/sh
# Build the release archive for one platform: package.sh NAME
set -eu
blood build -o build/btar
strip build/btar
mkdir -p dist
tar -czf "dist/btar-$1.tar.gz" -C build btar -C .. LICENSE README.md
ls -l dist
