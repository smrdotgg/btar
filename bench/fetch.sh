#!/bin/sh
# Get trees to pack: fetch.sh kernel|node|big|small DIRECTORY
set -eu
tree=$1
mkdir -p "$2"
cd "$2"
[ ! -e "$tree" ] || exit 0

kernel() {
  curl -fsSL --retry 5 -o linux.tar.xz https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-6.12.tar.xz
  echo "b1a2562be56e42afb3f8489d4c2a7ac472ac23098f1ef1c1e40da601f54625eb  linux.tar.xz" | sha256sum -c
}

case $tree in
  kernel)
    kernel
    tar -xf linux.tar.xz
    rm linux.tar.xz
    mv linux-6.12 kernel
    ;;
  node)
    # What a web application has installed, as of one day.
    mkdir app
    cd app
    echo '{"name": "app", "private": true}' > package.json
    npm install --ignore-scripts --no-audit --no-fund --before=2026-06-01 next react react-dom typescript webpack webpack-cli eslint jest \
      @mui/material @mui/icons-material @babel/core @babel/preset-env lodash date-fns rxjs @angular/core @angular/common express prisma @aws-sdk/client-s3 vite
    cd ..
    mv app/node_modules node
    rm -r app
    ;;
  big)
    # A few large files, some of which can't be compressed.
    kernel
    mkdir big
    xz -T0 -dc linux.tar.xz > big/source
    mv linux.tar.xz big/packed
    head -c 300000000 big/source | openssl enc -aes-128-ctr -K 00000000000000000000000000000001 -iv 0 2>/dev/null > big/noise
    head -c 700000000 big/source > big/half
    ;;
  small)
    # A single package.
    curl -fsSL --retry 5 -o lodash.tgz https://registry.npmjs.org/lodash/-/lodash-4.17.21.tgz
    echo "bf690311ee7b95e713ba568322e3533f2dd1cb880b189e99d4edef13592b81764daec43e2c54c61d5c558dc5cfb35ecb85b65519e74026ff17675b6f8f916f4a  lodash.tgz" | sha512sum -c
    tar -xzf lodash.tgz
    rm lodash.tgz
    mv package small
    ;;
  *) echo "no tree $tree" >&2; exit 2 ;;
esac
du -sh "$tree"
find "$tree" | wc -l
