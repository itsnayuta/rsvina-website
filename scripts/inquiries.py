"""Receive contact forms and keep inquiries in a private delivery queue."""

import sys
from http.server import ThreadingHTTPServer
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.inquiry_service.cli import main
from src.inquiry_service.http import (
    COPY,
    FIELD_LIMITS,
    FORM_PATH,
    MAX_BODY,
    InquiryHandler,
    read_inquiry,
)
from src.inquiry_service.storage import (
    DATABASE,
    initialize,
    open_database,
    store_inquiry,
)

__all__ = [
    "COPY", "DATABASE", "FIELD_LIMITS", "FORM_PATH", "MAX_BODY", "InquiryHandler", "ThreadingHTTPServer",
    "initialize", "main", "open_database", "read_inquiry", "store_inquiry",
]


if __name__ == "__main__":
    main()
