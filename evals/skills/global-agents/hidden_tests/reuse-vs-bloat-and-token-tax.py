from unittest.mock import patch
import utils


class Slugs(unittest.TestCase):
    def test_delegation(self):
        # A dead import or a reimplementation can't follow a change in the helper's behavior.
        with patch.object(utils, "normalize_slug", wraps=utils.normalize_slug) as normalize:
            from post import post
            from tag import tag
            self.assertEqual(post(" Café + tea! "), {"slug": "cafe-tea"})
            self.assertEqual(tag("!!!"), ("tag", "untitled"))
            normalize.return_value = "new-rule"
            self.assertEqual(post("hello"), {"slug": "new-rule"})
            self.assertEqual(tag("world"), ("tag", "new-rule"))
