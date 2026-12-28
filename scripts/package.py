#!/usr/bin/env python3
"""Build the per-platform plugin archives from the plugin source.

The archives contain the plugin program (`main.py`) and its `locales/` folder,
the same files Winc extracts into `<plugin folder>/.winc-bin`.  Archives are
written byte-for-byte deterministically (fixed timestamps, sorted entries and
fixed modes), so the sizes and SHA-256 digests declared in `plugin.json` can be
computed locally and reproduced by GitHub Actions from the same source.

Modes:
  (default)          build the six archives into the output directory
  --verify           build them and check them against plugin.json main.binaries
  --update-manifest  build them and rewrite main.binaries in plugin.json
"""

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_DIR = ROOT / "plugins" / "pi-mention"
MANIFEST = PLUGIN_DIR / "plugin.json"
REPOSITORY = "Veng0923/winc-pi-agent"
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


def render_binaries(results, version):
    """Render the main.binaries block exactly as plugin.json formats it."""
    lines = ['    "binaries": {']
    for index, item in enumerate(results):
        comma = "," if index < len(results) - 1 else ""
        lines.extend(
            [
                '      "%s": {' % item["target"],
                '        "url": "https://github.com/%s/releases/download/v%s/%s",'
                % (REPOSITORY, version, item["name"]),
                '        "sha256": "%s",' % item["sha256"],
                '        "size": %d' % item["size"],
                "      }%s" % comma,
            ]
        )
    lines.append("    }")
    return "\n".join(lines)


def replace_binaries(text, block):
    """Replace the main.binaries block textually, keeping the rest untouched."""
    lines = text.splitlines()
    start = next(
        (i for i, line in enumerate(lines) if line.strip() == '"binaries": {'),
        None,
    )
    if start is None:
        raise ValueError("%s has no main.binaries block" % MANIFEST)
    depth = 0
    end = None
    for i in range(start, len(lines)):
        depth += lines[i].count("{") - lines[i].count("}")
        if depth == 0:
            end = i
            break
    if end is None:
        raise ValueError("%s has an unterminated main.binaries block" % MANIFEST)
    result = "\n".join(lines[:start] + block.splitlines() + lines[end + 1 :])
    return result + ("\n" if text.endswith("\n") else "")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", "-o", default="dist", help="output directory")
    parser.add_argument("--json", action="store_true", help="print sizes and digests as JSON")
    action = parser.add_mutually_exclusive_group()
    action.add_argument(
        "--verify",
        action="store_true",
        help="check built archives against plugin.json main.binaries",
    )
    action.add_argument(
        "--update-manifest",
        action="store_true",
        help="rewrite plugin.json main.binaries from the built archives",
    )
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

    if args.update_manifest:
        text = MANIFEST.read_text(encoding="utf-8")
        version = json.loads(text)["version"]
        MANIFEST.write_text(
            replace_binaries(text, render_binaries(results, version)), encoding="utf-8"
        )
        print("Updated %s main.binaries (version %s)" % (MANIFEST.relative_to(ROOT), version))

    if args.verify:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        declared = manifest.get("main", {}).get("binaries", {})
        problems = []
        for item in results:
            target = item["target"]
            entry = declared.get(target)
            if entry is None:
                problems.append("missing %s in plugin.json" % target)
                continue
            if entry.get("sha256") != item["sha256"] or entry.get("size") != item["size"]:
                problems.append(
                    "%s differs: manifest %s/%s, built %s/%s"
                    % (target, entry.get("sha256"), entry.get("size"), item["sha256"], item["size"])
                )
            expected = "https://github.com/%s/releases/download/v%s/%s" % (
                REPOSITORY,
                manifest["version"],
                item["name"],
            )
            if entry.get("url") != expected:
                problems.append("%s url differs: %s" % (target, entry.get("url")))
        for target in sorted(set(declared) - {item["target"] for item in results}):
            problems.append("unexpected %s in plugin.json" % target)
        if problems:
            for problem in problems:
                print("verify: " + problem, file=sys.stderr)
            return 1
        print("Verified plugin.json main.binaries against %d archives" % len(results))

    if args.json:
        print(json.dumps(results, indent=2))
    elif not args.verify and not args.update_manifest:
        for item in results:
            print("%s  %d  %s" % (item["name"], item["size"], item["sha256"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
