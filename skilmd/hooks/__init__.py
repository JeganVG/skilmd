from __future__ import annotations

from pathlib import Path

POST_COMMIT_HOOK = """\
#!/bin/sh
# skilmd post-commit hook
# Auto-updates SKILL.md on every commit

DIFF=$(git diff HEAD~1 HEAD)
if [ -n "$DIFF" ]; then
    echo "$DIFF" > /tmp/skilmd_last.diff
    skilmd --inc --diff /tmp/skilmd_last.diff
    # Stage updated SKILL.md if it changed
    if git diff --quiet SKILL.md; then
        :
    else
        git add SKILL.md
        git commit --amend --no-edit --no-verify
    fi
fi
"""


def install_git_hook(project_root: Path) -> bool:
    """Install post-commit hook that runs skilmd --inc automatically."""
    git_dir = project_root / ".git"
    if not git_dir.exists():
        return False

    hooks_dir = git_dir / "hooks"
    hooks_dir.mkdir(exist_ok=True)

    hook_path = hooks_dir / "post-commit"

    if hook_path.exists():
        existing = hook_path.read_text()
        if "skilmd" in existing:
            return True  # Already installed
        # Append to existing hook
        with open(hook_path, "a") as f:
            f.write("\n# skilmd auto-update\n")
            f.write(POST_COMMIT_HOOK)
    else:
        hook_path.write_text(POST_COMMIT_HOOK)

    # Make executable
    hook_path.chmod(0o755)
    return True


def uninstall_git_hook(project_root: Path) -> bool:
    """Remove skilmd lines from post-commit hook."""
    hook_path = project_root / ".git" / "hooks" / "post-commit"
    if not hook_path.exists():
        return False

    content = hook_path.read_text()
    if "skilmd" not in content:
        return False

    lines = content.splitlines(keepends=True)
    cleaned = [l for l in lines if "skilmd" not in l]
    hook_path.write_text("".join(cleaned))
    return True
