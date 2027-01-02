#!/usr/bin/env bash
# Compiles the firmware. Needs ESP-IDF 5.5, activated in this shell.
#   ./build.sh waveshare       the first choice
#   ./build.sh matrixportal    the other board
#   ./build.sh qemu            for the emulator
set -euo pipefail
cd "$(dirname "$0")"
board="${1:-waveshare}"
library=ESP32-HUB75-MatrixPanel-DMA
if [ ! -e "components/$library" ] && [ -z "${DRIFT_COMPONENTS:-}" ]; then
  git clone --depth 1 --branch 3.1.3 "https://github.com/mrcodetastic/$library" "components/$library"
fi
python3 ../tools/build_art.py
idf.py -B "build/$board" -D BOARD="$board" build
echo "The firmware is build/$board/driftmatrix.bin"
