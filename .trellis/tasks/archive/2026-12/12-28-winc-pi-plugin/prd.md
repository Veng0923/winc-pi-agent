# PRD：Winc 插件——发送选区到 Pi 终端

## 目标与用户价值
在 Winc 编辑器中框选代码后，用一个动作把选区对应的文件与行号范围，以 Claude Code VS Code 风格（`@xxxx.c#Lxx-xxx`）直接粘贴到 Winc 终端里正在运行的 pi agent 输入框，免去手动复制路径、行号和切换终端的成本。粘贴不自动回车，用户可在 pi 输入框继续写问题后自行提交。

## 背景与证据
- 本目录初始为空目录、非 Git 仓库；本机 Winc 0.4.0（`winc --version`）、pi 已安装（`pi --help`），Python 3 可用。
- Winc 0.4.0 支持 **code 插件**（`plugin.json` 的 `type: "code"` + `main.command`；`winc plugin new --code` 提供 Python 3 模板）。插件进程与 Winc 通过 stdin/stdout 的 JSON-RPC 2.0、LSP 式 `Content-Length` 分帧通信。
- 关键 Winc 能力（来源：`https://winc.si/schema/plugin.schema.json`、`https://niox1337.github.io/winc-plugin-docs/`）：
  - `winc/getEditor {text:false}` 返回当前/最近文本文档的 `document`、`path`、`remote`、`selections`（1-based 行列；主选区在首位，`start`/`end`/`reversed`）；对带磁盘路径的文档需要 `file` 权限（插件只读元数据，不读文件内容）。
  - `winc/listTerminals` 返回窗口内运行中的终端：`tab`、`title`、`active`、`process`（可选）。
  - `winc/pasteTerminalText {tab, text, show}` 把文本粘贴进指定终端且**不按 Enter**；单次调用消耗一次 5 秒内的用户动作许可（`winc/action` 触发正好提供一次）；多行需目标程序开启 bracketed paste；错误码 `-32004`（无/已耗尽用户动作）、`-32007`（终端关闭、程序结束或不接受多行）、`-32010`（缺 `terminals` 权限）。
  - `contributes.keybindings` / `menus` / `buttons` 支持 `main:<plugin id>.<action>`；动作触发时插件收到 `winc/action {action, context}`。菜单 `where` 支持 `editor`、`selection`；按钮 `where` 支持 `toolbar`（仅活动文档有可见按钮时出现）。
  - `winc/initialize` 提供 `locale`、`settings`、`workspace`、`folders`，随后 Winc 会发送 `winc/activeEditorChanged`（活动标签不是文本文档时 `document: null`）。
- 关键 pi 证据：
  - pi 终端默认开启 bracketed paste（`pi-tui` `terminal.ts` 写入 `\x1b[?2004h`），多行粘贴只进入输入框，不提交。
  - pi 交互输入里的 `@` 只是路径补全（插入 `@path`），不会自动展开文件内容；模型需自行用 read 工具读取，且读的是磁盘内容而非 Winc 未保存缓冲。
  - pi 进程名取决于启动方式（wrapper 脚本可能表现为 `pi`/`node`/`.pi-wrapped`），不可靠，故不做进程名自动匹配。

## 已定决策
- D1（用户选 A）：粘贴内容**只发引用**，不带选中文本；不自动回车。
- D2（用户选 B）：**总是发送给当前活动终端**（`listTerminals` 中 `active == true`），不自动匹配 pi、不弹终端选择列表。
- D3（用户选 B）：仅光标（无选区）时引用光标所在行 `@<relpath>#L<line>`；单行选区同样 `#L<line>`；多行选区 `#L<start>-<end>`；多光标只取主选区。
- D4（用户选 A）：触发入口为**编辑器/选区右键菜单 + 快捷键（Ctrl+Alt+K；macOS Cmd+Alt+K）+ 工具栏按钮**。

