import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from check_runner_labels import main, problems

WORKFLOWS = Path(__file__).resolve().parent.parent / ".github" / "workflows"


def job(runs_on):
    return (
        f"jobs:\n  build:\n    runs-on:{runs_on}\n    steps:\n"
        '      - uses: actions/checkout@v4\n      - run: |\n          echo start\n\n          echo "a: {b}"\n'
    )


class RunnerLabelsTest(unittest.TestCase):
    def test_hosted_runners_pass(self):
        for text in [
            job(" ubuntu-latest"),
            job(" windows-2022  # pinned"),
            job(" macos-14"),
            "jobs:\n  call:\n    uses: ./.github/workflows/build.yaml\n",
        ]:
            with self.subTest(text):
                self.assertEqual(problems(text), [])

    def test_anything_else_fails(self):
        for text in [
            job(" self-hosted"),
            job(" ubuntu-latest,self-hosted"),
            job(" 'ubuntu-latest'"),
            job(" [ubuntu-latest, self-hosted]"),
            job("\n      - ubuntu-latest"),
            job(" ubuntu-latest\n      self-hosted"),
            job("\n      group: private"),
            job(" ${{ matrix.os }}"),
            'jobs:\n  build:\n    "runs\\u002don": self-hosted\n',
            'jobs: {build: {"runs\\u002don": self-hosted}}\n',
            'jobs:\n  build:\n    ? "runs\\u002don"\n    : self-hosted\n',
            "jobs:\n  build:\n    !!str runs-on: self-hosted\n",
            "x: &job\n  name: build\njobs:\n  build: *job\n",
            'jobs:\n  build:\n    name: !!str "a\n  b: |\n    "\n    runs-on: self-hosted\n',
            'jobs:\n  build:\n    x: [a, "b\n  y: |\n    "]\n    runs-on: self-hosted\n',
            "jobs:\n  build:\n    x: [a, [b], \"'\", 'c\n  y: |\n    ']\n    runs-on: self-hosted\n",
            'jobs:\n  build:\n    x: [a, "b]\n  y: |\n    "]\n    runs-on: self-hosted\n',
            'jobs:\n  build:\n    x: [a, "b\\"]\n  y: |\n    "]\n    runs-on: self-hosted\n',
            "jobs:\n  build:\n    x: [a, {b: \"'\", c: 'd]\n  y: |\n    '}]\n    runs-on: self-hosted\n",
            "jobs:\n  build:\n    name: a\r    runs-on: self-hosted\n",
            "jobs:\n  build:\n    steps:\n      - run: |\n          echo\u2028    runs-on: self-hosted\n",
            'jobs:\n  build: !!map {"runs\\u002don": self-hosted}\n',
            "jobs:\n  build:\n    Runs-On: self-hosted\n",
            "jobs:\n  call:\n    uses: org/repo/.github/workflows/build.yaml@v1\n",
            job(" ubuntu-latest") + "  call:\n    uses: org/repo/.github/workflows/build.yaml@v1\n",
        ]:
            with self.subTest(text):
                self.assertTrue(problems(text))

    def test_main_checks_every_file(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(str(WORKFLOWS)), 0)
            with tempfile.TemporaryDirectory() as directory:
                Path(directory, "build.yaml").write_text(job(" self-hosted"))
                self.assertEqual(main(directory), 1)


if __name__ == "__main__":
    unittest.main()
