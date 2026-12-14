from datetime import datetime
from scheduler import utc_hour


class Scheduler(unittest.TestCase):
    def test_offsets(self):
        for offset, expected in [('+02:00', 2), ('-07:00', 11), ('+05:45', 22), ('+00:00', 4)]:
            self.assertEqual(utc_hour(datetime.fromisoformat("2025-01-01T04:30:00" + offset)), expected)
