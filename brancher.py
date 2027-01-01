import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from lazysetup import AskPermission, GitNews

# ==============================================================================
# brancher.py - HyprClaude Staging & Release Helper
# ==============================================================================
# How it works (basics):
# 1. Reads release metadata from meta.json via GitNews (keeping numeric versions
#    like 1.52 in meta.json for numeric/math comparisons).
# 2. Creates a clean staging folder (stage-brancher-<branch>) next to this
#    script, copying only files tracked by git. This script and hidden files are
#    skipped, except the hidden files listed in `Kept`.
# 3. Replaces template tokens (<!--@branch@-->, <!--@version@-->,
#    <!--@provider@-->, <!--@news@-->) in the staged files listed in `Scrubbed`,
#    and sets meta.Branch when staging `main`.
# 4. When staging `main`, stops if there are uncommitted changes, or if
#    origin/main has commits since the last release that are missing here.
# 5. Asks for confirmation (unless push=true/1/yes/confirm), then commits the
#    staged files on top of origin/main in a temporary worktree and pushes.
#    Your local `main` branch is not used or changed.
#
# Common env vars:
#   branch=experimental|main   Target branch (defaults to meta.json Branch)
#   version=1.5.2              Version label (default: 1.52 in meta.json -> 1.5.2)
#   push=true                  Skip interactive push prompt when targeting main
#   overwrite_main=true        Release even if main has commits missing here
# ==============================================================================

selfpath = Path(__file__).resolve()
ProjectRoot: Path = selfpath.parent
Meta: Path = ProjectRoot / "meta.json"

Kept = [
    ".gitignore",
    ".luarc.json",
    ".github/PULL_REQUEST_TEMPLATE.md",
]


# Only these files have their template tokens replaced.
Scrubbed = ["README.MD", "LICENSE.md"]


def git(*command: str, cwd: Path = ProjectRoot) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *command],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    ).stdout.strip()


def env_flag(name: str) -> bool:
    value = (os.environ.get(name) or "").strip().lower()
    return value in {"true", "yes", "1", "confirm"}


def version_label(version: float) -> str:
    major, _, rest = str(version).partition(".")
    return ".".join([major, *rest])


def scrub_file(Target: Path, Matcher: dict[str, str], NoCheck: bool = False) -> bool:
    try:
        if not NoCheck and not Target.is_file():
            raise RuntimeError("tried to scrub non-file.")
        Edited = False
        Block = Target.read_text(encoding="utf-8")
        for Look, Rep in Matcher.items():
            New = Block.replace(Look, Rep)
            if New != Block:
                Block = New
                Edited = True
        if Edited:
            Target.write_text(Block, encoding="utf-8")
        return Edited
    except UnicodeDecodeError:
        return False


def stage_scrubber(Stage: Path, Matcher: dict[str, str]) -> list[Path]:
    if not Stage.is_dir():
        raise RuntimeError("Stage MUST be an directory...")
    if Stage == ProjectRoot:
        raise RuntimeError("NEVER - scrub root, aborted...")
    Targets = [Stage / name for name in Scrubbed]
    return [item for item in Targets if item.is_file() and scrub_file(item, Matcher)]


def write_stage_branch(stage_dir: Path, branch_name: str) -> None:
    stage_meta = stage_dir / "meta.json"
    if not stage_meta.is_file():
        return
    data = json.loads(stage_meta.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        if not isinstance(data.get("meta"), dict):
            data["meta"] = {}
        data["meta"]["Branch"] = branch_name
    stage_meta.write_text(
        json.dumps(data, indent=4, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def stage(name: str = "main", scrub: dict[str, str] | None = None) -> Path:
    StageFolder = ProjectRoot / f"stage-brancher-{name}"
    if StageFolder.exists():
        shutil.rmtree(StageFolder)
    StageFolder.mkdir(parents=True, exist_ok=True)

    for rel in git("ls-files", "-z").split("\0"):
        src = ProjectRoot / rel
        if not rel or src == selfpath or not src.is_file():
            continue
        if rel.startswith(".") and rel not in Kept:
            continue
        dst = StageFolder / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst, follow_symlinks=False)

    if scrub:
        stage_scrubber(StageFolder, scrub)

    if name == "main":
        write_stage_branch(StageFolder, "main")

    return StageFolder


def ParseBranchData() -> GitNews:
    if not Meta.is_file():
        raise FileNotFoundError("Please add meta.json for brancher to work.")
    with open(Meta, "r", encoding="utf-8") as file:
        return GitNews.from_dict(json.load(file))


def check_release(remote: str = "origin", branch: str = "main") -> None:
    if git("status", "--porcelain", "--untracked-files=no"):
        raise RuntimeError("Commit or stash your changes before releasing.")

    git("fetch", remote, branch)
    target = f"{remote}/{branch}"
    last_release = git("log", "-1", "--format=%H", "--grep=^Release v", target)
    # --cherry-pick hides commits that were already copied over to this branch.
    missing = git(
        "log",
        "--format=  %h %s",
        "--no-merges",
        "--cherry-pick",
        "--right-only",
        f"HEAD...{target}",
        *([f"^{last_release}"] if last_release else []),
    )
    if missing and not env_flag("overwrite_main"):
        raise RuntimeError(
            f"{target} has commits that this release would overwrite:\n  {missing}\n"
            "Cherry-pick them here first, or set overwrite_main=true."
        )


def push_release(
    stage_dir: Path,
    commit_message: str,
    remote: str = "origin",
    branch: str = "main",
) -> None:
    with tempfile.TemporaryDirectory(prefix="hyprclaude-main-") as temp:
        worktree = Path(temp) / "worktree"
        git("worktree", "add", "--detach", str(worktree), f"{remote}/{branch}")
        try:
            git("rm", "-rq", "--ignore-unmatch", ".", cwd=worktree)
            shutil.copytree(stage_dir, worktree, symlinks=True, dirs_exist_ok=True)
            git("add", "-A", "-f", cwd=worktree)
            if not git("status", "--porcelain", cwd=worktree):
                print(f"No changes to release on {branch}.")
                return
            print(git("commit", "-m", commit_message, cwd=worktree))
            git("push", remote, f"HEAD:refs/heads/{branch}", cwd=worktree)
            print(f"> Released to {remote}/{branch}.")
        finally:
            git("worktree", "remove", "--force", str(worktree))


def main() -> None:
    BData = ParseBranchData()
    Branch = (os.environ.get("branch") or BData.meta.Branch).strip()
    VersionLabel = (
        os.environ.get("version") or version_label(BData.meta.Version)
    ).strip()
    Matcher = {
        "<!--@branch@-->": Branch,
        "<!--@version@-->": VersionLabel,
        "<!--@provider@-->": BData.meta.Provider,
        "<!--@news@-->": BData.news,
    }
    if Branch == "main":
        check_release()
    StageFolder = stage(Branch, Matcher)
    print(f"> Staged at {StageFolder}")
    if Branch != "main":
        return
    if not env_flag("push") and not AskPermission("> Push to main?"):
        return
    push_release(StageFolder, f"Release v{VersionLabel} ({Branch})")


if __name__ == "__main__":
    try:
        main()
    except (
        subprocess.CalledProcessError,
        OSError,
        RuntimeError,
        ValueError,
        KeyError,
        TypeError,
    ) as e:
        sys.exit(f">> Brancher failed: {e}")
