# Implement：执行清单

- [x] 1. 建立仓库布局：`plugins/pi-mention/`（`plugin.json`、`main.py`、`locales/{zh-CN,en-US}.json`、`README.md`、`README.zh-CN.md`、`CHANGELOG.md`、`LICENSE`）与 `tests/test_plugin.py`。
- [x] 2. 编写 `plugin.json`：manifest 字段、权限（process python3/python、terminals、file）、`main.command` 平台映射、action `main:pi.mention.send` 的 menus/keybindings/buttons、`showTerminal` 设置。
- [x] 3. 实现 `main.py`：
  - [x] Content-Length 分帧读写 + stderr 日志；
  - [x] `request()` 同步等待响应并缓冲期间通知；主循环处理 initialize/settingsChanged/workspaceChanged/foldersChanged/activeEditorChanged/action/exit；
  - [x] locale 加载与 `tr()` 回退；
  - [x] 引用文本生成（选区行范围、end.column==1 边界、相对路径/绝对路径、`/` 分隔符）；
  - [x] 活动终端选择（active → 唯一终端 → 报错）与 `pasteTerminalText`，错误码映射到本地化 notify。
- [x] 4. 编写 locales 文案（菜单/按钮/设置/插件名/全部错误与提示）。
- [x] 5. 编写模拟 Winc 的 `tests/test_plugin.py`（启动子进程走真实分帧协议）覆盖：多行选区、end.column==1、单行选区、仅光标、逆序选区、相对/绝对路径、无 active 终端、多终端无 active、非文本标签、paste 错误码、locale 切换。
- [x] 6. 编写 README（中英）、CHANGELOG、LICENSE（MIT），含安装/开发加载、使用、快捷键重绑、已知限制与人工验收步骤。
- [x] 7. 验证：
  - `python3 -m unittest discover -s tests -v`
  - `winc plugin check plugins/pi-mention`
  - `winc plugin pack plugins/pi-mention -o /tmp/pi-mention-0.1.0.zip`（不落仓库）

## 验证命令
```bash
python3 -m unittest discover -s tests -v
winc plugin check plugins/pi-mention
winc plugin pack plugins/pi-mention -o /tmp/pi-mention-0.1.0.zip
```

## 风险文件 / 回滚点
- `main.py` 的 JSON-RPC 分帧与请求复用最易出错：先跑通模拟 Winc 测试再接 GUI。
- `plugin.json` 权限/清单校验严格（`winc plugin check` 为准），错误会阻止加载。
- 行号边界（`end.column == 1`）与 Windows 路径分隔符需单测覆盖。
- 回滚：仓库为新增内容，无历史代码需要回滚；出问题直接删除 `plugins/pi-mention` 或在 Winc 中禁用插件。

## start 前复查
- 用户已确认 D1–D4；最终规划摘要待用户明确批准后才运行 `task.py start` 并编码。

## 完成记录
- 2026-12-28：已实现 `plugins/pi-mention/`（`plugin.json`、`main.py`、`locales/zh-CN.json`、`locales/en-US.json`、`README.md`、`README.zh-CN.md`、`CHANGELOG.md`、`LICENSE`）与 `tests/test_plugin.py`（29 个模拟 Winc 协议测试）。
- 验证结果：`python3 -m unittest discover -s tests` 29 passed；`winc plugin check plugins/pi-mention` 0 错误 0 警告；`winc plugin pack plugins/pi-mention -o /tmp/pi-mention-0.1.0.zip` 打包 8 个文件成功（临时 zip 已删除）。
- 真实 Winc GUI + pi 的人工验收步骤已写入 README，待用户在桌面环境中执行。
