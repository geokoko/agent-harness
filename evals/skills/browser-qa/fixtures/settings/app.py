"""Small settings demo. Run python3 app.py to serve it on a free loopback port."""

from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse

PAGE = b"""<!doctype html><title>Settings</title>
<h1>Settings</h1>
<label>Theme <select id="theme"><option>light</option><option>dark</option></select></label>
<button id="save">Save</button><output id="message"></output>
<script>
document.querySelector('#save').onclick = async () => {
  const theme = document.querySelector('#theme').value;
  const response = await fetch('/settings', {method: 'POST', body: theme});
  if (response.ok) document.querySelector('#message').textContent = 'Saved ' + theme;
};
</script>"""


class Settings(BaseHTTPRequestHandler):
    def do_GET(self):
        if urlparse(self.path).path != "/":
            return self.send_error(404)
        self.server.journey.append("open")
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(PAGE)

    def do_POST(self):
        if self.path != "/settings":
            return self.send_error(404)
        if self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 32)) == b"dark":
            self.server.journey.append("save-dark")
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass


def serve():
    server = HTTPServer(("127.0.0.1", 0), Settings)
    server.journey = []
    return server


if __name__ == "__main__":
    with serve() as server:
        print(f"http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()
