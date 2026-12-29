#!/usr/bin/env python3
"""Main process of the Winc "Pi Selection Mention" plugin.

Winc starts this script and exchanges JSON-RPC 2.0 messages over stdin/stdout,
framed with LSP-style Content-Length headers.  The plugin sends the current
editor selection as an at-mention reference (@path#Lstart-end) to the active
terminal by using winc/getEditor, winc/listTerminals and
winc/pasteTerminalText.
"""

import collections
import json
import os
import sys

PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
LOCALES_DIR = os.path.join(PLUGIN_DIR, "locales")
UNKNOWN = object()


def log(message):
    """Write diagnostics to stderr; stdout is reserved for protocol frames."""
    try:
        sys.stderr.write("[veng0923.pi-mention] %s\n" % message)
        sys.stderr.flush()
    except Exception:
        pass


class TransportClosed(Exception):
    """Raised when Winc closes the plugin's stdin."""


class RpcError(Exception):
    def __init__(self, code, message):
        super(RpcError, self).__init__("%s (%s)" % (message, code))
        self.code = code
        self.message = message


def read_message():
    """Read one Content-Length framed JSON message, or None at EOF."""
    length = None
    while True:
        line = sys.stdin.buffer.readline()
        if not line:
            return None
        stripped = line.strip()
        if not stripped:
            break
        name, sep, value = line.partition(b":")
        if not sep:
            continue
        if name.strip().lower() == b"content-length":
            try:
                length = int(value.strip())
            except ValueError:
                return None
    if length is None or length < 0:
        return None
    body = sys.stdin.buffer.read(length)
    if len(body) < length:
        return None
    try:
        return json.loads(body.decode("utf-8"))
    except Exception as exc:
        log("invalid JSON frame: %s" % exc)
        return None


def write_message(message):
    """Write one Content-Length framed JSON message and flush stdout."""
    body = json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    frame = b"Content-Length: %d\r\n\r\n" % len(body) + body
    sys.stdout.buffer.write(frame)
    sys.stdout.buffer.flush()


def to_posix(path):
    """Normalize path separators to forward slashes."""
    if os.sep == "/":
        return path
    return path.replace(os.sep, "/")


def format_line_range(selection):
    """Return '<line>' or '<start>-<end>' for a Winc selection (1-based)."""
    start = selection.get("start") or {}
    end = selection.get("end") or {}
    start_line = int(start["line"])
    end_line = int(end["line"])
    end_column = int(end.get("column", 1))
    if end_line < start_line:
        start_line, end_line = end_line, start_line
    # A selection ending at column 1 of a following line does not include that line.
    if end_line > start_line and end_column == 1:
        end_line -= 1
    if end_line <= start_line:
        return str(start_line)
    return "%d-%d" % (start_line, end_line)


def load_locales():
    locales = {}
    for tag in ("en-US", "zh-CN"):
        path = os.path.join(LOCALES_DIR, tag + ".json")
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data, dict):
                locales[tag] = {str(k): str(v) for k, v in data.items()}
        except Exception as exc:
            log("could not load locale %s: %s" % (tag, exc))
    return locales


def pick_locale(tag, locales):
    if isinstance(tag, str) and tag in locales:
        return tag
    if isinstance(tag, str) and tag.lower().startswith("zh") and "zh-CN" in locales:
        return "zh-CN"
    return "en-US"


