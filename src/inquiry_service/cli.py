"""Run the inquiry HTTP server or manage its delivery queue."""

import json
import sys
from http.server import ThreadingHTTPServer

from .http import InquiryHandler
from .storage import initialize, mark_delivered, pending_inquiries


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else "serve"
    initialize()
    if command == "serve":
        ThreadingHTTPServer(("0.0.0.0", 8080), InquiryHandler).serve_forever()
    elif command == "pending":
        print(json.dumps(pending_inquiries()))
    elif command == "delivered" and len(sys.argv) == 3:
        mark_delivered(sys.argv[2])
    else:
        raise SystemExit("Unknown command")
