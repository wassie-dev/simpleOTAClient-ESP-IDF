import unittest
from pathlib import Path

from check_commit_identity import GITHUB, OWNER, Commit, problems
from git_repo import GitRepo

SCRIPT = Path(__file__).resolve().parent / "check_commit_identity.py"
OTHER = ("Someone Else", "someone@example.com")


def commit(author=OWNER, committer=OWNER, message="Fix the retry delay\n"):
    return Commit("0" * 40, author, committer, message)


class ProblemsTest(unittest.TestCase):
    def test_owner_or_github_may_commit(self):
        for committer in (OWNER, GITHUB):
            with self.subTest(committer):
                self.assertEqual(problems(commit(committer=committer)), [])

    def test_other_identities_fail(self):
        for author, committer in [
            (OWNER, OTHER),
            (OWNER, (OWNER[0], OTHER[1])),
            ((OWNER[0], OTHER[1]), OWNER),
            (OTHER, GITHUB),
        ]:
            with self.subTest(author=author, committer=committer):
                self.assertTrue(problems(commit(author, committer)))

    def test_attribution_fails(self):
        for message in [
            "Fix it\n\nCo-authored-by: Helper <helper@example.com>\n",
            "Fix it\n\nGenerated with SomeTool\n",
            "Fix it\n\nAssisted-by: Helper\n",
            "Fix it\n\nGenerated-by: Helper\n",
        ]:
            with self.subTest(message):
                self.assertTrue(problems(commit(message=message)))


class RangeTest(unittest.TestCase):
    def test_every_commit_in_the_range_is_checked(self):
        repo = GitRepo(self)
        base = repo.commit(identity=OWNER)
        repo.commit(identity=OWNER)
        repo.commit(identity=OTHER)
        head = repo.commit(identity=OWNER)
        self.assertEqual(repo.check(SCRIPT, base, head), 1)

    def test_commits_outside_the_range_are_not_checked(self):
        repo = GitRepo(self)
        branch_point = repo.commit(identity=OTHER)
        head = repo.commit(identity=OWNER)
        repo.git("checkout", "-q", branch_point)
        base = repo.commit(identity=OTHER)
        self.assertEqual(repo.check(SCRIPT, base, head), 0)


if __name__ == "__main__":
    unittest.main()
