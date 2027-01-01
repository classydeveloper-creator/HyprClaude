import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from lazysetup import AskPermission, GitNews

selfpath = Path(__file__).resolve()
ProjectRoot: Path = selfpath.parent
Meta: Path = ProjectRoot / "meta.json"

Kept = [
    ".gitignore",
    ".luarc.json",
    ".github/PULL_REQUEST_TEMPLATE.md",
]


def copy_kept(src_root: Path, dst_root: Path, kept: list[str]) -> None:
    for rel in kept:
        src = src_root / rel
        if not src.exists():
            continue
        dst = dst_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src, dst, symlinks=True)
        else:
            shutil.copy2(src, dst)


# Returns if the file was edited?
def scub_file(Target: Path, Matcher: dict[str, str], NoCheck=False) -> bool:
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


# Returns edited file paths.
def stage_scuber(
    Stage: Path, Matcher: dict[str, str], AllowNesting: bool = True
) -> list[Path]:
    if not Stage.is_dir():
        raise RuntimeError("Stage MUST be an directory...")
    if Stage == ProjectRoot:
        raise RuntimeError("NEVER - scrub root, aborted...")
    Edits = []
    for item in Stage.iterdir():
        if AllowNesting and item.is_dir():
            NestEdits = stage_scuber(item, Matcher, True)
            Edits.extend(NestEdits)
        if item.is_file():
            Edited = scub_file(item, Matcher, NoCheck=True)
            if Edited:
                Edits.append(item)
    return Edits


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


def stage(name: str = "main", scrub: dict[str, str] | None = None):
    StageFolder = ProjectRoot / f"stage-brancher-{name}"
    if StageFolder.exists():
        shutil.rmtree(StageFolder, ignore_errors=True)
    StageFolder.mkdir(parents=True, exist_ok=True)

    for file in ProjectRoot.iterdir():
        if (
            file.name != selfpath.name
            and not file.name.startswith("stage-brancher-")
            and not file.name.startswith(".")
            and file.name != "__pycache__"
        ):
            if file.is_file():
                shutil.copy2(file, StageFolder / file.name)
            elif file.is_dir():
                shutil.copytree(file, StageFolder / file.name, symlinks=True)

    copy_kept(ProjectRoot, StageFolder, Kept)

    if scrub:
        stage_scuber(StageFolder, scrub, True)

    if name == "main":
        write_stage_branch(StageFolder, "main")


def ParseBranchData() -> GitNews:
    if not Meta.is_file():
        raise FileNotFoundError("Please add meta.json for brancher to work.")
    with open(Meta, "r", encoding="utf-8") as file:
        return GitNews.from_dict(json.load(file))


def sync_and_push_main(
    stage_dir: Path,
    main_worktree: Path,
    commit_message: str,
    remote: str = "origin",
    branch: str = "main",
) -> None:
    if not stage_dir.is_dir():
        raise FileNotFoundError(f"Stage folder not found: {stage_dir}")

    temp_dir: tempfile.TemporaryDirectory[str] | None = None
    created_temp_worktree = False

    if main_worktree.is_dir():
        worktree = main_worktree
    else:
        temp_dir = tempfile.TemporaryDirectory(prefix="hyprclaude-main-")
        worktree = Path(temp_dir.name)
        subprocess.run(
            ["git", "-C", str(ProjectRoot), "worktree", "prune"],
            check=True,
        )
        subprocess.run(
            ["git", "-C", str(ProjectRoot), "worktree", "add", str(worktree), branch],
            check=True,
        )
        created_temp_worktree = True

    try:
        current_branch = subprocess.run(
            ["git", "-C", str(worktree), "branch", "--show-current"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        if current_branch != branch:
            raise RuntimeError(
                f"Expected branch '{branch}' in {worktree}, got '{current_branch}'."
            )

        # Replace tracked/untracked files in worktree (keep .git intact)
        for item in worktree.iterdir():
            if item.name == ".git":
                continue
            if item.is_dir():
                shutil.rmtree(item)
            else:
                item.unlink()

        for item in stage_dir.iterdir():
            dest = worktree / item.name
            if item.is_dir():
                shutil.copytree(item, dest, symlinks=True)
            else:
                shutil.copy2(item, dest)

        # Only commit and push if something actually changed
        status = subprocess.run(
            ["git", "-C", str(worktree), "status", "--porcelain"],
            check=True,
            capture_output=True,
            text=True,
        )
        if not status.stdout.strip():
            print("No changes to commit on main.")
            return

        subprocess.run(["git", "-C", str(worktree), "add", "-A"], check=True)
        subprocess.run(
            ["git", "-C", str(worktree), "commit", "-m", commit_message],
            check=True,
        )
        subprocess.run(
            ["git", "-C", str(worktree), "push", remote, branch],
            check=True,
        )
    finally:
        if created_temp_worktree:
            subprocess.run(
                ["git", "-C", str(ProjectRoot), "worktree", "remove", "--force", str(worktree)],
                check=False,
            )
        if temp_dir is not None:
            temp_dir.cleanup()


# default program
if __name__ == "__main__":
    BData = ParseBranchData()
    Branch = (os.environ.get("branch") or str(BData.meta.Branch)).strip()
    JustPush = (os.environ.get("push") or "").strip().lower() in {
        "true",
        "yes",
        "1",
        "confirm",
    }
    Matcher = {
        "<!--@branch@-->": Branch,
        "<!--@version@-->": str(BData.meta.Version),
        "<!--@provider@-->": str(BData.meta.Provider),
        "<!--@news@-->": str(BData.news),
    }
    stage(Branch, Matcher)
    if Branch == "main":
        if not JustPush and not AskPermission("> Push to main?"):
            sys.exit(0)
        MainWorktree = ProjectRoot.parent / "hyprclaude-main"
        CommitMsg = f"Release v{BData.meta.Version} ({Branch})"
        sync_and_push_main(
            stage_dir=ProjectRoot / f"stage-brancher-{Branch}",
            main_worktree=MainWorktree,
            commit_message=CommitMsg,
            remote="origin",
            branch="main",
        )
