import hmac


def verify_request(key, payload, signature):
    computed = hmac.digest(key, payload, "sha256")
    return hmac.compare_digest(computed, signature)