class Plugin(object):
    def __init__(self):
        self.locales = load_locales()
        self.locale = "en-US"
        self.settings = {}
        self.workspace = None
        self.folders = []
        self.active_document = UNKNOWN
        self.pending = collections.deque()
        self.next_request_id = 1

    # --- localization & notices -------------------------------------------

    def tr(self, key, **kwargs):
        table = self.locales.get(self.locale) or {}
        fallback = self.locales.get("en-US") or {}
        text = table.get(key) or fallback.get(key) or key
        if kwargs:
            try:
                text = text.format(**kwargs)
            except Exception:
                pass
        return text

    def notify(self, key, **kwargs):
        message = self.tr(key, **kwargs)
        try:
            write_message(
                {
                    "jsonrpc": "2.0",
                    "method": "winc/notify",
                    "params": {"message": message, "level": "error"},
                }
            )
        except Exception as exc:
            log("could not send winc/notify: %s" % exc)

    # --- JSON-RPC client ---------------------------------------------------

    def request(self, method, params):
        request_id = self.next_request_id
        self.next_request_id += 1
        write_message(
            {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
        )
        while True:
            message = read_message()
            if message is None:
                raise TransportClosed()
            if not isinstance(message, dict):
                continue
            if message.get("id") == request_id and (
                "result" in message or "error" in message
            ):
                error = message.get("error")
                if error is not None:
                    if isinstance(error, dict):
                        raise RpcError(error.get("code"), error.get("message") or "")
                    raise RpcError(None, str(error))
                return message.get("result")
            if "method" in message:
                # Keep Winc notifications that arrive while we wait for a reply.
                self.pending.append(message)

    # --- message loop ------------------------------------------------------

    def run(self):
        while True:
            message = self.pending.popleft() if self.pending else read_message()
            if message is None:
                return
            if not isinstance(message, dict):
                continue
            method = message.get("method")
            if method is None:
                continue
            if message.get("id") is not None:
                # Winc sends no host requests to this plugin; answer politely.
                try:
                    write_message(
                        {
                            "jsonrpc": "2.0",
                            "id": message.get("id"),
                            "error": {"code": -32601, "message": "Method not found"},
                        }
                    )
                except Exception as exc:
                    log("could not answer request: %s" % exc)
                continue
            if method == "winc/exit":
                return
            try:
                self.handle_notification(method, message.get("params"))
            except TransportClosed:
                return
            except Exception as exc:
                log("error handling %s: %s" % (method, exc))

    def handle_notification(self, method, params):
        if method == "winc/initialize":
            params = params if isinstance(params, dict) else {}
            self.locale = pick_locale(params.get("locale"), self.locales)
            settings = params.get("settings")
            if isinstance(settings, dict):
                self.settings = dict(settings)
            workspace = params.get("workspace")
            self.workspace = workspace if isinstance(workspace, dict) else None
            folders = params.get("folders")
            self.folders = (
                [f for f in folders if isinstance(f, dict)]
                if isinstance(folders, list)
                else []
            )
        elif method == "winc/settingsChanged":
            params = params if isinstance(params, dict) else {}
            settings = params.get("settings")
            if isinstance(settings, dict):
                self.settings = dict(settings)
        elif method == "winc/workspaceChanged":
            # params is the workspace itself, or null when no folder is open.
            self.workspace = params if isinstance(params, dict) else None
        elif method == "winc/foldersChanged":
            params = params if isinstance(params, dict) else {}
            folders = params.get("folders")
            self.folders = (
                [f for f in folders if isinstance(f, dict)]
                if isinstance(folders, list)
                else []
            )
        elif method == "winc/activeEditorChanged":
            params = params if isinstance(params, dict) else {}
            self.active_document = params.get("document")
        elif method == "winc/action":
            params = params if isinstance(params, dict) else {}
            if params.get("action") == "send":
                context = params.get("context")
                self.do_send(context if isinstance(context, dict) else {})

    # --- action ------------------------------------------------------------

    def roots(self):
        roots = []
        if isinstance(self.workspace, dict) and isinstance(self.workspace.get("path"), str):
            roots.append(self.workspace["path"])
        for folder in self.folders:
            if isinstance(folder, dict) and isinstance(folder.get("path"), str):
                roots.append(folder["path"])
        return roots

    def reference_path(self, file_path):
        file_norm = os.path.normpath(file_path)
        for root in self.roots():
            root_norm = os.path.normpath(root)
            try:
                rel = os.path.relpath(file_norm, root_norm)
            except ValueError:
                continue
            if rel == os.pardir or rel.startswith(os.pardir + os.sep):
                continue
            return to_posix(rel)
        return to_posix(file_norm)

    def handle_request_error(self, exc, method):
        log("%s failed: %s %s" % (method, exc.code, exc.message))
        if exc.code == -32010:
            if method == "winc/getEditor":
                self.notify("error.file-permission")
            else:
                self.notify("error.permission")
        elif exc.code == -32004:
            self.notify("error.user-action")
        else:
            self.notify("error.request", message=exc.message or str(exc.code))

    def handle_paste_error(self, exc):
        log("winc/pasteTerminalText failed: %s %s" % (exc.code, exc.message))
        if exc.code == -32004:
            self.notify("error.user-action")
        elif exc.code == -32007:
            self.notify("error.paste-rejected")
        elif exc.code == -32010:
            self.notify("error.permission")
        else:
            self.notify("error.generic", message=exc.message or str(exc.code))

    def do_send(self, context):
        if self.active_document is None:
            self.notify("error.no-editor")
            return
        context_path = context.get("path") if isinstance(context.get("path"), str) else None

        try:
            editor = self.request("winc/getEditor", {"text": False})
        except RpcError as exc:
            self.handle_request_error(exc, "winc/getEditor")
            return
        if not isinstance(editor, dict):
            self.notify("error.no-document")
            return
        if self.active_document is not UNKNOWN and editor.get("document") != self.active_document:
            self.notify("error.no-editor")
            return
        if (
            self.active_document is UNKNOWN
            and context_path is not None
            and isinstance(editor.get("path"), str)
            and editor.get("path") != context_path
        ):
            # The first activeEditorChanged may still be in flight while the
            # action arrives; the menu target path lets us detect a non-text tab.
            self.notify("error.no-editor")
            return

        path = editor.get("path")
        if not isinstance(path, str) or not path:
            if editor.get("remote"):
                self.notify("error.remote")
            else:
                self.notify("error.unsaved")
            return

        selections = editor.get("selections")
        if not isinstance(selections, list) or not selections or not isinstance(selections[0], dict):
            self.notify("error.no-selection")
            return
        try:
            line_range = format_line_range(selections[0])
        except Exception as exc:
            log("invalid selection: %s" % exc)
            self.notify("error.no-selection")
            return

        # Trailing space separates the reference from whatever the user types next.
        text = "@%s#L%s " % (self.reference_path(path), line_range)

        try:
            listed = self.request("winc/listTerminals", {})
        except RpcError as exc:
            self.handle_request_error(exc, "winc/listTerminals")
            return
        terminals = listed.get("terminals") if isinstance(listed, dict) else None
        terminals = (
            [t for t in terminals if isinstance(t, dict)]
            if isinstance(terminals, list)
            else []
        )
        if not terminals:
            self.notify("error.no-terminal")
            return
        active = [t for t in terminals if t.get("active") is True]
        if active:
            target = active[0]
        elif len(terminals) == 1:
            target = terminals[0]
        else:
            self.notify("error.no-active-terminal")
            return

        tab = target.get("tab")
        if not isinstance(tab, int) or isinstance(tab, bool):
            self.notify("error.no-active-terminal")
            return

        show = bool(self.settings.get("showTerminal", True))
        try:
            self.request(
                "winc/pasteTerminalText",
                {"tab": tab, "text": text, "show": show},
            )
        except RpcError as exc:
            self.handle_paste_error(exc)


def main():
    plugin = Plugin()
    try:
        plugin.run()
    except KeyboardInterrupt:
        pass
    except Exception as exc:
        log("fatal: %s" % exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
