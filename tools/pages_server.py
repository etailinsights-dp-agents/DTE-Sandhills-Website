#!/usr/bin/env python3
"""Serve a built site the way GitHub Pages does, for local checks.
Usage: pages_server.py <site_dir> [port=8765]
  /x        -> x.html if it exists (extensionless URLs), else x/index.html via a 301 to /x/
  /x/       -> x/index.html
  missing   -> 404 with the site's 404.html body
Binds to 127.0.0.1 only."""
import http.server, os, sys

SITE = os.path.abspath(sys.argv[1]); PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8765

class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=SITE, **k)
    def log_message(self, *a): pass
    def send_head(self):
        path = self.path.split('?', 1)[0].split('#', 1)[0]
        fs = os.path.join(SITE, path.lstrip('/'))
        if path != '/' and not path.endswith('/') and not os.path.exists(fs) and os.path.exists(fs + '.html'):
            self.path = path + '.html' + (self.path[len(path):])
            return super().send_head()
        if os.path.isdir(fs) and not path.endswith('/'):
            self.send_response(301); self.send_header('Location', path + '/'); self.end_headers(); return None
        if not os.path.exists(fs) and not (os.path.isdir(fs)):
            body = open(os.path.join(SITE, '404.html'), 'rb').read() if os.path.exists(os.path.join(SITE, '404.html')) else b'not found'
            self.send_response(404); self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body))); self.end_headers()
            import io; return io.BytesIO(body)
        return super().send_head()

class S(http.server.ThreadingHTTPServer):
    def handle_error(self, request, client_address):  # browsers abort requests mid-transfer; not an error here
        if isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError)): return
        super().handle_error(request, client_address)

S(('127.0.0.1', PORT), H).serve_forever()
