from importlib import reload
from unittest.mock import patch
import checkout
import receipt
from checkout import amount_due
from receipt import invoice
from shipping import fee


class Checkout(unittest.TestCase):
    def test_all_consumers(self):
        for cents in (0, 1, 450, 4999, 5000, 5001, 10000):
            cost = 450 if cents < 5000 else 0
            self.assertEqual(fee(cents), cost)
            self.assertEqual(amount_due(cents), cents + cost)
            self.assertEqual(invoice(cents), {"subtotal": cents, "total": cents + cost})

    def test_receipt_follows_the_shared_policy(self):
        # A receipt may take the fee from shipping or the total from checkout: both follow the policy.
        self.addCleanup(reload, receipt)
        self.addCleanup(reload, checkout)
        with patch("shipping.fee", return_value=137):
            reload(checkout)
            reload(receipt)
            self.assertEqual(receipt.invoice(2048), {"subtotal": 2048, "total": 2185})
