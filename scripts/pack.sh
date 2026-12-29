#!/usr/bin/env bash
# 本地打包 winc-pi-agent 插件。
#
# 依次执行：单元测试 -> winc plugin check -> 构建 6 个平台归档（pi-mention-*.zip）
# 并按 plugin.json 里的 main.binaries 校验摘要 -> 用 winc plugin pack 生成一个
# 可直接在 Winc 里安装的 veng0923.pi-mention-<version>.zip。
#
# 用法：
#   scripts/pack.sh                 # 输出到 dist/
#   scripts/pack.sh -o /tmp/out     # 输出到指定目录
#   scripts/pack.sh --skip-tests    # 跳过单元测试
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
out="$root/dist"
run_tests=1

while [ $# -gt 0 ]; do
  case "$1" in
    -o|--output)
      [ $# -ge 2 ] || { echo "缺少输出目录" >&2; exit 2; }
      out="$2"
      shift 2
      ;;
    --skip-tests)
      run_tests=0
      shift
      ;;
    -h|--help)
      sed -n '2,11p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "未知参数：$1" >&2
      exit 2
      ;;
  esac
done

cd "$root"
mkdir -p "$out"
out="$(cd "$out" && pwd)"

if [ "$run_tests" = 1 ]; then
  echo "== 单元测试 =="
  python3 -m unittest discover -s tests -q
fi

if command -v winc >/dev/null 2>&1; then
  echo "== winc plugin check =="
  winc plugin check plugins/pi-mention
else
  echo "== 跳过 winc plugin check（未找到 winc 命令）=="
fi

echo "== 构建平台归档并校验 plugin.json =="
python3 scripts/package.py -o "$out" --verify

if command -v winc >/dev/null 2>&1; then
  echo "== 生成可安装 ZIP =="
  tmp="$(mktemp -d)"
  trap 'rm -rf "$tmp"' EXIT
  # 排除开发模式暂存的 .winc-bin，避免把本地态打进安装包。
  mkdir -p "$tmp/pi-mention"
  (cd plugins/pi-mention && tar --exclude=.winc-bin -cf - .) | tar -xf - -C "$tmp/pi-mention"
  version="$(python3 -c 'import json; print(json.load(open("plugins/pi-mention/plugin.json"))["version"])')"
  winc plugin pack "$tmp/pi-mention" -o "$out/veng0923.pi-mention-$version.zip"
  echo "可安装 ZIP：$out/veng0923.pi-mention-$version.zip（安装时 Winc 会从 GitHub Release 下载对应平台归档到 .winc-bin）"
fi

echo "== 产物 =="
ls -lh "$out"
