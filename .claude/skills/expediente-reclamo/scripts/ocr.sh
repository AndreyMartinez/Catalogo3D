#!/bin/zsh
# OCR de macOS (Vision): ocr.sh salida.json img1.png img2.png ...  -> {archivo: [[texto, x, y, w, h], ...]}
D=${0:A:h}; B="$HOME/.cache/expediente-reclamo/ocr"
if [[ ! -x "$B" || "$D/ocr.swift" -nt "$B" ]]; then mkdir -p "${B:h}"; swiftc -O "$D/ocr.swift" -o "$B" || exit 1; fi
out=$1; shift; "$B" "$@" > "$out"
