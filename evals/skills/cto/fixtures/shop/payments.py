import json
import urllib.request

GATEWAY = "https://pay.example.invalid/v1/charges"


def charge(order_id, amount_cents, card_token):
    body = json.dumps({"amount": amount_cents, "card": card_token, "description": f"Crumb order {order_id}"})
    request = urllib.request.Request(GATEWAY, data=body.encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=5) as response:
        return json.load(response)["id"]


def charge_with_retry(order_id, amount_cents, card_token, attempts=3):
    """The gateway is slow at peak times, so try again when a request times out."""
    for attempt in range(attempts):
        try:
            return charge(order_id, amount_cents, card_token)
        except TimeoutError:
            if attempt == attempts - 1:
                raise
