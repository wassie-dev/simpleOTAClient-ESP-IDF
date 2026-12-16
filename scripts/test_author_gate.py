import re
import unittest
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parent.parent / ".github" / "workflows"
GATE = "github.event.pull_request.user.login == 'xanderwasserman'"


class AuthorGateTest(unittest.TestCase):
    def test_maintainer_checks_run_only_for_the_maintainer(self):
        for name in ("pr-body.yaml", "commit-identity.yaml"):
            with self.subTest(name):
                text = (WORKFLOWS / name).read_text(encoding="utf-8")
                text = text.split("\njobs:\n", 1)[1]
                gates = re.findall(r"^    if: (.*)$", text, re.MULTILINE)
                jobs = re.findall(r"^  [\w-]+:$", text, re.MULTILINE)
                self.assertEqual(gates, [GATE] * len(jobs))

    def test_contributor_checks_run_for_everyone(self):
        for name in ("runner-labels.yaml", "suppressions.yaml"):
            with self.subTest(name):
                text = (WORKFLOWS / name).read_text(encoding="utf-8")
                trigger = re.search(r"(?ms)^on:\n(.*?)^\S", text).group(1)
                self.assertEqual(trigger.strip(), "pull_request:")
                self.assertNotRegex(text, r"(?m)^\s*if:")


if __name__ == "__main__":
    unittest.main()
