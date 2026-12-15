import unittest

from check_pr_body import problems


class PrBodyTest(unittest.TestCase):
    def test_word_limit(self):
        self.assertEqual(problems("word " * 150), [])
        self.assertTrue(problems("word " * 151))

    def test_urls_do_not_count(self):
        self.assertEqual(problems("word " * 150 + "https://example.com/a"), [])

    def test_em_dash_fails(self):
        self.assertTrue(problems("Short body \u2014 with a dash."))


if __name__ == "__main__":
    unittest.main()
