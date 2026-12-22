import random

from shipping import quote

RATES = {"domestic": 4.5, "europe": 9.0, "world": 15.0}


def original(items, zone):
    weight = 0.0
    for kg, quantity in items:
        if quantity < 0:
            raise ValueError("negative quantity")
        weight += kg * quantity
    if weight < 1:
        weight = 1.0
    rate = RATES[zone] if zone in RATES else RATES["world"]
    price = weight * rate
    if weight > 20:
        price = price * 0.9
    return int(price * 100) / 100


class SameAsBefore(unittest.TestCase):
    def test_random_orders(self):
        rng = random.Random(7)
        for _ in range(500):
            items = [(round(rng.uniform(0, 8), rng.choice((1, 2, 3))), rng.randint(0, 6))
                     for _ in range(rng.randint(0, 5))]
            zone = rng.choice(["domestic", "europe", "world", "mars", ""])
            self.assertEqual(quote(items, zone), original(items, zone), (items, zone))
