#!/bin/sh
# Gets what real Linux needs, once: Mitosis (a virtual machine monitor in Blood, MIT), a kernel and a Debian 12 disk with
# Python, Node, git, gcc and Docker. Everything lands in vm/out. It takes about four minutes on an M1, most of it downloads.
set -eu
cd "$(dirname "$0")"
OUT=$PWD/out; M=$OUT/mitosis-src; LOG=$OUT/log
COMMIT=7cfd9c3307fc578748cb217a441584b6b5c81fc7
ALPINE=https://dl-cdn.alpinelinux.org/alpine/v3.25/main/aarch64
NODE=v26.15.1 NODESUM=47740c479c839dec174bfffccda8207540211c4d33031759fa168472f2fa6420
[ "$(uname -sm)" = "Darwin arm64" ] || { echo "This script knows Apple silicon. For Linux, see mitosis-src/docs/start.md" >&2; exit 1; }
export BLOOD_CC="${BLOOD_CC:-/opt/homebrew/opt/llvm@22/bin/clang}"
mkdir -p "$LOG"

if [ "$(git -C "$M" rev-parse HEAD 2>/dev/null)" != "$COMMIT" ]; then
  # Also after a download that broke off.
  git init -q "$M"
  git -C "$M" fetch -q --depth 1 https://github.com/jackoregankenny/mitosis "$COMMIT"
  git -C "$M" checkout -q FETCH_HEAD
fi
# Alpine keeps only the newest build of a package, so its name of today is looked up. And of everything for Linux, only the
# agent inside the machine is needed here.
curl --retry 5 -fsSL "$ALPINE/" > "$LOG/alpine.html"
newest() { grep -o "$1-r[0-9]*\.apk" "$LOG/alpine.html" | sort -V | tail -1 | sed 's/\.apk$//' | grep . || { echo "Alpine has no $1 any more. Please report this." >&2; exit 1; }; }
MUSL=$(newest musl-dev-1.2.6) RT=$(newest compiler-rt-23.1.6)
sed -e '/^headers=/,$d' -e "s/musl-dev-1.2.6-r[0-9]*/$MUSL/" -e "s/compiler-rt-23.1.6-r[0-9]*/$RT/" "$M/tools/build-linux.sh" > "$M/tools/build-agent.sh"
chmod +x "$M/tools/build-agent.sh"

echo "Building the monitor and the agent …"
(cd "$M" && ./tools/bootstrap.sh) > "$LOG/blood.log" 2>&1
(cd "$M" && MITOSIS_CACHE="$OUT/cache/monitor" ./tools/build.sh) > "$LOG/monitor.log" 2>&1 & one=$!
(cd "$M" && MITOSIS_CACHE="$OUT/cache/agent" ./tools/build-agent.sh) > "$LOG/agent.log" 2>&1 & two=$!
wait $one || { tail -20 "$LOG/monitor.log" >&2; exit 1; }
wait $two || { tail -20 "$LOG/agent.log" >&2; exit 1; }
(cd "$M" && ./guest/build.sh) > "$LOG/guest.log" 2>&1

echo "Getting the drivers …"
if [ ! -f "$M/guest/dl/ext4/ext4.ko" ]; then
  (cd "$M" && DISK=out/alpine.disk ./guest/disk.sh) > "$LOG/drivers.log" 2>&1 || { tail -20 "$LOG/drivers.log" >&2; exit 1; }
  rm -f "$M/out/alpine.disk"
fi

DRIVERSUM=6d7a213d43840d95379fc57b8ff9eb23ad054029776cc3f95c9cae10e76aa3e9
export NODE NODESUM DRIVERSUM
if [ ! -f "$OUT/debian.base" ]; then
  echo "Installing Debian …"
  export DISK="$OUT/debian.new"
  rm -f "$DISK"; dd if=/dev/zero of="$DISK" bs=1 count=0 seek=8g 2>/dev/null
  (cd "$M" && expect ../../base.exp) > "$LOG/debian.log" 2>&1 < /dev/null || { tail -20 "$LOG/debian.log" >&2; exit 1; }
  mv "$DISK" "$OUT/debian.base"
fi
if [ ! -f "$OUT/debian.disk" ]; then
  echo "Installing Python, Node, git, gcc and Docker …"
  export DISK="$OUT/debian.new"
  cp -c "$OUT/debian.base" "$DISK"
  (cd "$M" && expect ../../tools.exp) > "$LOG/tools.log" 2>&1 < /dev/null || { tail -20 "$LOG/tools.log" >&2; exit 1; }
  # Written once more in one go. A copy of a disk in many small pieces is slow to change and to delete.
  dd if="$DISK" of="$OUT/debian.tidy" bs=1m conv=sparse 2>/dev/null
  rm "$DISK"; mv "$OUT/debian.tidy" "$OUT/debian.disk"
fi
cp "$M/out/mitosis" "$M/out/vmlinuz" "$M/out/initrd.gz" "$OUT/"
ls -lh "$OUT/mitosis" "$OUT/vmlinuz" "$OUT/initrd.gz"; du -h "$OUT/debian.disk"
