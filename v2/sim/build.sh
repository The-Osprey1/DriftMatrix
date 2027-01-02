#!/bin/sh
# Builds the engine for the browser. WASI_SDK points at an unpacked wasi-sdk
# (https://github.com/WebAssembly/wasi-sdk/releases, version 29 was used).
set -eu
cd "$(dirname "$0")/.."
GEN="${GEN:-core/gen}"
"${WASI_SDK:?set WASI_SDK to the unpacked wasi-sdk}/bin/clang++" --target=wasm32-wasip1 \
  -std=c++17 -O3 -flto -fno-exceptions -fno-rtti -Wall -Wextra \
  -Icore/include -I"$GEN" core/src/*.cpp "$GEN/art.cpp" sim/drift_wasm.cpp \
  -mexec-model=reactor -Wl,--strip-all -o "${1:-sim/drift.wasm}"
