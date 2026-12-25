#!/bin/sh
# Builds the training program for browsers and Node. Needs clang with its WebAssembly linker, nothing else.
set -e
cd "$(dirname "$0")"
for kind in "" "-relaxed"; do
  clang --target=wasm32 -O3 -msimd128 ${kind:+-mrelaxed-simd} -nostdlib -ffreestanding -Wall -Wextra \
    -Wl,--no-entry -Wl,-z,stack-size=65536 -Wl,--max-memory=4294967296 -Wl,--strip-all -o "../site/js/mine/learn$kind.wasm" learn.c
done
