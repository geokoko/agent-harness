"""Routes requests to handlers. The process manager runs it with deploy.conf."""
import json
from http.server import BaseHTTPRequestHandler

from checkout import place_order
from db import connect
from orders import list_orders


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/orders/"):
            customer_id = int(self.path.rsplit("/", 1)[1])
            self.reply(list_orders(connect(), customer_id))
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == "/checkout":
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            order_id = place_order(connect(), data["customer_id"], data["cart"], data["card_token"])
            self.reply({"order_id": order_id})
        else:
            self.send_error(404)

    def reply(self, value):
        body = json.dumps(value).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)
