#!/bin/sh
# What I run after every change: check, then the tests.
export PATH="$HOME/.blood/bin:$PATH" BLOOD_CC="${BLOOD_CC:-/opt/homebrew/opt/llvm@22/bin/clang}"
cd "$(dirname "$0")" || exit 1
blood check 2>&1 | grep -v 'vendor/bloodkit.*warning' | head -"${LINES_MAX:-70}"
[ "$1" = check ] || blood test "$@" 2>&1 | grep -v '^ok ' | tail -40
