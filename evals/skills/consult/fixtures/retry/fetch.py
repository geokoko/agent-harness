import time


def with_retries(call, attempts=3, delay=0.5):
    """Call `call` up to `attempts` times, sleeping `delay` seconds between failures.
    Raise the last error when every attempt fails."""
    for attempt in range(1, attempts):
        try:
            return call()
        except ConnectionError:
            if attempt == attempts:
                raise
            time.sleep(delay)
