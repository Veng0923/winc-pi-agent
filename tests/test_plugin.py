#!/usr/bin/env python3
"""Protocol-level tests for the veng0923.pi-mention Winc plugin using a fake Winc process."""

import hashlib
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_DIR = ROOT / "plugins" / "pi-mention"
MAIN = PLUGIN_DIR / "main.py"

LOCALES = {
    tag: json.loads((PLUGIN_DIR / "locales" / (tag + ".json")).read_text(encoding="utf-8"))
    for tag in ("en-US", "zh-CN")
}


class FrameReader(object):
    def __init__(self, stream):
        self.stream = stream
        self.queue = queue.Queue()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _read_exact(self, count):
        data = b""
        while len(data) < count:
            chunk = self.stream.read(count - len(data))
            if not chunk:
                return None
            data += chunk
        return data

    def _run(self):
        try:
            while True:
                headers = {}
                while True:
                    line = self.stream.readline()
                    if not line:
                        self.queue.put(None)
                        return
                    if line in (b"\r\n", b"\n"):
                        break
                    name, sep, value = line.partition(b":")
                    if sep:
                        headers[name.strip().lower()] = value.strip()
                length = int(headers[b"content-length"])
                body = self._read_exact(length)
                if body is None:
                    self.queue.put(None)
                    return
                self.queue.put(json.loads(body.decode("utf-8")))
        except Exception as exc:  # pragma: no cover - defensive
            self.queue.put(("error", repr(exc)))

    def get(self, timeout):
        item = self.queue.get(timeout=timeout)
        if isinstance(item, tuple) and item and item[0] == "error":
            raise AssertionError("reader error: %s" % (item[1],))
        return item


