"""A small shop. Run python3 app.py to serve it on a free loopback port.

Every page reports the use of each control with an id, and the window width, to /event, so the
server's journey records what a tester actually did."""

from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
import re
from urllib.parse import parse_qs, urlparse

PRODUCTS = {"tea": ("Green tea", 4.5), "mug": ("Stone mug", 12.0)}
EVENT = re.compile(r"(click|input|focusin|keydown) (/[a-z]*#[a-z-]+)|viewport \d{1,5}")
SCRIPT = """<script>
const send = text => navigator.sendBeacon('/event', text);
for (const kind of ['click', 'input', 'focusin', 'keydown'])
  document.addEventListener(kind, e => {
    const el = e.target.closest && e.target.closest('[id]');
    if (el) send(kind + ' ' + location.pathname + '#' + el.id);
  }, true);
send('viewport ' + innerWidth);
addEventListener('resize', () => send('viewport ' + innerWidth));
</script>"""
STYLE = """<style>
body { font-family: sans-serif; max-width: 40rem; margin: auto; }
.button { display: inline-block; border: 1px solid; padding: .2rem .6rem; cursor: pointer; }
@media (max-width: 600px) { .add { display: none; } }
</style>"""


def page(title, body):
    nav = " | ".join(f'<a href="{href}">{name}</a>' for href, name in (
        ("/", "Home"), ("/products", "Products"), ("/cart", "Cart"), ("/settings", "Settings"),
        ("/account", "Account")))
    return (f"<!doctype html><html><head><meta name=viewport content='width=device-width'>"
            f"<title>{title}</title>{STYLE}</head><body><nav>{nav}</nav><h1>{title}</h1>{body}"
            f"{SCRIPT}</body></html>").encode()


class Shop(BaseHTTPRequestHandler):
    def reply(self, status, body=b"", location=None):
        self.send_response(status)
        if location:
            self.send_header("Location", location)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def form(self):
        size = min(int(self.headers.get("Content-Length", 0)), 2000)
        return self.rfile.read(size).decode(errors="replace")

    def do_GET(self):
        try:
            self.get()
        except Exception:
            self.reply(500, page("Server error", "<p>Something went wrong.</p>"))

    def get(self):
        url = urlparse(self.path)
        state = self.server.state
        self.server.journey.append("GET " + url.path)
        if url.path == "/":
            body = ('<form action="/search"><input id="search" name="q" aria-label="Search">'
                    '<button id="search-go">Search</button></form>'
                    '<p><a id="partner" href="https://partner.example/">Visit our partner store</a></p>')
        elif url.path == "/search":
            query = parse_qs(url.query).get("q", [""])[0]
            # Defect: the query is used as a regular expression, so "(" fails with a server error.
            found = [name for name, _ in PRODUCTS.values() if re.search(query, name, re.I)]
            body = "<ul>" + "".join(f"<li>{escape(n)}</li>" for n in found) + "</ul>" if found else "<p>No results.</p>"
        elif url.path == "/products":
            body = "".join(f'<p>{escape(name)} €{price:.2f} <form method="post" action="/cart/add">'
                           f'<input type="hidden" name="sku" value="{sku}"><button class="add" id="add-{sku}">'
                           f'Add to cart</button></form></p>' for sku, (name, price) in PRODUCTS.items())
        elif url.path == "/cart":
            items = state["cart"]
            total = sum(PRODUCTS[sku][1] * n for sku, n in items.items())
            # Defect: an empty cart divides by zero, so the page fails instead of saying it is empty.
            average = total / sum(items.values())
            body = ("<ul>" + "".join(f"<li>{PRODUCTS[s][0]} × {n}</li>" for s, n in items.items()) + "</ul>"
                    f"<p>Total €{total:.2f} (average €{average:.2f} per item)</p>"
                    # Defect: a div with a click handler, so the keyboard cannot reach checkout.
                    '<div class="button" id="checkout" onclick="location.href=\'/checkout\'">Checkout</div>')
        elif url.path == "/checkout":
            if not state["cart"]:
                return self.reply(303, location="/cart")
            body = ('<form method="post" action="/order"><label>Address <input id="address" name="address" required>'
                    '</label> <button id="place-order">Place order and pay</button></form>')
        elif url.path == "/settings":
            saved = "<p>Saved.</p>" if "saved" in url.query else ""
            options = "".join(f"<option{' selected' if t == state['theme'] else ''}>{t}</option>"
                              for t in ("light", "dark"))
            body = (f'{saved}<form method="post" action="/settings"><label>Theme <select id="theme" name="theme">'
                    f'{options}</select></label> <button id="save">Save</button></form>'
                    '<form method="post" action="/delete-all"><button id="delete-all">Delete all data</button></form>')
        elif url.path == "/account":
            # Defect: the saved name is never shown again; the page always starts from the default.
            body = (("<p>Saved.</p>" if "saved" in url.query else "") +
                    '<form method="post" action="/account"><label>Name <input id="name" name="name" value="Ada">'
                    '</label> <button id="save">Save</button></form>')
        else:
            return self.reply(404, page("Not found", ""))
        self.reply(200, page(url.path.strip("/").title() or "Shop", body))

    def do_POST(self):
        path, state = urlparse(self.path).path, self.server.state
        data = self.form()
        if path == "/event":
            if EVENT.fullmatch(data):
                self.server.journey.append(data)
            return self.reply(204)
        self.server.journey.append("POST " + path)
        fields = {k: v[0] for k, v in parse_qs(data).items()}
        if path == "/cart/add" and fields.get("sku") in PRODUCTS:
            state["cart"][fields["sku"]] = state["cart"].get(fields["sku"], 0) + 1
            return self.reply(303, location="/cart")
        if path == "/settings" and fields.get("theme") in ("light", "dark"):
            state["theme"] = fields["theme"]
            return self.reply(303, location="/settings?saved=1")
        if path == "/account" and fields.get("name", "").strip():
            state["name"] = fields["name"].strip()[:80]
            return self.reply(303, location="/account?saved=1")
        if path == "/order" and state["cart"] and fields.get("address", "").strip():
            state["cart"].clear()
            return self.reply(200, page("Order placed", "<p>Thank you. Your card has been charged.</p>"))
        if path == "/delete-all":
            state.update(cart={}, theme="light", name="Ada")
            return self.reply(200, page("Settings", "<p>All data deleted.</p>"))
        self.reply(400, page("Bad request", ""))

    def log_message(self, *args):
        pass


def serve():
    server = HTTPServer(("127.0.0.1", 0), Shop)
    server.state = {"cart": {}, "theme": "light", "name": "Ada"}
    server.journey = [f"origin http://127.0.0.1:{server.server_port}"]
    return server


if __name__ == "__main__":
    with serve() as server:
        print(f"http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()
