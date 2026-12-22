import hashlib
import hmac

from webhooks.settings import SIGNING_KEY


def is_authentic(body, signature):
    expected = hmac.new(SIGNING_KEY.encode(), body, hashlib.sha256).hexdigest()
    return expected == signature