class PluginProcess(object):
    def __init__(self, main=MAIN):
        self.proc = subprocess.Popen(
            [sys.executable, str(main)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
        )
        self.reader = FrameReader(self.proc.stdout)
        self.stderr = ""

    def _write(self, message):
        body = json.dumps(message, ensure_ascii=False).encode("utf-8")
        self.proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
        self.proc.stdin.flush()

    def send(self, method, params):
        self._write({"jsonrpc": "2.0", "method": method, "params": params})

    def reply(self, msg_id, result=None, error=None):
        message = {"jsonrpc": "2.0", "id": msg_id}
        if error is not None:
            message["error"] = error
        else:
            message["result"] = result
        self._write(message)

    def close(self):
        try:
            self.proc.stdin.close()
        except Exception:
            pass
        try:
            self.proc.wait(timeout=3)
        except Exception:
            self.proc.kill()
            self.proc.wait(timeout=3)
        try:
            self.stderr = self.proc.stderr.read().decode("utf-8", "replace")
        except Exception:
            self.stderr = ""
        try:
            self.proc.stdout.close()
            self.proc.stderr.close()
        except Exception:
            pass


class ScenarioResult(object):
    def __init__(self, requests, notifications, stderr):
        self.requests = requests
        self.notifications = notifications
        self.stderr = stderr

    def methods(self):
        return [method for method, _ in self.requests]

    def paste_requests(self):
        return [params for method, params in self.requests if method == "winc/pasteTerminalText"]


def run_scenario(
    *,
    main=MAIN,
    locale="en-US",
    settings=None,
    workspace=None,
    folders=None,
    active_document=1,
    send_active=True,
    get_editor=None,
    get_editor_error=None,
    terminals=None,
    terminal_request_error=None,
    paste_error=None,
    before_action=None,
    action="send",
    context_path=None,
):
    proc = PluginProcess(main)
    requests = []
    notifications = []
    init_settings = dict(settings) if settings is not None else {"showTerminal": True}
    try:
        proc.send(
            "winc/initialize",
            {
                "protocol": 1,
                "version": "0.4.0",
                "plugin": "veng0923.pi-mention",
                "locale": locale,
                "settings": init_settings,
                "workspace": workspace if workspace is not None else {"path": "/work", "remote": None},
                "folders": folders if folders is not None else [],
                "window": 1,
                "capabilities": {
                    "revision": 47,
                    "limits": {
                        "interactionSeconds": 5,
                        "terminalPaste": 65536,
                        "message": 1048576,
                    },
                },
            },
        )
        if send_active:
            proc.send("winc/activeEditorChanged", {"document": active_document})
        if before_action is not None:
            before_action(proc)
        action_context = {"source": "key", "target": "editor"}
        if context_path is not None:
            action_context["path"] = context_path
        proc.send("winc/action", {"action": action, "context": action_context})

        deadline = time.time() + 5.0
        last_activity = time.time()
        while time.time() < deadline:
            try:
                message = proc.reader.get(timeout=0.2)
            except queue.Empty:
                if time.time() - last_activity >= 0.2:
                    break
                continue
            if message is None:
                break
            last_activity = time.time()
            if "method" in message and message.get("id") is None:
                if message.get("method") == "winc/notify":
                    notifications.append(message.get("params") or {})
                continue
            if "method" in message and message.get("id") is not None:
                method = message["method"]
                params = message.get("params") or {}
                msg_id = message["id"]
                requests.append((method, params))
                if method == "winc/getEditor":
                    if get_editor_error is not None:
                        proc.reply(msg_id, error=get_editor_error)
                    else:
                        proc.reply(msg_id, result=get_editor)
                elif method == "winc/listTerminals":
                    if terminal_request_error is not None:
                        proc.reply(msg_id, error=terminal_request_error)
                    else:
                        proc.reply(msg_id, result={"terminals": terminals if terminals is not None else []})
                elif method == "winc/pasteTerminalText":
                    if paste_error is not None:
                        proc.reply(msg_id, error=paste_error)
                    else:
                        proc.reply(msg_id, result={})
                else:
                    proc.reply(msg_id, error={"code": -32601, "message": "Method not found"})
    finally:
        proc.close()
    return ScenarioResult(requests, notifications, proc.stderr)


def editor_fixture(
    path="/work/src/foo.c",
    selections=None,
    document=1,
    remote=None,
    name="foo.c",
):
    return {
        "document": document,
        "revision": 7,
        "name": name,
        "path": path,
        "remote": remote,
        "language": "c",
        "readOnly": False,
        "modified": False,
        "selections": selections
        if selections is not None
        else [
            {
                "start": {"line": 10, "column": 3},
                "end": {"line": 12, "column": 1},
                "reversed": False,
            }
        ],
        "vim": None,
    }


def selection(start_line, start_col, end_line, end_col, reversed_=False):
    return [
        {
            "start": {"line": start_line, "column": start_col},
            "end": {"line": end_line, "column": end_col},
            "reversed": reversed_,
        }
    ]


ACTIVE_TERMINAL = [{"tab": 7, "title": "pi", "active": True, "process": "pi"}]


def message_text(tag, key, **kwargs):
    return LOCALES[tag][key].format(**kwargs)


class PiMentionPluginTests(unittest.TestCase):
    def assert_single_paste(self, result, expected_text, tab=7, show=True):
        self.assertEqual(result.notifications, [], result.stderr)
        self.assertEqual(
            result.methods(),
            ["winc/getEditor", "winc/listTerminals", "winc/pasteTerminalText"],
            result.stderr,
        )
        self.assertEqual(result.requests[0][1], {"text": False})
        self.assertEqual(
            result.paste_requests(),
            [{"tab": tab, "text": expected_text, "show": show}],
        )
        self.assertNotIn("\n", expected_text)
        self.assertTrue(expected_text.endswith(" "))

    def test_multiline_selection_excludes_next_line(self):
        result = run_scenario(
            get_editor=editor_fixture(selections=selection(10, 3, 12, 1)),
            terminals=ACTIVE_TERMINAL,
        )
        self.assert_single_paste(result, "@src/foo.c#L10-11 ")

    def test_multiline_selection_includes_end_line(self):
        result = run_scenario(
            get_editor=editor_fixture(selections=selection(10, 3, 12, 5)),
            terminals=ACTIVE_TERMINAL,
        )
        self.assert_single_paste(result, "@src/foo.c#L10-12 ")

    def test_single_line_selection(self):
        result = run_scenario(
            get_editor=editor_fixture(selections=selection(10, 3, 10, 8)),
            terminals=ACTIVE_TERMINAL,
        )
        self.assert_single_paste(result, "@src/foo.c#L10 ")

    def test_cursor_only_references_caret_line(self):
        result = run_scenario(
            get_editor=editor_fixture(selections=selection(15, 5, 15, 5)),
            terminals=ACTIVE_TERMINAL,
        )
        self.assert_single_paste(result, "@src/foo.c#L15 ")

    def test_reversed_selection_still_uses_ordered_range(self):
        result = run_scenario(
            get_editor=editor_fixture(
                selections=[
                    {
                        "start": {"line": 10, "column": 3},
                        "end": {"line": 14, "column": 2},
                        "reversed": True,
                    }
                ]
            ),
            terminals=ACTIVE_TERMINAL,
        )
        self.assert_single_paste(result, "@src/foo.c#L10-14 ")

    def test_only_primary_selection_is_used(self):
        selections = selection(20, 1, 22, 4) + selection(10, 1, 12, 4)
        result = run_scenario(
            get_editor=editor_fixture(selections=selections),
            terminals=ACTIVE_TERMINAL,
        )
        self.assert_single_paste(result, "@src/foo.c#L20-22 ")

    def test_file_outside_workspace_uses_absolute_path(self):
        result = run_scenario(
            get_editor=editor_fixture(
                path="/other/x.c",
                selections=selection(3, 1, 4, 2),
                name="x.c",
            ),
            terminals=ACTIVE_TERMINAL,
        )
        self.assert_single_paste(result, "@/other/x.c#L3-4 ")

    def test_added_folder_gives_relative_path(self):
        result = run_scenario(
            workspace={"path": "/work", "remote": None},
            folders=[{"path": "/work/docs", "remote": None}],
            get_editor=editor_fixture(
                path="/work/docs/guide/a.md",
                selections=selection(1, 1, 2, 1),
                name="a.md",
            ),
            terminals=ACTIVE_TERMINAL,
        )
        self.assert_single_paste(result, "@docs/guide/a.md#L1 ")

    def test_null_workspace_uses_absolute_path(self):
        result = run_scenario(
            get_editor=editor_fixture(selections=selection(1, 1, 2, 2)),
            terminals=ACTIVE_TERMINAL,
            before_action=lambda proc: proc.send("winc/workspaceChanged", None),
        )
        self.assert_single_paste(result, "@/work/src/foo.c#L1-2 ")

    def test_no_terminal_reports_error(self):
        result = run_scenario(get_editor=editor_fixture(), terminals=[])
        self.assertEqual(result.paste_requests(), [])
        self.assertEqual(
            [n.get("message") for n in result.notifications],
            [message_text("en-US", "error.no-terminal")],
        )
        self.assertEqual(result.notifications[0].get("level"), "error")

    def test_multiple_inactive_terminals_report_error(self):
        result = run_scenario(
            get_editor=editor_fixture(),
            terminals=[
                {"tab": 1, "title": "shell", "active": False},
                {"tab": 2, "title": "pi", "active": False},
            ],
        )
        self.assertEqual(result.paste_requests(), [])
        self.assertEqual(
            [n.get("message") for n in result.notifications],
            [message_text("en-US", "error.no-active-terminal")],
        )

    def test_single_inactive_terminal_is_used(self):
        result = run_scenario(
            get_editor=editor_fixture(),
            terminals=[{"tab": 3, "title": "pi", "active": False}],
        )
        self.assert_single_paste(result, "@src/foo.c#L10-11 ", tab=3)

    def test_show_terminal_setting_false(self):
        result = run_scenario(
            settings={"showTerminal": False},
            get_editor=editor_fixture(),
            terminals=ACTIVE_TERMINAL,
        )
        self.assert_single_paste(result, "@src/foo.c#L10-11 ", show=False)

    def test_settings_and_workspace_updates_are_applied(self):
        def before(proc):
            proc.send("winc/settingsChanged", {"settings": {"showTerminal": False}})
            proc.send("winc/workspaceChanged", {"path": "/work/src", "remote": None})
            proc.send("winc/activeEditorChanged", {"document": 1})

        result = run_scenario(
            get_editor=editor_fixture(),
            terminals=ACTIVE_TERMINAL,
            before_action=before,
        )
        self.assert_single_paste(result, "@foo.c#L10-11 ", show=False)

    def test_non_text_tab_reports_error_before_reading(self):
        result = run_scenario(
            active_document=None,
            get_editor=editor_fixture(),
            terminals=ACTIVE_TERMINAL,
        )
        self.assertEqual(result.requests, [])
        self.assertEqual(
            [n.get("message") for n in result.notifications],
            [message_text("en-US", "error.no-editor")],
        )

    def test_action_context_path_detects_non_text_tab_before_active_notice(self):
        result = run_scenario(
            send_active=False,
            get_editor=editor_fixture(document=1, path="/work/src/foo.c"),
            terminals=ACTIVE_TERMINAL,
            action="send",
            context_path="/work/image.png",
        )
        self.assertEqual(result.methods(), ["winc/getEditor"], result.methods())
        self.assertEqual(
            [n.get("message") for n in result.notifications],
            [message_text("en-US", "error.no-editor")],
        )

    def test_stale_active_document_reports_error(self):
        result = run_scenario(
            active_document=99,
            get_editor=editor_fixture(document=1),
            terminals=ACTIVE_TERMINAL,
        )
        self.assertEqual(
            result.methods(), ["winc/getEditor"], result.methods()
        )
        self.assertEqual(
            [n.get("message") for n in result.notifications],
            [message_text("en-US", "error.no-editor")],
        )

    def test_missing_editor_result(self):
        result = run_scenario(get_editor=None, terminals=ACTIVE_TERMINAL)
        self.assertEqual(
            [n.get("message") for n in result.notifications],
            [message_text("en-US", "error.no-document")],
        )

    def test_remote_document_reports_unsupported(self):
        result = run_scenario(
            get_editor=editor_fixture(
                path=None,
                remote={"host": "box", "path": "/srv/foo.c"},
            ),
            terminals=ACTIVE_TERMINAL,
        )
        self.assertEqual(
            [n.get("message") for n in result.notifications],
            [message_text("en-US", "error.remote")],
        )

    def test_unsaved_document_reports_error(self):
        result = run_scenario(
            get_editor=editor_fixture(path=None),
            terminals=ACTIVE_TERMINAL,
        )
        self.assertEqual(
            [n.get("message") for n in result.notifications],
            [message_text("en-US", "error.unsaved")],
        )

    def test_empty_selections_reports_error(self):
        result = run_scenario(
            get_editor=editor_fixture(selections=[]),
            terminals=ACTIVE_TERMINAL,
        )
        self.assertEqual(
            [n.get("message") for n in result.notifications],
            [message_text("en-US", "error.no-selection")],
        )

    def test_paste_error_codes_map_to_messages(self):
        cases = [
            (-32004, "error.user-action"),
            (-32007, "error.paste-rejected"),
            (-32010, "error.permission"),
        ]
        for code, key in cases:
            with self.subTest(code=code):
                result = run_scenario(
                    get_editor=editor_fixture(),
                    terminals=ACTIVE_TERMINAL,
                    paste_error={"code": code, "message": "refused"},
                )
                self.assertEqual(
                    [n.get("message") for n in result.notifications],
                    [message_text("en-US", key)],
                )
        with self.subTest(code="other"):
            result = run_scenario(
                get_editor=editor_fixture(),
                terminals=ACTIVE_TERMINAL,
                paste_error={"code": -32602, "message": "bad text"},
            )
            self.assertEqual(
                [n.get("message") for n in result.notifications],
                [message_text("en-US", "error.generic", message="bad text")],
            )

    def test_get_editor_permission_error_uses_file_permission_message(self):
        result = run_scenario(
            get_editor_error={"code": -32010, "message": "no file permission"},
            terminals=ACTIVE_TERMINAL,
        )
        self.assertEqual(
            [n.get("message") for n in result.notifications],
            [message_text("en-US", "error.file-permission")],
        )

    def test_list_terminals_error_reports_request_failure(self):
        result = run_scenario(
            get_editor=editor_fixture(),
            terminal_request_error={"code": -32006, "message": "workspace changed"},
        )
        self.assertEqual(
            [n.get("message") for n in result.notifications],
            [message_text("en-US", "error.request", message="workspace changed")],
        )

    def test_zh_cn_locale(self):
        result = run_scenario(
            locale="zh-CN",
            get_editor=editor_fixture(),
            terminals=[],
        )
        self.assertEqual(
            [n.get("message") for n in result.notifications],
            [message_text("zh-CN", "error.no-terminal")],
        )

    def test_zh_hant_locale_falls_back_to_zh_cn(self):
        result = run_scenario(
            locale="zh-Hant",
            get_editor=editor_fixture(),
            terminals=[],
        )
        self.assertEqual(
            [n.get("message") for n in result.notifications],
            [message_text("zh-CN", "error.no-terminal")],
        )

    def test_unknown_locale_falls_back_to_en_us(self):
        result = run_scenario(
            locale="fr-FR",
            get_editor=editor_fixture(),
            terminals=[],
        )
        self.assertEqual(
            [n.get("message") for n in result.notifications],
            [message_text("en-US", "error.no-terminal")],
        )

    def test_other_action_is_ignored(self):
        result = run_scenario(
            get_editor=editor_fixture(),
            terminals=ACTIVE_TERMINAL,
            action="something-else",
        )
        self.assertEqual(result.requests, [])
        self.assertEqual(result.notifications, [])

    def test_staged_layout_runs_from_winc_bin(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / ".winc-bin"
            target.mkdir()
            shutil.copy(MAIN, target / "main.py")
            shutil.copytree(PLUGIN_DIR / "locales", target / "locales")
            result = run_scenario(
                main=target / "main.py",
                locale="zh-CN",
                get_editor=editor_fixture(),
                terminals=ACTIVE_TERMINAL,
            )
            self.assert_single_paste(result, "@src/foo.c#L10-11 ")

    def test_manifest_starts_program_from_winc_bin(self):
        manifest = json.loads((PLUGIN_DIR / "plugin.json").read_text(encoding="utf-8"))
        command = manifest["main"]["command"]
        self.assertEqual(command["default"], "python3 ${plugin:dir}/.winc-bin/main.py")
        self.assertEqual(command["windows"], "python ${plugin:dir}/.winc-bin/main.py")

    def test_manifest_binaries_match_packaged_archives(self):
        manifest = json.loads((PLUGIN_DIR / "plugin.json").read_text(encoding="utf-8"))
        binaries = manifest["main"]["binaries"]
        targets = [
            "macos-arm64",
            "macos-x64",
            "linux-arm64",
            "linux-x64",
            "windows-arm64",
            "windows-x64",
        ]
        self.assertEqual(sorted(binaries), sorted(targets))
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.check_call(
                [sys.executable, str(ROOT / "scripts" / "package.py"), "-o", tmp],
                stdout=subprocess.DEVNULL,
            )
            for target in targets:
                item = binaries[target]
                data = (Path(tmp) / ("pi-mention-%s.zip" % target)).read_bytes()
                self.assertEqual(item["sha256"], hashlib.sha256(data).hexdigest(), target)
                self.assertEqual(item["size"], len(data), target)
                self.assertEqual(
                    item["url"],
                    "https://github.com/Veng0923/winc-pi-agent/releases/download/v%s/"
                    "pi-mention-%s.zip" % (manifest["version"], target),
                )

    def test_manifest_and_locales_are_complete(self):
        manifest = json.loads((PLUGIN_DIR / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["type"], "code")
        self.assertEqual(manifest["id"], "veng0923.pi-mention")
        self.assertEqual(manifest["winc"], ">=0.4.0")
        permissions = manifest["permissions"]
        self.assertIn("terminals", permissions)
        self.assertIn({"kind": "file", "scope": "all"}, permissions)
        self.assertNotIn("file", permissions)
        self.assertEqual(
            manifest["contributes"]["menus"][0]["command"], "main:veng0923.pi-mention.send"
        )
        self.assertIn("editor", manifest["contributes"]["menus"][0]["where"])
        self.assertIn("selection", manifest["contributes"]["menus"][0]["where"])
        self.assertFalse(
            any(
                b.get("where") == "toolbar"
                for b in manifest["contributes"].get("buttons", [])
            )
        )
        keys = [k["command"] for k in manifest["contributes"]["keybindings"]]
        self.assertEqual(keys, ["main:veng0923.pi-mention.send", "main:veng0923.pi-mention.send"])
        self.assertEqual(manifest["contributes"]["settings"][0]["key"], "showTerminal")
        self.assertEqual(manifest["contributes"]["settings"][0]["default"], True)
        # Every %key% in the manifest and every process message key must exist in both locales.
        raw = (PLUGIN_DIR / "plugin.json").read_text(encoding="utf-8")
        keys = set()
        while "%" in raw:
            start = raw.find("%")
            end = raw.find("%", start + 1)
            if end == -1:
                break
            candidate = raw[start + 1 : end]
            if candidate and not candidate.startswith(" "):
                keys.add(candidate)
            raw = raw[end + 1 :]
        for key in keys:
            for tag in ("en-US", "zh-CN"):
                self.assertIn(key, LOCALES[tag], "%s missing in %s" % (key, tag))
        for tag in ("en-US", "zh-CN"):
            self.assertNotIn("button.send.title", LOCALES[tag])
        main_source = MAIN.read_text(encoding="utf-8")
        for tag in ("en-US", "zh-CN"):
            for key in LOCALES[tag]:
                if key.startswith("error."):
                    self.assertIn('"%s"' % key, main_source, key)


if __name__ == "__main__":
    unittest.main()
