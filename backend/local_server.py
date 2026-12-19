"""Run the Lambda handler on localhost without Docker, SAM or an AWS account.

This is a development stand-in for API Gateway. It is not AWS.
"""

from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

from handler import MAX_BODY_BYTES, get_store, lambda_handler


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 15

    def _serve(self) -> None:
        try:
            length = int(self.headers.get("content-length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY_BYTES * 4:
            self.close_connection = True
            self.send_error(413 if length > 0 else 400)
            return
        body = self.rfile.read(length)
        result = lambda_handler(
            {
                "rawPath": unquote(urlsplit(self.path).path),
                "requestContext": {"http": {"method": self.command}},
                "body": body.decode("utf-8", "replace"),
                "isBase64Encoded": False,
            }
        )
        payload = result["body"].encode()
        self.send_response(result["statusCode"])
        for name, value in result["headers"].items():
            self.send_header(name, value)
        self.send_header("content-length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _serve

    def log_message(self, *_args) -> None:
        """The handler already writes one structured line per request."""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8787)
    port = parser.parse_args().port
    get_store()  # Fail at startup, not on the first request, if the site data is wrong.
    print(f"SunPocket local API on http://127.0.0.1:{port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
