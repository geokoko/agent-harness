from datetime import datetime
import unittest

from scheduler import utc_hour


class Scheduler(unittest.TestCase):
    def test_east(self):
        self.assertEqual(utc_hour(datetime.fromisoformat('2025-01-01T04:30:00+02:00')), 2)
