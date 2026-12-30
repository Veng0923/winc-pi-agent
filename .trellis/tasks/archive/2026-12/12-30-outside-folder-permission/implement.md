# Implement：项目外文件权限与提示修正

- [x] 1. 更新 `plugins/pi-mention/plugin.json`：`permissions` 的 `"file"` → `{"kind":"file","scope":"all"}`；`version` `0.1.2` → `0.1.3`。
- [x] 2. 更新 `locales/zh-CN.json` 与 `locales/en-US.json` 的 `error.file-permission` 文案，准确说明文件权限未批准或文件不在授权范围，避免让用户重复批准。
- [x] 3. 更新 `README.md`、`README.zh-CN.md`：权限说明写明 `file` 为 `scope: all` 且仅用于 `winc/getEditor` 元数据；引用格式表/已知限制口径一致；打包示例版本号改为 `0.1.3`。
- [x] 4. 更新 `CHANGELOG.md` 新增 `0.1.3` 条目（权限范围、提示文案、文档）。
- [x] 5. 更新 `tests/test_plugin.py` 权限断言为 `{kind: "file", scope: "all"}`；运行 `python3 -m unittest discover -s tests -v` 确认其余行为测试通过。
- [x] 6. 运行 `python3 scripts/package.py --update-manifest` 更新 `main.binaries`（v0.1.3 URL/sha256/size），再运行 `python3 scripts/package.py -o /tmp/pi-mention-verify --verify`、`winc plugin check plugins/pi-mention`、`bash scripts/pack.sh -o /tmp/pi-mention-pack`。
- [x] 7. 收尾：`task.py ensure-docs`、按需 `task.py archive 12-30-outside-folder-permission`、按 `trellis-commit` 流程提交（不提交临时产物）。

## 验证命令
```bash
python3 -m unittest discover -s tests -v
python3 scripts/package.py --update-manifest
python3 scripts/package.py -o /tmp/pi-mention-verify --verify
winc plugin check plugins/pi-mention
bash scripts/pack.sh -o /tmp/pi-mention-pack
```

## 风险与回滚
- 风险：Winc 0.4.0 更新插件时因权限 scope 变化需要用户重新批准 file 权限；README 应说明授权范围。
- 风险：`plugin.json` 的 binaries 摘要必须与源码归档一致，改完 `main.py` 或 `locales/` 后务必重新 `--update-manifest` 并跑测试。
- 回滚点：`plugin.json` 权限对象可回退为 `"file"` 并恢复 README 限制说明；本任务不修改 `main.py` 路径逻辑，回滚面小。
