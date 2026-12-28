# Changelog

## 0.1.0

- Initial release: send the current editor selection as `@file#Lstart-end ` (trailing space as a separator) to the active Winc terminal running pi.
- Editor/selection context menu entry, `Ctrl+Alt+K` (`Cmd+Alt+K` on macOS) shortcut and editor toolbar button.
- Cursor-only references the caret line; multi-line selections use a line range that excludes a trailing column-1 line.
- Localized zh-CN / en-US notices and the `showTerminal` setting.
