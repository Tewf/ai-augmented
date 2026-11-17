"""Every member clone in the workflow fails the job when the clone fails (issue Tewf/ai-augmented#1).

Each `for name in ...; do ... git clone ...; done` loop of .github/workflows/checks.yml is run as GitHub Actions runs a
step (`bash --noprofile --norc -eo pipefail`), on a member name that does not exist, with a `git` that always fails, so
the test needs no network. Run: python3 -m unittest discover -s checks
"""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "checks.yml"


def clone_loops(text: str) -> list[str]:
    """The shell loops that clone members, with their list of names replaced by one name that does not exist."""
    loops = re.findall(r"^( *)for name in [^\n]*; do\n(.*?)^\1done$", text, flags=re.M | re.S)
    return [f"for name in no-such-member; do\n{body}done\n" for _, body in loops if "git clone" in body]


class MemberClones(unittest.TestCase):
    def test_the_workflow_has_clone_loops(self):
        self.assertGreaterEqual(len(clone_loops(WORKFLOW.read_text())), 3)

    def test_a_member_that_cannot_be_cloned_fails_the_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "bin"
            fake.mkdir()
            (fake / "git").write_text("#!/bin/sh\necho \"fatal: repository not found\" >&2\nexit 128\n")
            (fake / "git").chmod(0o755)
            env = dict(os.environ, PATH=f"{fake}:{os.environ['PATH']}")
            for loop in clone_loops(WORKFLOW.read_text()):
                with self.subTest(loop=loop.splitlines()[1].strip()):
                    done = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", loop], cwd=tmp,
                                          env=env, capture_output=True, text=True)
                    self.assertNotEqual(done.returncode, 0, done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()
