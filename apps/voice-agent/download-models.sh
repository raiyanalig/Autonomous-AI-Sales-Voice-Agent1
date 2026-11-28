#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$SCRIPT_DIR/models"

for url in \
  "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/lessac/medium/en_US-lessac-medium.onnx" \
  "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json" \
  "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/hi/hi_IN/priyanka/medium/hi_IN-priyanka-medium.onnx" \
  "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/hi/hi_IN/priyanka/medium/hi_IN-priyanka-medium.onnx.json"
do
  curl -fL "$url" -o "$SCRIPT_DIR/models/$(basename "$url")"
done
