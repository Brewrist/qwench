"""Git publishing and the single-run lock for Qwench."""

import os
import subprocess
from contextlib import contextmanager

from engine import PRIVATE, ROOT


def git(*args):
    return subprocess.run(
        ["git", *args],
        cwd=ROOT,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        env=dict(os.environ, GIT_TERMINAL_PROMPT="0"),
    ).stdout.strip()


def check_repo(push):
    if git("rev-parse", "--show-prefix") or git(
        "status", "--porcelain", "--untracked-files=no", "--", "reports/frontier"
    ):
        raise ValueError("Review any edits to tracked score reports before publishing.")
    if push:
        remote = git("remote", "get-url", "--push", "origin")
        if (
            not remote.startswith(("https://github.com/", "git@github.com:"))
            or git("branch", "--show-current") != "main"
        ):
            raise ValueError("Push mode expects main and a GitHub origin.")
        git("fetch", "--quiet", "origin", "main")
        if git("rev-parse", "HEAD") != git("rev-parse", "FETCH_HEAD"):
            raise ValueError(
                "Local main and origin/main differ. Review and sync them before using --push."
            )


@contextmanager
def exclusive():
    PRIVATE.mkdir(parents=True, exist_ok=True)
    lock = PRIVATE.parent / "running.lock"
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        raise ValueError(
            "Lab already running. If a crash left the profile lock behind, remove it after checking."
        ) from None
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


if __name__ == "__main__":
    from frontier import main

    main()
