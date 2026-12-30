# Design：项目外文件权限与提示修正

## 权限与行为
- 将 `plugins/pi-mention/plugin.json` 的 `permissions` 中 `"file"` 替换为：
  ```json
  { "kind": "file", "scope": "all" }
  ```
- Winc 检查文件权限时按 manifest 的 `scope` 决定 `winc/getEditor` 是否放行；`all` 允许当前工作区外可访问文件的元数据读取，仍由 Winc 校验路径合法性。
- `main.py` 的 `reference_path()` 不改：先按 `workspace.path` 与 `folders[].path` 求相对路径（POSIX 分隔符），否则回退绝对路径。因此项目内文件继续相对，项目外文件绝对。
- 插件仍只调用 `winc/getEditor {text:false}`，不调用读写文件接口；README 权限说明同步改为 `scope: all` 并明确仅读取编辑元数据。

## 错误提示
- `main.py` 现有映射保持：`winc/getEditor` 的 `-32010` → `error.file-permission`；`winc/pasteTerminalText` 的 `-32010` → `error.permission`。
- 重写 `error.file-permission` 中英文文案：说明「无法读取当前文件的选区信息（文件权限未批准，或文件不在授权范围内），请检查插件设置中的文件权限后重试」。不改变 key，测试与本地化回退机制不变。
- 保留 `error.permission` 为终端权限提示，避免混淆两类 `-32010`。

## 版本与归档
- 版本从 `0.1.2` 升到 `0.1.3`（按仓库既有语义化版本与 CHANGELOG 约定）。
- 顺序：先改代码/文案/版本文档 → 运行测试 → `python3 scripts/package.py --update-manifest` 生成 v0.1.3 的 six-platform URL 与摘要 → 再跑 `--verify` / `winc plugin check` / pack。
- `main.binaries` 的 URL 由 manifest 当前 version 渲染，因此必须先将 `plugin.json` version 改为 `0.1.3` 再执行 `--update-manifest`。
- 不提交 `dist/`（已 gitignore）、`.winc-bin/`、`__pycache__/` 或 `.trellis/config.yaml`。

## 权衡
- 选择 `scope: all` 是为了让 README 中「项目文件夹外 → 绝对路径」真实可用，并解决项目外文件触发 `-32010` 被误报为缺权限的问题；代价是插件权限声明范围扩大（Winc 首次/更新授权时提示覆盖范围更宽），但插件本身不读取文件内容。
