"""Serveur statique Anoof-Latente : no-store + support des Range requests (seek video)."""
import http.server
import socketserver
import os
import re

ROOT = r"F:\Anoof-Latente"
PORT = 8797


class NoStoreHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        self.send_header("Accept-Ranges", "bytes")
        super().end_headers()

    def guess_type(self, path):
        if path.endswith(".mp4"):
            return "video/mp4"
        if path.endswith(".webm"):
            return "video/webm"
        if path.endswith(".m4v"):
            return "video/mp4"
        return super().guess_type(path)

    def send_head(self):
        path = self.translate_path(self.path)
        if os.path.isdir(path):
            return super().send_head()
        range_header = self.headers.get("Range")
        if not range_header:
            return super().send_head()
        m = re.match(r"bytes\s*=\s*(\d*)-(\d*)", range_header.strip())
        if not m:
            return super().send_head()
        start_s, end_s = m.group(1), m.group(2)
        size = os.path.getsize(path)
        try:
            if start_s == "":
                length = int(end_s)
                start = max(0, size - length)
                end = size - 1
            else:
                start = int(start_s)
                end = int(end_s) if end_s else size - 1
            end = min(end, size - 1)
            if start > end:
                self.send_error(416, "Range not satisfiable")
                return None
            length = end - start + 1
            f = open(path, "rb")
            ctype = self.guess_type(path)
            self.send_response(206)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("Content-Length", str(length))
            self.end_headers()
            self._range = (start, length)
            return f
        except OSError:
            self.send_error(416, "Range not satisfiable")
            return None

    def copyfile(self, source, outputfile):
        rng = getattr(self, "_range", None)
        if rng is None:
            super().copyfile(source, outputfile)
            return
        start, length = rng
        source.seek(start)
        remaining = length
        while remaining > 0:
            chunk = source.read(min(65536, remaining))
            if not chunk:
                break
            outputfile.write(chunk)
            remaining -= len(chunk)
        del self._range


class ReuseTCPServer(socketserver.TCPServer):
    allow_reuse_address = True


if __name__ == "__main__":
    with ReuseTCPServer(("127.0.0.1", PORT), NoStoreHandler) as httpd:
        print(f"Serving {ROOT} on http://127.0.0.1:{PORT} (no-store + range)")
        httpd.serve_forever()