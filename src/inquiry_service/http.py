"""Validate contact form submissions and return HTML or JSON."""

import json
import re
import sqlite3
import sys
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs
from uuid import UUID, uuid4

from .storage import store_inquiry

FORM_PATH = "/api/inquiries"
MAX_BODY = 24 * 1024
FIELD_LIMITS = {"name": 120, "company": 160, "email": 254, "phone": 40, "message": 1500}
COPY = {
    "vi": (
        "RSVINA đã nhận tin nhắn của bạn.",
        "Không thể gửi tin nhắn. Vui lòng thử lại hoặc liên hệ qua email.",
        "Quay lại trang Liên hệ",
    ),
    "en": (
        "RSVINA has received your message.",
        "We could not send your message. Try again or contact us by email.",
        "Back to the contact page",
    ),
}


def read_inquiry(form):
    if form.get("website", "").strip():
        raise ValueError("Hidden field filled")
    inquiry = {name: form.get(name, "").strip() for name in FIELD_LIMITS}
    if any(len(inquiry[name]) > limit for name, limit in FIELD_LIMITS.items()):
        raise ValueError("Field too long")
    if not inquiry["name"] or not inquiry["company"]:
        raise ValueError("Required fields missing")
    if not re.fullmatch(r"[^\s@<>,;]+@[^\s@<>,;]+\.[^\s@<>,;]+", inquiry["email"]):
        raise ValueError("Invalid email")
    inquiry["request"] = form.get("request", "lien-he")
    inquiry["grade"] = form.get("grade", "")
    if inquiry["request"] not in {"lien-he", "bao-gia", "mau", "coa-tds"}:
        raise ValueError("Invalid request type")
    if inquiry["grade"] not in {"", "40", "50", "60", "all"}:
        raise ValueError("Invalid grade")
    return inquiry


class InquiryHandler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def respond(self, status, language="vi"):
        if "application/json" in self.headers.get("Accept", ""):
            body = json.dumps({"accepted": status == 201}).encode("utf-8")
            content_type = "application/json"
        else:
            received, failure, back = COPY[language]
            message = received if status == 201 else failure
            contact = "/en/contact.html" if language == "en" else "/lien-he.html"
            body = f"""<!doctype html>
<html lang="{language}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{message} | RSVINA</title><link rel="stylesheet" href="/assets/css/main.css?v=16"></head>
<body><main class="wrap section"><h1>{message}</h1><p><a class="text-link" href="{contact}#bieu-mau">{back}</a></p>
<p><a href="mailto:contact@rsvina.com">contact@rsvina.com</a></p></main></body></html>""".encode()
            content_type = "text/html; charset=utf-8"
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        if status == 405:
            self.send_header("Allow", "POST")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/healthz":
            self.send_response(204)
            self.end_headers()
        else:
            self.respond(405 if self.path == FORM_PATH else 404)

    def do_POST(self):
        if self.path != FORM_PATH:
            self.respond(404)
            return
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            self.respond(403)
            return
        if self.headers.get_content_type() != "application/x-www-form-urlencoded":
            self.respond(415)
            return

        language = "vi"
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY:
                self.respond(413 if length > MAX_BODY else 422, language)
                return
            fields = parse_qs(
                self.rfile.read(length).decode("utf-8"), keep_blank_values=True, max_num_fields=12, errors="strict"
            )
            form = {key: values[0] for key, values in fields.items()}
            language = "en" if form.get("lang") == "en" else "vi"
            identifier = UUID(form["submission_id"]).hex if form.get("submission_id") else uuid4().hex
            inquiry = read_inquiry(form)
        except ValueError:
            self.respond(422, language)
            return

        try:
            accepted = store_inquiry(identifier, inquiry)
        except sqlite3.Error:
            print("Inquiry storage failed.", file=sys.stderr, flush=True)
            self.respond(503, language)
            return
        self.respond(201 if accepted else 409, language)
