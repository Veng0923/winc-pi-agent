# Design：Winc Pi 终端引用插件

## 插件身份与仓库布局
- 仓库采用官方 winc-plugins 风格：`plugins/pi-mention/` 为一个插件目录，仓库根执行 `winc plugin check` 自动检查 `plugins/` 下所有插件。
- 插件 id：`pi.mention`（非 `winc.*` 保留命名空间，满足至少两段）；显示名：`%plugin.name%`（zh-CN「Pi 选区引用」/ en-US「Pi Selection Mention」）；版本 `0.1.0`；`winc: ">=0.4.0"`（`terminals` 权限需 Winc 0.4.0 / capability revision 47）。
- 目录：
  - `plugin.json`：manifest；`type: "code"`；`main.command` 按平台（macos/linux: `python3 ${plugin:dir}/main.py`，windows: `python ${plugin:dir}/main.py`）；`permissions`: `{"kind":"process","command":"python3"}`、`{"kind":"process","command":"python"}`、`"terminals"`、`"file"`；`categories: ["ai","tools"]`；`contributes`: `menus`（where `["editor","selection"]`）、`keybindings`（macos `cmd+alt+k`，linux/windows `ctrl+alt+k`）、`buttons`（where `toolbar`，icon `winc:send`）、`settings`（`showTerminal` boolean 默认 true）。
  - `main.py`：Python 3 标准库单文件主进程（不依赖第三方包）。
  - `locales/zh-CN.json`、`locales/en-US.json`：平面 JSON 键值，覆盖 `%...%` 文案与进程提示消息。
  - `README.md`、`README.zh-CN.md`、`CHANGELOG.md`、`LICENSE`（MIT）。
- 仓库根 `tests/test_plugin.py`：仅用于开发验证的模拟 Winc 测试（不进插件目录、不参与打包）。

## main.py 架构
1. **传输层**：`read_message()` 解析 `Content-Length` 头 + 空行 + 精确字节数 JSON body（忽略其他头字段）；`send()` 写 `Content-Length` 分帧并 flush；日志只写 stderr。
2. **请求/通知复用**：`request(method, params)` 分配自增整数 id，发送请求并循环读帧直到匹配 id 的响应；期间收到的通知（`winc/action`、`winc/activeEditorChanged` 等）放入 `deque` 待主循环处理，避免丢消息或重入；错误响应转为携带 `code`/`message` 的异常。
3. **状态**：
   - `locale`、`settings`（来自 `initialize` / `settingsChanged`，默认 `showTerminal: true`）；
   - `workspace`（`{path, remote}` 或 null）与 `folders`（数组，`winc/foldersChanged` 更新）；
   - `active_document`：由 `winc/activeEditorChanged` 更新（非文本标签为 `None`）；`None` 与「尚未收到初始通知」用哨兵区分，未初始化时放行由 `getEditor` 判定。
4. **本地化**：按 `initialize.locale` 精确匹配 → 纯语言标签匹配（`zh*` → zh-CN，其余 en-US）→ en-US；`tr(key)` 缺失时回退 en-US，再回退 key 本身。
5. **消息循环**：处理 `winc/initialize`、`winc/settingsChanged`、`winc/workspaceChanged`、`winc/foldersChanged`、`winc/activeEditorChanged`、`winc/action`、`winc/exit` / EOF 退出；未知通知忽略。

## 动作 `send` 流程
1. 若已知 `active_document` 为 `None`（当前标签不是文本文档），`notify`「当前不是文本编辑器」并返回。
2. `editor = request("winc/getEditor", {"text": False})`；为 null 或（已知 active_document 非空且 `editor.document != active_document`）则提示并返回。
3. 若 `editor.path` 为 null（远程或未保存无路径）：提示暂不支持/无法定位文件。未保存但本地新文件如果 `path` 非空则照常处理。
4. 取 `selections[0]` 计算行范围：`start=sel.start.line`, `end=sel.end.line`；若 `end > start` 且 `sel.end.column == 1` 则 `end -= 1`；`end <= start` → `#L{start}`，否则 `#L{start}-{end}`。
5. 路径：`editor.path` 规范化（`realpath` 不必，仅字符串 normpath），依次与 `workspace.path`、`folders[].path` 比较并计算相对路径（用 `os.path.relpath`，替换 `\` 为 `/`）；不在任何打开文件夹内则使用绝对路径（替换 `\` 为 `/`）。Windows 下若大小写差异用 `os.path.commonpath` 兼容。
6. 文本：`@<path>#L<range>`（单行一个 `#L`）。
7. 终端：`request("winc/listTerminals", {})` → `terminals`；优先 `active == true`；否则若 `len(terminals) == 1` 取唯一终端；否则（0 个或多个无 active）通知「没有活动终端」并返回。
8. `request("winc/pasteTerminalText", {"tab": term["tab"], "text": text, "show": bool(settings.showTerminal)})`；成功可选不打扰（`show=true` 已切到终端）；失败按错误码映射本地化通知（`-32004` 用户动作不可用/请重试、`-32007` 终端已关闭或程序不接受粘贴、`-32010` 缺少权限、其他通用错误 + 错误码），细节写 stderr。
9. 不发送 Enter/换行（文本本身不含尾随换行；`winc/pasteTerminalText` 也会去掉尾部换行）。

## 兼容与限制
- 仅支持本地文件；SSH 远程文档（`path == null`）明确提示暂不支持。
- 该动作要求 Winc 0.4.0+；低版本会在 manifest 校验阶段拒绝 `terminals` 权限。
- 多光标只引用主选区；Vim 可视模式按 `getEditor` 返回的选区正常处理。
- pi 侧读磁盘文件：Winc 未保存的改动不会自动带入（D1 的已知取舍）。
- 不自动按 Enter；Winc 协议本身也不允许插件向终端发送 Enter。

## 运维/回滚
- 开发加载：Winc「设置 → 插件 → 添加插件 → 加载开发插件」选择 `plugins/pi-mention`（或仓库根后选择该插件）；修改 `main.py` 后在插件页「重启进程」或在命令面板执行 “Pi 选区引用: Restart Process”。
- 错误日志：插件页「显示输出」查看 stderr（JSON-RPC 报错细节）。
