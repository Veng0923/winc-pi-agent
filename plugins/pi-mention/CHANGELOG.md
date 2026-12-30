# Changelog

## 0.1.4

- Remove the editor toolbar send button and its localized label.

## 0.1.3

- Request the `file` permission with `scope: all` so files outside the workspace and added folders can be referenced by absolute path.
- Clarify the file-permission error notice to mention both an unapproved permission and a file outside the granted scope.
- Document the `file` permission scope in English and Chinese.

## 0.1.2

- Rename the plugin ID from `pi.mention` to `veng0923.pi-mention` and the action command to `main:veng0923.pi-mention.send`, using the author's own namespace.
- Update the diagnostic log prefix and license holder accordingly.

## 0.1.1

- Package the plugin program (`main.py` and `locales/`) as per-platform archives built by GitHub Actions and published in the repository's GitHub Release.
- Declare `main.binaries` so Winc downloads the archives into `.winc-bin` on install and update; `main.command` now starts `${plugin:dir}/.winc-bin/main.py`.
- Document the data the plugin reads, stores and sends.
- Development loading now requires staging the program into `.winc-bin` with `scripts/stage.sh`.

## 0.1.0

- Initial release: send the current editor selection as `@file#Lstart-end ` (trailing space as a separator) to the active Winc terminal running pi.
- Editor/selection context menu entry, `Ctrl+Alt+K` (`Cmd+Alt+K` on macOS) shortcut and editor toolbar button.
- Cursor-only references the caret line; multi-line selections use a line range that excludes a trailing column-1 line.
- Localized zh-CN / en-US notices and the `showTerminal` setting.
