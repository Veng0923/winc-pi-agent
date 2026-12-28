#!/usr/bin/env bash
# Stage the plugin program into plugins/pi-mention/.winc-bin for development loading.
#
# Winc downloads the prebuilt archives into .winc-bin when the plugin is installed
# from the registry, but a development plugin is loaded in place and downloads
# nothing. This script reproduces the archive contents locally so that
# `winc` can start `python3 ${plugin:dir}/.winc-bin/main.py`.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
plugin="$root/plugins/pi-mention"
target="$plugin/.winc-bin"

rm -rf "$target"
mkdir -p "$target"
cp "$plugin/main.py" "$target/main.py"
cp -r "$plugin/locales" "$target/locales"
echo "Staged $target"