## 需求
- R1 插件形态：Winc code 插件（`type: "code"`），Python 3 单文件主进程，目录遵循 `plugins/<目录>/plugin.json`，可用「设置 → 插件 → 添加插件 → 加载开发插件」加载；`winc plugin check` 0 错误 0 警告。
- R2 权限与安全：只声明必要权限——`terminals`、`file`（`winc/getEditor` 读带路径文档元数据所需，实际不读不写文件）、启动主进程的 `process`（macOS/Linux `python3`，Windows `python`）；不调用 shell、不读写工作区文件、不自动提交输入。
- R3 触发：右键菜单在 `editor` 与 `selection` 两处显示「发送到 Pi 终端」；快捷键 `ctrl+alt+k`（macOS `cmd+alt+k`）可被用户在 Winc「设置 → 快捷键」重绑；编辑器工具栏按钮（图标 `winc:send`）触发同一动作 `main:<plugin id>.send`。
- R4 引用格式：读取 `winc/getEditor {text:false}` 主选区，计算起始行与选区覆盖的结束行——若 `end.column == 1` 且 `end.line > start.line`，结束行取 `end.line - 1`（不把下一行算入）；`#L<start>-<end>` 当 end > start，否则 `#L<line>`。路径优先取相对当前工作区（或已添加文件夹）的 POSIX 风格相对路径（分隔符 `/`）；不在任何打开文件夹内则用绝对路径（分隔符 `/`）。
- R5 目标终端：`winc/listTerminals` 取 `active == true` 的终端；若没有 active 但恰好只有一个终端则用它；若没有运行中的终端或有多个但无 active，则通知提示「没有活动终端」并中止，不错误粘贴到别的终端。
- R6 粘贴：`winc/pasteTerminalText {tab, text, show}`；`show` 由设置项 `showTerminal`（boolean，默认 `true`）控制，默认把终端面板带到前台并聚焦，方便继续输入。
- R7 错误与边界：非文本标签页/无文本编辑器、无工作区根导致无法计算相对路径时的回退、无活动终端、无权限或粘贴被拒绝（`-32004`/`-32007`/`-32010` 等）都通过 `winc/notify` 给出本地化提示，同时把细节写到 stderr；不得静默失败。
- R8 国际化与文档：`locales/zh-CN.json`、`locales/en-US.json` 覆盖插件名、菜单/按钮/设置标题和全部提示文案，进程按 `winc/initialize.locale` 选择（缺省回退 en-US）；提供 `README.md`、`README.zh-CN.md`、`CHANGELOG.md`、`LICENSE`（含依赖、安装/开发加载、使用与已知限制）。

## 关键决策与取舍
- 只发引用：输入简洁、与 Claude Code VS Code 一致；代价是 pi 需自行读取磁盘文件，Winc 未保存的修改不会自动带入（接受）。
- 总是当前活动终端：行为完全可预测且不打断用户选择；代价是用户需先在终端面板激活目标 pi 终端（接受）。
- 需要声明 `file` 权限：仅为通过 `winc/getEditor` 读取选区行号/路径，插件代码不读写文件。
- 仅光标按所在行引用：符合用户直觉，但与「选中整行」语义相同（接受）。

## 超出范围 / 暂缓
- 不发送选中文本内容、不自动回车提交（Winc 本身也不允许插件按 Enter）。
- 不自动识别 pi 进程、不弹终端选择列表、不记忆上次终端。
- 不支持 SSH 远程文件（`path` 为 null、仅 `remote`）——检测到则提示暂不支持。
- 不发布到 Winc Registry、不做除 zh-CN/en-US 外的本地化。

## Spec 依据
- 无知识库：`.trellis/config.yaml` 无 `knowledge:` 段；目录内无 `starnet_knowledge/`、无 `.gitmodules`。
- Winc 插件规范：`https://winc.si/schema/plugin.schema.json`（与本地下载一致）、`https://niox1337.github.io/winc-plugin-docs/docs/code-plugins/{actions,capabilities,protocol,documents,permissions,manifest}/`、本机 `winc plugin new --code` 模板与 `winc --help`。
- pi 证据：`pi-monorepo/docs/{usage,cli-integration}.md`、`@earendil-works/pi-tui/src/terminal.ts`（bracketed paste）、`dist/modes/interactive`（@ 仅为路径补全）。

## 验收标准
- AC1：`winc plugin check plugins/<目录>` 输出 0 错误 0 警告；`winc plugin pack` 能成功打包（产物放 /tmp，不污染仓库）。
- AC2：模拟 Winc（单元测试）注入 `winc/initialize`、`winc/activeEditorChanged`、`winc/action`，对多行选区（含 `end.column == 1` 边界）、单行选区、仅光标、逆序选区分别发出正确 `@<relpath>#L…` 的 `winc/pasteTerminalText` 请求，且 `tab` 为 active 终端、不发送额外回车。
- AC3：模拟场景覆盖：无活动终端、多个终端但无 active、非文本标签页（`activeEditorChanged {document:null}`）、无工作区根（绝对路径回退）、`pasteTerminalText` 返回 `-32004`/`-32007`/`-32010` 时均有对应本地化 `winc/notify`；zh-CN 与 en-US 文案正确切换。
- AC4：`plugin.json` 声明 `type: "code"`、`>=0.4.0`、`terminals`/`file`/`process` 权限、`main:` 动作的菜单/快捷键/工具栏按钮、`showTerminal` 设置与 `locales` 引用齐全。
- AC5：人工验收步骤写入 README：在 Winc 中加载开发插件并批准权限，在终端启动 pi，框选代码触发动作，pi 输入框出现 `@file#Lx-y` 且光标仍在输入框可编辑，未提交。
