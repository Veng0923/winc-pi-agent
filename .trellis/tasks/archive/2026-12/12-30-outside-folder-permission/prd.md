# PRD：项目外文件权限与提示修正

## 目标与用户价值
让 Pi 选区引用插件真正支持项目文件夹外的文件（README 已承诺绝对路径引用），并让 `winc/getEditor` 失败时的提示准确反映「缺少权限或不在授权范围」，避免要求用户重复批准已批准的权限。

## 背景与已确认事实
- 当前 `plugins/pi-mention/plugin.json` 的 `permissions` 声明普通字符串 `"file"`。Winc 插件 schema 与文档说明：`"file"` 等同于 `{"kind":"file","scope":"workspace"}`，仅允许当前工作区文件夹内文件；访问项目外文件返回 `-32010`。
- Schema 支持 `{"kind":"file","scope":"all"}`：额外包含本机及已连接工作区主机上其他可访问文件；本地 `winc plugin check` 0.4.0 已接受该写法。
- `main.py` 将 `winc/getEditor` 的 `-32010` 统一映射为 `error.file-permission`；现有中英文文案均为「缺少文件权限……请在插件设置中批准后重试」，当文件仅在项目外、权限实际已批准时具有误导性。
- `README.md` / `README.zh-CN.md` 引用格式表写明「文件不在任何打开文件夹内 → 绝对路径」，但权限说明只写了 `file` 权限，未说明其覆盖范围；路径规则本身（项目内相对路径、项目外绝对路径）由 `reference_path()` 实现且现有测试已覆盖。
- 现有发布流程：`scripts/package.py --update-manifest` 按 `main.py` + `locales/` 重写 `plugin.json` 的 `main.binaries` 摘要与大小；`tests/test_plugin.py` 会重新打包并校验 manifest 摘要及权限声明。
- 仓库无知识库：已探测 `.trellis/config.yaml`（无 `knowledge:`）、无 `starnet_knowledge/`、无 `.gitmodules`。

## 需求
- R1 权限：`plugin.json` 将 `file` 权限声明改为 `{"kind":"file","scope":"all"}`，使 `winc/getEditor {text:false}` 可读取当前工作区外文档的路径与选区元数据；插件仍不读写任何文件内容。
- R2 引用格式：保持现有路径规则不变——工作区/已添加文件夹内用 POSIX 相对路径，文件夹外用 POSIX 绝对路径；不因权限扩大而把项目内文件改为绝对路径。
- R3 错误提示：更新中英文 `error.file-permission`（及必要时其他 `-32010` 相关文案），不再断言一定是「未批准」，而是说明无法访问当前文件选区、可能是文件权限未批准或该文件不在授权范围内，请检查插件设置；同时保持明确的权限名提示。`winc/pasteTerminalText` 缺 `terminals` 权限的 `error.permission` 保持语义准确。
- R4 文档：中英文 README 的权限说明注明 `file` 权限为 `scope: all`（覆盖工作区外可访问文件，仅用于 `winc/getEditor` 元数据）；引用格式表与已知限制与此一致；更新示例中的版本号。
- R5 版本与发布产物：按既有约定将插件版本升到 `0.1.3`，补 `CHANGELOG.md` 条目，更新 README 打包示例文件名，并用 `scripts/package.py --update-manifest` 更新 `plugin.json` 的 `main.binaries` URL/大小/SHA-256。
- R6 测试：更新权限声明断言为带 `scope: all` 对象；保持项目内相对路径、项目外绝对路径、无工作区根绝对路径、-32010 文案、归档摘要一致性等测试通过。

## 超出范围
- 不改变选区行号计算、目标终端规则、`showTerminal` 设置、触发入口与菜单/快捷键。
- 不改变 `main.py` 的路径生成逻辑或引入新的设置项。
- 不实际创建 GitHub Release / tag，不提交或推送（除非后续用户要求）。
- 不支持 SSH 远程文件、未保存文档等既有边界不变。

## 验收标准
- AC1：`plugin.json` 中 `permissions` 含 `{"kind":"file","scope":"all"}`；`winc plugin check plugins/pi-mention` 输出 0 错误 0 警告。
- AC2：模拟 Winc 场景下，项目内文件输出相对路径 `@src/foo.c#L10-11 `，项目外文件输出绝对路径 `@/other/x.c#L3-4 `，无工作区时输出绝对路径；行为与现有测试一致。
- AC3：`winc/getEditor` 返回 `-32010` 时，中英文提示均不再让用户重复批准已批准的权限，而是准确说明访问受限的可能原因并指向文件权限；`terminals` 权限错误文案仍对应终端权限。
- AC4：中英文 README 权限章节、引用格式表、打包示例版本号一致；`CHANGELOG.md` 有 `0.1.3` 条目。
- AC5：`python3 -m unittest discover -s tests -v` 全部通过；`python3 scripts/package.py -o /tmp/<dir> --verify` 通过；`bash scripts/pack.sh -o /tmp/<dir>` 成功（如环境有 `winc`）。

## Spec 依据
- 无知识库（探测：`.trellis/config.yaml` 无 `knowledge:` 段；仓库根无 `starnet_knowledge/`；`git config -f .gitmodules` 为空）。
- Winc 插件规范：本地 `/tmp/plugin.schema.json` 的 `permission` 定义（`file` 字符串 = workspace；`{kind:"file",scope:"all"}` 覆盖工作区外可访问文件；越界/缺权限返回 `-32010`）；本地已保存的 Winc 插件文档同口径。
- 本仓库代码与测试：`plugins/pi-mention/main.py`、`locales/*.json`、`plugin.json`、`README*.md`、`tests/test_plugin.py`、`scripts/package.py`。
- 用户决策：选择方案 2（扩大 `file` 权限到 `scope: all`，保留项目内相对路径 / 项目外绝对路径规则）。
