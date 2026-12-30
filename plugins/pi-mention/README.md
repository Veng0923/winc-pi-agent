# Pi Selection Mention (veng0923.pi-mention)

Send the code location selected in Winc to the prompt of a pi agent running in a Winc terminal, using a Claude Code VS Code style at-mention reference (`@file#Lstart-end`).

The plugin only pastes the reference into the pi input box. It **never presses Enter**, and it appends a single trailing space as a separator, so you can start typing your question right away and submit it yourself.

## Requirements

- Winc **0.4.0 or later** (uses `winc/listTerminals` / `winc/pasteTerminalText`, available since Winc 0.4.0).
- Python 3 (`python3` on macOS/Linux, `python` on Windows).
- A pi agent running in a Winc terminal.

## Install

### From the Winc Registry

Install **Pi Selection Mention** from Winc's plugin marketplace (**Settings → Plugins → Add Plugin**). Winc downloads the archive for your platform and architecture from this repository's GitHub Release, verifies its size and SHA-256, and extracts it into the plugin folder's `.winc-bin`.

### Load from a local folder (development)

A development plugin is loaded in place and Winc downloads nothing, so stage the program into `.winc-bin` first:

```bash
bash scripts/stage.sh
```

1. Open Winc's **Settings → Plugins → Add Plugin → Load Development Plugin**.
2. Choose the repository root `winc-pi-agent` (which contains `plugins/pi-mention`), or choose `plugins/pi-mention` directly.
3. Enable the plugin and approve the requested permissions.

You can also check and pack it from the command line (stage `.winc-bin` first, or delete it before packing so the ZIP stays small):

```bash
winc plugin check plugins/pi-mention
winc plugin pack plugins/pi-mention -o /tmp/veng0923.pi-mention-0.1.4.zip
```

### Install from a ZIP

Use **Settings → Plugins → Add Plugin → Choose ZIP Archive** and select the ZIP built above.

## Usage

1. Start `pi` in a Winc terminal and make that terminal the **active terminal** in the terminal panel (click its terminal tab).
2. In the editor, select some code (or place the cursor on a line), then trigger **Send to Pi Terminal** via any of:
   - the editor / selection context menu;
   - the shortcut `Ctrl+Alt+K` (macOS `Cmd+Alt+K`, rebindable in **Settings → Keybindings**).
3. The pi input box receives the reference followed by a trailing space, for example `@src/foo.c#L10-20 `, leaving it ready for you to type the rest and press Enter.

### Reference format

| Situation | Pasted text |
| --- | --- |
| Lines 10–20 selected | `@src/foo.c#L10-20` |
| Single line selected, or cursor only on line 10 | `@src/foo.c#L10` |
| Selection ends at column 1 of the next line | That line is excluded (lines 10–11 → `#L10-11`) |
| File inside the workspace / an added folder | Relative path with `/` separators |
| File outside all open folders | Absolute path |

With multiple cursors only the primary selection is used. A single trailing space is always appended to the pasted text so you can keep typing your question; the space is not part of the path or line range. Referencing files outside all open folders requires the plugin's `file` permission with `scope: all` to be approved.

### Target terminal rules

The plugin **always sends to the active terminal** (it does not detect pi by process name and never shows a terminal picker):

- If an active terminal exists, it is used.
- If there is no active terminal but exactly one running terminal, that one is used.
- If no terminal is running, or there are several terminals and none is active, a notice asks you to activate the target terminal first.

### Settings

- **Show terminal after sending** (`showTerminal`, default on): brings the terminal panel to the front and focuses the target terminal after sending. Turn it off to paste in the background.

## Permissions

- `terminals`: list terminals and paste text into them (required).
- `file` (`scope: all`): required by `winc/getEditor` to read the path and selection lines of documents with a disk path, including accessible files outside the workspace and added folders. The scope covers accessible files on this machine and the connected workspace host; **the plugin never reads or writes file contents.** Upgrading to 0.1.3 widens the scope from the workspace to all accessible files, so Winc may ask you to approve the `file` permission again.
- `process` (`python3` / `python`): start the plugin's Python main process.

## Data

- **Reads**: the editor metadata returned by `winc/getEditor {text: false}` (document path, workspace-relative folder paths, selection line and column numbers but not the text), the language of the terminal list and the active terminal tab, `showTerminal` from the plugin settings, and the interface locale. It never reads or writes file contents.
- **Stores**: nothing. The plugin writes no files, keeps no state between requests, and creates no cache. Only short diagnostics go to `stderr` for the Winc log.
- **Sends**: the `@path#Lstart-end ` reference to the active Winc terminal through `winc/pasteTerminalText`, and that is all. The plugin makes no network requests and sends nothing to any external service.

## Known limitations

- Only the `@file#L…` reference is sent, **not the selected text**. In pi's interactive input, `@` is just path completion and does not expand file contents, so the model has to read the file itself; **unsaved changes in Winc are not included**.
- Enter is never pressed (the Winc terminal paste API does not send Enter either).
- SSH remote files are not supported yet (the plugin shows a notice).
- Only zh-CN / en-US interface text is provided.

## Manual acceptance steps

1. Load and enable the plugin as described above, approving the `terminals`, `file` and Python permissions.
2. Open a workspace (for example this repository), run `pi` in a Winc terminal, and keep that terminal active.
3. Open a source file, select multiple lines, and choose **Send to Pi Terminal** from the editor / selection context menu (or press `Ctrl+Alt+K`; macOS `Cmd+Alt+K`).
4. Verify the pi input box shows `@relative/path#Lstart-end ` (with a trailing space), keeps focus there, and has not been submitted.
5. Put the cursor on a single line and trigger again; verify `@relative/path#Lline ` (with a trailing space).
6. Switch to a non-text tab (such as an image) and trigger from the context menu or shortcut; verify an error notice appears instead of pasting a stale file.
7. Close all terminals and trigger; verify the "No terminal is running" notice.

## Development and tests

From the repository root:

```bash
python3 -m unittest discover -s tests -v
bash scripts/stage.sh
winc plugin check plugins/pi-mention
```

`scripts/stage.sh` copies `main.py` and `locales/` into `plugins/pi-mention/.winc-bin` (git-ignored), mirroring what the release archives contain. The release workflow `.github/workflows/release.yml` builds the six `pi-mention-<platform>-<arch>.zip` archives from this source on a `v*` tag push, publishes them in the GitHub Release, and the manifest records their URL, SHA-256 and size.

`tests/test_plugin.py` launches `main.py` as a subprocess and simulates Winc's `winc/initialize`, `winc/activeEditorChanged`, `winc/action`, `winc/getEditor`, `winc/listTerminals` and `winc/pasteTerminalText` over the real Content-Length framed protocol.
