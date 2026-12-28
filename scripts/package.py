#!/usr/bin/env python3
"""Build the per-platform plugin archives from the plugin source.

The archives contain the plugin program (`main.py`) and its `locales/` folder,
the same files Winc extracts into `<plugin folder>/.winc-bin`.  Archives are
written byte-for-byte deterministically (fixed timestamps, sorted entries and
fixed modes), so the sizes and SHA-256 digests declared in `plugin.json` can be
computed locally and reproduced by GitHub Actions from the same source.
"""

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_DIR = ROOT / "plugins" / "pi-mention"
TARGETS = (
    "macos-arm64",
    "macos-x64",
    "linux-arm64",
    "linux-x64",
    "windows-arm64",
    "windows-x64",
)
TIMESTAMP = (1980, 1, 1, 0, 0, 0)


def payload():
    """Yield (archive name, source path, mode) for every packaged file."""
    yield "main.py", PLUGIN_DIR / "main.py", 0o755
    for path in sorted((PLUGIN_DIR / "locales").iterdir()):
        if path.is_file() and path.suffix == ".json":
            yield "locales/" + path.name, path, 0o644


def build(target, output):
    archive = output / ("pi-mention-%s.zip" % target)
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for name, path, mode in payload():
            info = zipfile.ZipInfo(name, TIMESTAMP)
            info.create_system = 3
            info.external_attr = (0o100000 | mode) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            bundle.writestr(info, path.read_bytes())
    return archive


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", "-o", default="dist", help="output directory")
    parser.add_argument("--json", action="store_true", help="print sizes and digests as JSON")
    args = parser.parse_args(argv)

    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    results = []
    for target in TARGETS:
        archive = build(target, output)
        data = archive.read_bytes()
        results.append(
            {
                "target": target,
                "name": archive.name,
                "size": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        )
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for item in results:
            print("%s  %d  %s" % (item["name"], item["size"], item["sha256"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
