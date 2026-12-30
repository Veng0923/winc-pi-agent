# Pi 选区引用（veng0923.pi-mention）

把 Winc 编辑器里框选的代码位置，以 Claude Code VS Code 风格的 at-mention 格式（`@文件#L起-止`）直接粘贴到 Winc 终端中正在运行的 pi agent 输入框。

粘贴只把文本放进 pi 输入框，**不会自动按 Enter**；引用末尾会追加一个空格作为间隔，你可以紧接着继续写问题后自行提交。

## 需要的工具

- Winc **0.4.0 或更高版本**（插件使用 `winc/listTerminals` / `winc/pasteTerminalText`，需要 Winc 0.4.0 的终端能力）。
- Python 3（macOS/Linux 使用 `python3`，Windows 使用 `python`）。
- 终端里运行的 pi agent（用于接收引用文本）。

## 安装

### 从 Winc Registry 安装

在 Winc 的插件市场（「设置 → 插件 → 添加插件」）中安装「Pi 选区引用」。Winc 会从本仓库的 GitHub Release 下载对应平台和架构的压缩包，核对大小与 SHA-256 后解压到插件目录的 `.winc-bin`。

### 从本地目录加载（开发模式）

开发插件是就地加载的，Winc 不会下载程序，所以需要先把程序摆到 `.winc-bin`：

```bash
bash scripts/stage.sh
```

1. 打开 Winc 的「设置 → 插件 → 添加插件 → 加载开发插件」。
2. 选择仓库根目录 `winc-pi-agent`（包含 `plugins/pi-mention`），或直接选择 `plugins/pi-mention` 目录。
3. 启用插件并按提示批准权限。

也可以使用命令行检查/打包（先执行 `.winc-bin` 暂存；打包前删掉 `.winc-bin` 可让 ZIP 更小）：

```bash
winc plugin check plugins/pi-mention
winc plugin pack plugins/pi-mention -o /tmp/veng0923.pi-mention-0.1.4.zip
```

### 从打包 ZIP 安装

在「设置 → 插件 → 添加插件 → 选择 ZIP 压缩包」中选择上一步生成的 ZIP。

## 使用

1. 在 Winc 终端里启动 `pi`，并让该终端成为终端面板中的**当前活动终端**（点击它的终端标签）。
2. 在编辑器中框选代码（或不选择，只把光标放在某行），然后通过以下任一方式触发「发送到 Pi 终端」：
   - 编辑器 / 选区右键菜单；
   - 快捷键 `Ctrl+Alt+K`（macOS 为 `Cmd+Alt+K`，可在「设置 → 快捷键」中重绑）。
3. pi 输入框会出现引用，例如 `@src/foo.c#L10-20 `（末尾带一个空格），停在输入框等待你继续输入并按 Enter。

### 引用格式

| 场景 | 发送内容 |
| --- | --- |
| 框选第 10–20 行（跨多行） | `@src/foo.c#L10-20` |
| 框选单行或只把光标放在第 10 行 | `@src/foo.c#L10` |
| 选区结束在下一行第 1 列 | 不包含那一行（第 10 行到第 11 行末 → `#L10-11`） |
| 文件在当前工作区 / 已添加文件夹内 | 相对路径，分隔符统一为 `/` |
| 文件不在任何打开文件夹内 | 绝对路径 |

多光标时只取主选区。引用文本末尾始终附加一个空格，方便直接继续输入问题（空格不是路径/行号的一部分）。引用不在任何打开文件夹内的文件需要批准插件的 `file` 权限（`scope: all`）。

### 目标终端规则

插件**总是发送给当前活动终端**（不自动识别 pi 进程、不弹出终端列表）：

- 若存在活动终端，发送给它；
- 若没有活动终端但只有一个运行中的终端，发送给这个唯一终端；
- 若没有运行中的终端，或存在多个终端但没有活动终端，会弹出通知提示你先激活目标终端。

### 设置

- **发送后显示终端**（`showTerminal`，默认开启）：发送后把终端面板带到前台并聚焦目标终端。关闭后只在后台粘贴，不抢占焦点。

## 权限说明

- `terminals`：列出终端并向终端粘贴文本（功能必需）。
- `file`（`scope: all`）：`winc/getEditor` 读取带磁盘路径文档的路径与选区行号时需要，覆盖工作区及已添加文件夹外可访问的文件。该范围涵盖本机及已连接工作区主机上插件可访问的文件；**插件本身不读取也不写入任何文件内容。** 升级到 0.1.3 后权限范围从工作区扩大到所有可访问文件，Winc 可能要求重新批准 `file` 权限。
- `process`（`python3` / `python`）：启动本插件的 Python 主进程。

## 数据说明

- **读取**：`winc/getEditor {text: false}` 返回的编辑器元数据（文档路径、工作区/已添加文件夹路径、选区行列号，不含文本内容），终端列表与活动终端标签，插件设置 `showTerminal`，以及界面语言。不读写任何文件内容。
- **保存**：不保存任何数据。插件不写文件、不在请求之间保留状态、不创建缓存；仅有少量诊断信息写入 `stderr` 供 Winc 日志使用。
- **发送**：只通过 `winc/pasteTerminalText` 把 `@路径#L起-止 ` 引用文本粘贴到当前活动的 Winc 终端，除此之外不发送任何内容；不发起网络请求，也不向任何外部服务上传数据。

## 已知限制

- 只发送 `@文件#L行号` 引用，**不发送选中文本内容**。pi 交互输入里的 `@` 只是路径补全，不会自动展开文件内容，模型需要自己用 read 工具读取；因此 Winc 中**未保存的修改不会被 pi 读到**。
- 不会自动按 Enter 提交（Winc 终端粘贴接口本身也不发送 Enter）。
- 不支持 SSH 远程文件（检测到会提示暂不支持）。
- 仅支持 zh-CN / en-US 界面文案。

## 手动验收步骤

1. 按上文加载并启用插件，批准 `terminals`、`file` 与 Python 权限。
2. 打开一个工作区（例如本仓库），在 Winc 终端里运行 `pi`，保持该终端为活动终端。
3. 打开一个源文件，框选多行，在编辑器 / 选区右键菜单中选择「发送到 Pi 终端」（也可按 `Ctrl+Alt+K`，macOS 为 `Cmd+Alt+K`）。
4. 确认 pi 输入框出现 `@相对路径#L起-止 `（末尾带一个空格），光标停在输入框，尚未提交。
5. 只把光标放在某行再触发，确认出现 `@相对路径#L行号 `（末尾带一个空格）。
6. 切换到图片等非文本标签页再触发（右键菜单或快捷键），确认出现错误提示而不是粘贴旧文件。
7. 关闭所有终端后触发，确认提示「没有运行中的终端」。

## 开发与测试

仓库根目录运行：

```bash
python3 -m unittest discover -s tests -v
bash scripts/stage.sh
winc plugin check plugins/pi-mention
```

`scripts/stage.sh` 会把 `main.py` 与 `locales/` 复制到 `plugins/pi-mention/.winc-bin`（已被 git 忽略），内容与发布压缩包一致。发布工作流 `.github/workflows/release.yml` 在推送 `v*` 标签时从本源码构建六个 `pi-mention-<平台>-<架构>.zip`，发布到 GitHub Release；清单中记录它们的 URL、SHA-256 与大小。

`tests/test_plugin.py` 会以子进程方式启动 `main.py`，通过真实的 `Content-Length` 分帧协议模拟 Winc 的 `winc/initialize`、`winc/activeEditorChanged`、`winc/action`、`winc/getEditor`、`winc/listTerminals` 与 `winc/pasteTerminalText`。
