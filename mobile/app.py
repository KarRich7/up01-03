from string import Template
from html import escape
from datetime import datetime
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit
import argparse
import webbrowser

from spravochnik import REFERENCE

ROOT = Path(__file__).resolve().parent
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
FIELDS = ("work", "volume", "mark", "employee")
RATES = REFERENCE["rates"]
FORM = Template((ROOT / "index.html").read_text(encoding="utf-8"))
CSS = (ROOT / "style.css").read_bytes()


JOURNAL_LINK = '<a href="/journal">Журнал</a>'
DATA = ROOT / "data"
HISTORY_PATH = DATA / "history.txt"
JOURNAL_PATH = DATA / "journal.txt"


def read_lines(path):
    try:
        return path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []


def read_history():
    return read_lines(HISTORY_PATH)


def record_request(line, accepted):
    DATA.mkdir(exist_ok=True)
    level = "[INFO]" if accepted else "[ERROR]"
    if accepted:
        with HISTORY_PATH.open("a", encoding="utf-8") as file:
            file.write(line + "\n")
    with JOURNAL_PATH.open("a", encoding="utf-8") as file:
        file.write(f"{level} {line}\n")


def clear_history(employee):
    DATA.mkdir(exist_ok=True)
    HISTORY_PATH.write_text("", encoding="utf-8")
    timestamp = datetime.now().strftime("%H:%M")
    prefix = f"{timestamp}, {employee}" if employee else timestamp
    with JOURNAL_PATH.open("a", encoding="utf-8") as file:
        file.write(f"[INFO] {prefix} — История очищена\n")


def render_journal():
    items = []
    for line in read_lines(JOURNAL_PATH):
        level, _, message = line.partition(" ")
        style = "level" if level == "[INFO]" else "level denied"
        items.append(f'<li><span class="{style}">{escape(level)}</span> {escape(message)}</li>')
    body = '<ol class="log">' + "".join(items) + "</ol>" if items else "<p>Записей пока нет.</p>"
    return (
        '<!doctype html><html lang="ru"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>Журнал</title><link rel="stylesheet" href="/style.css">'
        f'<header><strong>Контур</strong><span class="version">{escape(VERSION)}</span></header>'
        f'<main><h1>Журнал</h1>{body}<a href="/">К форме</a></main></html>'
    )


def calculate(work, volume, mark):
    try:
        count = int(volume)
    except ValueError:
        return None
    if work not in RATES or count <= 0 or mark not in ("обычно", "высотные"):
        return None
    rate = RATES[work]
    if mark == "высотные":
        rate *= REFERENCE["height_multiplier"]
    return f"Строка сметы: {rate * count}"


def compose_line(fields, result):
    timestamp = datetime.now().strftime("%H:%M")
    work, volume, mark, employee = fields
    prefix = f"{timestamp}, {employee}" if employee else timestamp
    return f"{prefix}, {work}, {volume}, {mark} — {result}"


def render_form(values=None, result="", rejected=False):
    values = values or {}
    fields = {name: escape(values.get(name, ""), quote=True) for name in FIELDS}
    options = "".join(f'<option value="{escape(work)}"></option>' for work in RATES)
    items = []
    for line in read_history():
        time, _, record = line.partition(", ")
        request, _, response = record.rpartition(" — ")
        items.append(
            f'<li><span class="time">{escape(time)}</span>, {escape(request)} — '
            f'<span class="amount">{escape(response)}</span></li>'
        )
    history = "<ol>" + "".join(items) + "</ol>" if items else '<p class="empty">История пуста</p>'
    status = "message error" if rejected else "message"
    message = f'<div role="status" class="{status}">{escape(result)}</div>' if result else ""
    return FORM.substitute(
        **fields, works=options, version=escape(VERSION), message=message, history=history,
        journal_link=JOURNAL_LINK,
    )


class RequestHandler(BaseHTTPRequestHandler):
    def respond(self, page, content_type="text/html; charset=utf-8"):
        payload = page.encode("utf-8") if isinstance(page, str) else page
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            self.respond(render_form())
        elif path == "/style.css":
            self.respond(CSS, "text/css; charset=utf-8")
        elif path == "/journal" and JOURNAL_LINK:
            self.respond(render_journal())
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path != "/request":
            self.send_error(404)
            return
        origin = self.headers.get("Origin")
        if origin and origin != "http://" + self.headers.get("Host", ""):
            self.send_error(403)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 8192:
                raise ValueError
            form = parse_qs(self.rfile.read(length).decode("utf-8"), keep_blank_values=True, max_num_fields=8)
        except (ValueError, UnicodeError):
            self.send_error(400)
            return
        values = {key: " ".join(form.get(key, [""])[0].splitlines()).strip() for key in FIELDS}
        if form.get("action") == ["clear"]:
            clear_history(values["employee"])
            self.respond(render_form())
            return
        if form.get("action") != ["calculate"]:
            self.send_error(400)
            return
        result = calculate(values["work"], values["volume"], values["mark"])
        line = compose_line(tuple(values.values()), result or "Ввод не принят")
        record_request(line, result is not None)
        self.respond(render_form(values, result or "Ввод не принят", rejected=result is None))


def main():
    parser = argparse.ArgumentParser(description="Смета для одного пользователя")
    parser.add_argument("--port", type=int, default=8030)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    with HTTPServer(("127.0.0.1", args.port), RequestHandler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Контур {VERSION} · {url}", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
