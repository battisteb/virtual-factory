#!/usr/bin/env bash
# Installs the exact simulator version this project was tested with.
set -e
cd "$(dirname "$0")"
COMMIT=deb79df9389125d871fca67e8456a0536915f89c
if [ ! -d .oip ]; then
  git init -q .oip
  git -C .oip remote add origin https://github.com/Open-Industry-Project/Open-Industry-Project.git
fi
git -C .oip fetch -q --depth 1 origin "$COMMIT"
git -C .oip checkout -q "$COMMIT"
cd .oip && npm ci --ignore-scripts
