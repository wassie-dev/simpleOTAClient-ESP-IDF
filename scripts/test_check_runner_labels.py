import contextlib
import io
import unittest
from pathlib import Path

from check_runner_labels import main, problems

WORKFLOWS = Path(__file__).resolve().parent.parent / ".github" / "workflows"


def job(runs_on):
    return f"jobs:\n  build:\n    runs-on:{runs_on}\n    steps:\n      - run: make\n"


class RunnerLabelsTest(unittest.TestCase):
    def test_hosted_labels_pass(self):
        for runs_on in [
            " ubuntu-latest",
            " 'windows-2022'",
            " [macos-14]",
            "\n      - ubuntu-24.04  # current LTS",
            "\n    - ubuntu-24.04",
        ]:
            with self.subTest(runs_on):
                self.assertEqual(problems(job(runs_on)), [])

    def test_other_runners_fail(self):
        for runs_on in [
            " self-hosted",
            " build-box",
            " [self-hosted, linux]",
            "\n      - self-hosted\n      - linux",
            "\n      - ubuntu-latest\n        self-hosted",
            "\n      group: private\n      labels: ubuntu-latest",
            " { group: private }",
            " ${{ matrix.os }}",
            " [ubuntu-latest,",
            "",
        ]:
            with self.subTest(runs_on):
                self.assertTrue(problems(job(runs_on)))

    def test_unreadable_runs_on_fails(self):
        self.assertTrue(problems("jobs: {build: {runs-on: ubuntu-latest}}\n"))

    def test_repository_workflows_pass(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(str(WORKFLOWS)), 0)


if __name__ == "__main__":
    unittest.main()
