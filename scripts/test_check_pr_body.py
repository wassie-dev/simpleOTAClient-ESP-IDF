import contextlib
import io
import os
import unittest
from unittest import mock

from check_pr_body import main, problems


class PrBodyTest(unittest.TestCase):
    def test_word_limit(self):
        self.assertEqual(problems("word " * 150), [])
        self.assertTrue(problems("word " * 151))

    def test_links_comments_and_symbols_do_not_count(self):
        for extra in ["https://example.com/a", "<!-- one two -->", "- | ---"]:
            with self.subTest(extra):
                self.assertEqual(problems("word " * 150 + extra), [])

    def test_em_dash_fails(self):
        for body in ["Short \u2014 body", "Short &mdash; body"]:
            with self.subTest(body):
                self.assertTrue(problems(body))

    def test_main_reads_the_pr_body(self):
        with mock.patch.dict(os.environ, {"PR_BODY": "word " * 151}):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(), 1)


if __name__ == "__main__":
    unittest.main()
