#!/bin/sh
# Builds as for a release and starts. Options go to bloodhut: ./run.sh --port 7474
export PATH="$HOME/.blood/bin:$PATH" BLOOD_CC="${BLOOD_CC:-/opt/homebrew/opt/llvm@22/bin/clang}"
cd "$(dirname "$0")" || exit 1
if [ -z "$NOBUILD" ]; then
  for p in quick:bloodhut-quick front:bloodhut; do
    entry=bloodhut.main; [ "${p%%:*}" = quick ] && entry=bloodhut.quick.main
    blood build $entry --release -o "${p##*:}" 2>&1 | grep -v 'warning\|^ok' | head -30
  done
fi
exec ./bloodhut "$@"
