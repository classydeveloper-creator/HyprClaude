import argparse
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from http.client import HTTPException
from pathlib import Path
from urllib import request
from urllib.parse import quote
from zipfile import ZipFile

# Standard library only - avoid external dependencies so the installer needs no extra installs.
# Fork and edit this script if you branch off your own HyprClaude build, and update your scripts
# and metadata to match. Keep the metadata structure aligned with the official schema so the
# installer stays easy to use.
#
# This file is both the installer and a small library (brancher.py imports it):
# - Library: functions take a Paths, return results and raise HyprClaudeError. They never ask
#   questions or exit, and importing this file creates nothing.
# - Installer: Program is the menu that asks and prints, main() starts it.

GitRepo = "https://github.com/classydeveloper-creator/HyprClaude.git"
GitNewsUrl = "https://raw.githubusercontent.com/classydeveloper-creator/HyprClaude/refs/heads/{Branch}/meta.json"
DefaultBranch = "main"

LinkerHeader = "---#Hyprclaude-Linked#---"
LinkerBlock = f"""
{LinkerHeader}
local hyprclaude = require("hyprclaude")
hyprclaude:init()
{LinkerHeader}
"""

# Library


class HyprClaudeError(RuntimeError):
    """An install, backup or metadata step failed."""


def AskPermission(Question: str):
    try:
        return input(f"{Question} (Y/N):").lower() == "y"
    except (KeyboardInterrupt, EOFError):
        return False


@dataclass(frozen=True)
class Paths:
    Config: Path  # Hyprland config folder
    Work: Path  # Temporary build data
    Backups: Path

    @classmethod
    def default(cls) -> "Paths":
        State = Path(os.environ.get("XDG_STATE_HOME") or "~/.local/state").expanduser()
        return cls(
            Config=Path("~/.config/hypr").expanduser(),
            Work=Path("/tmp/hyprclaude"),
            Backups=State / "hyprclaude" / "backups",
        )

    @property
    def Main(self) -> Path:
        return self.Config / "hyprland.lua"

    @property
    def Module(self) -> Path:
        return self.Config / "hyprclaude.lua"

    @property
    def News(self) -> Path:
        return self.Config / "hyprclaude.news.json"

    @property
    def Build(self) -> Path:
        return self.Work / "build"

    def Validate(self) -> None:
        if not self.Config.is_dir():
            raise HyprClaudeError(
                f"Hyprland config is not setup at ({self.Config}), Do you have hyprland installed?"
            )
        if not self.Main.is_file():
            raise HyprClaudeError(
                f"Hyprland config has no main file? add '{self.Main}' to ({self.Config})"
            )


@dataclass
class Meta:
    Version: float
    Provider: str
    Branch: str

    @classmethod
    def from_dict(cls, data: dict) -> "Meta":
        # JSON reads a whole number such as 2 as int, so Version accepts both.
        required = {"Version": (int, float), "Provider": (str,), "Branch": (str,)}
        for key, expected_types in required.items():
            if key not in data:
                raise KeyError(f"Missing key: {key}")
            if type(data[key]) not in expected_types:
                expected = " or ".join(t.__name__ for t in expected_types)
                raise TypeError(
                    f"'{key}' expected {expected}, got {type(data[key]).__name__}"
                )
        return cls(**{k: data[k] for k in required})


@dataclass
class GitNews:
    news: str
    meta: Meta

    @classmethod
    def from_dict(cls, data: dict) -> "GitNews":
        if "news" not in data:
            raise KeyError("Missing key: news")
        if not isinstance(data["news"], str):
            raise TypeError(f"'news' expected str, got {type(data['news']).__name__}")
        if "meta" not in data:
            raise KeyError("Missing key: meta")
        if not isinstance(data["meta"], dict):
            raise TypeError(f"'meta' expected dict, got {type(data['meta']).__name__}")
        return cls(news=data["news"], meta=Meta.from_dict(data["meta"]))


@dataclass(frozen=True)
class VersionStatus:
    Latest: GitNews
    Installed: GitNews | None

    @property
    def Conflicted(self) -> bool:
        if self.Installed is None:
            return False
        New, Old = self.Latest.meta, self.Installed.meta
        return (New.Provider, New.Branch) != (Old.Provider, Old.Branch)

    @property
    def Outdated(self) -> bool:
        if self.Installed is None:
            return False
        return self.Latest.meta.Version > self.Installed.meta.Version


def FetchNews(Branch: str = DefaultBranch) -> GitNews:
    """Download the latest metadata of a branch."""
    try:
        with request.urlopen(
            GitNewsUrl.format(Branch=quote(Branch)), timeout=10
        ) as response:
            return GitNews.from_dict(json.load(response))
    except (OSError, HTTPException, ValueError, KeyError, TypeError) as e:
        raise HyprClaudeError(f"Could not fetch news: {e}") from e


def ReadInstalledNews(paths: Paths) -> GitNews | None:
    """Read the installed metadata; None if there is none."""
    if not paths.News.is_file():
        return None
    try:
        return GitNews.from_dict(json.loads(paths.News.read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise HyprClaudeError(f"Could not read the installed metadata: {e}") from e


def CompareVersions(paths: Paths, Latest: GitNews) -> VersionStatus:
    return VersionStatus(Latest, ReadInstalledNews(paths))


def RunBackup(paths: Paths) -> Path:
    """Zip the current Hyprland main file and HyprClaude files; returns the zip."""
    paths.Validate()
    Target = paths.Backups / f"{datetime.now():%Y-%m-%d_%H-%M-%S}.zip"
    try:
        paths.Backups.mkdir(parents=True, exist_ok=True)
        with ZipFile(Target, "x", strict_timestamps=False) as Archive:
            for file in (paths.Main, paths.Module, paths.News):
                if file.is_file():
                    Archive.write(file, file.name)
    except OSError as e:
        raise HyprClaudeError(f"Backup failed: {e}") from e
    return Target


def RunInstall(paths: Paths, Branch: str = DefaultBranch) -> None:
    """Clone a branch and copy HyprClaude into the Hyprland config. Does not link it."""
    paths.Validate()
    Module = paths.Build / "src" / "hyprclaude.lua"
    News = paths.Build / "meta.json"
    try:
        if paths.Build.exists():
            shutil.rmtree(paths.Build)
        paths.Work.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "git",
                "clone",
                "--depth=1",
                f"--branch={Branch}",
                GitRepo,
                str(paths.Build),
            ],
            check=True,
        )
        # Check everything before copying, so a bad build never installs halfway.
        for file in (Module, News):
            if not file.is_file():
                raise HyprClaudeError(
                    f"Install failed: '{file}' does not exist, malformed-build."
                )
        shutil.copy(Module, paths.Module)
        shutil.copy(News, paths.News)
    except (subprocess.CalledProcessError, OSError) as e:
        raise HyprClaudeError(f"Install failed: {e}") from e


def IsMainLinked(paths: Paths) -> bool:
    try:
        return LinkerHeader in paths.Main.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise HyprClaudeError(f"Could not read '{paths.Main}': {e}") from e


def LinkMain(paths: Paths) -> bool:
    """Append the HyprClaude link to the main file; False if it was already linked."""
    if IsMainLinked(paths):
        return False
    if not paths.Module.is_file():
        raise HyprClaudeError("Linking failed: HyprClaude is not installed.")
    try:
        with open(paths.Main, "a", encoding="utf-8") as file:
            file.write(LinkerBlock)
    except OSError as e:
        raise HyprClaudeError(f"Linking failed: {e}") from e
    return True


# Installer


class Program:
    def __init__(
        self, paths: Paths, Branch: str = DefaultBranch, NewsEnabled: bool = True
    ) -> None:
        print("Starting Installer...")
        self.Paths = paths
        self.Branch = Branch
        self.NewsEnabled = NewsEnabled
        self.Installed = False
        self.Choices: list[tuple[str, Callable[[], bool]]] = [
            ("Install", self.InstallMenuAction),
            ("Update", self.UpdateMenuAction),
            ("Check Updates", self.CheckUpdatesMenuAction),
            ("Open Backups", self.BackupsMenuAction),
            ("Clean (Removes backups/builds)", self.CleanMenuAction),
            ("Exit", self.ExitMenuAction),
        ]

    # Steps shared by the menu actions

    def ShowNews(self) -> None:
        if not self.NewsEnabled:
            print("News is disabled.")
            return
        try:
            print(f"Latest News:\n\n {FetchNews(self.Branch).news}\n")
        except HyprClaudeError as e:
            print(f"> {e}")

    def CheckVersion(self) -> VersionStatus | None:
        """Print how the installed version compares; None if the latest is unavailable."""
        if not self.NewsEnabled:
            print(">> NEWS is disabled - cannot match update at your own risk.")
            return None
        print(">> Starting Matcher")
        try:
            Latest = FetchNews(self.Branch)
        except HyprClaudeError as e:
            print(f"> {e}")
            return None
        try:
            Status = CompareVersions(self.Paths, Latest)
        except HyprClaudeError as e:
            print(f"> {e}")
            Status = VersionStatus(Latest, None)
        self.PrintVersionStatus(Status)
        return Status

    def PrintVersionStatus(self, Status: VersionStatus) -> None:
        New = Status.Latest.meta
        if Status.Installed is None:
            print(f"> No installed version info found - latest is V-{New.Version}.")
            return
        Old = Status.Installed.meta
        if Status.Conflicted:
            Summary = "Provider/branch does not match the source - Warning any-update could break existing connections..."
        elif Status.Outdated:
            Summary = "Update available!"
        else:
            Summary = "No Issues!"
        print(
            f"""
--- Matcher ---
>> Source: V-{Old.Version}, P-{Old.Provider}, B-{Old.Branch}...
>> Git: V-{New.Version}, P-{New.Provider}, B-{New.Branch}...
--- Details ---
Provider: {"Passed, Matches." if New.Provider == Old.Provider else "!! Conflicted, Provider does not match source. !!"}
Branch: {"Passed, Matches." if New.Branch == Old.Branch else "!! Conflicted, Branch does not match source. !!"}
Version: {"!! Hyprclaude is running an outdated version. !!" if Status.Outdated else "Hyprclaude is running latest."}
--- {Summary} ---
>> Matcher finished.
        """
        )

    def OfferBackup(self) -> None:
        if AskPermission(
            f"> Perform backup before installing its recommended - it will be stored at {self.Paths.Backups}."
        ):
            print(f">> Backup finished - stored at {RunBackup(self.Paths)}")

    def Install(self) -> None:
        print(f"> Requesting GIT ({self.Branch}).")
        RunInstall(self.Paths, self.Branch)
        self.Installed = True
        print(f"> HyprClaude has been installed to {self.Paths.Config}...")

    def OfferLink(self) -> None:
        if IsMainLinked(self.Paths):
            print("> Skipped auto linker - Existing Link.")
            return
        print(
            r"""
                           - !! IMPORTANT !! -
Auto-linker tries to inject the Hypr-Claude into the hyprland main file 
 |-> no: you must manually require and link hypr-claude into your main file.
  \_ -> yes: tries to inject hypr-claude into main-file. 
            -->
    """
        )
        if not AskPermission("Use Auto-link to main?"):
            print(">Auto-Link choice skipped - you must manually link it.")
            return
        if not AskPermission(
            "> Confirm Use Auto-link.. It will try to append the link to the bottom of your main hyprland file..."
        ):
            print("> Auto-Link confirm choice skipped - you must manually link it.")
            return
        LinkMain(self.Paths)
        print("> Linked...")

    # Menu actions: return True to close the installer. Mainloop prints any HyprClaudeError,
    # so a failed step also stops the steps after it.

    def InstallMenuAction(self) -> bool:
        print(">> Main Installer.")
        self.OfferBackup()
        self.Install()
        self.OfferLink()
        return False

    def UpdateMenuAction(self) -> bool:
        print(">> Update")
        Status = self.CheckVersion()
        if (
            Status
            and Status.Conflicted
            and not AskPermission(
                "> Source data conflicts with git data are you sure you want to update, this could wipe data or break it..."
            )
        ):
            print("Update-stopped.")
            return False
        print(f"> News: {Status.Latest.news if Status else '-unavailable-'}")
        self.OfferBackup()
        if AskPermission(
            "> This will override any changes you made in hyprclaude.lua - If you edited the code do not update it, create an fork for it."
        ):
            self.Install()
        return False

    def CheckUpdatesMenuAction(self) -> bool:
        print("> Checking for updates...")
        self.CheckVersion()
        return False

    def BackupsMenuAction(self) -> bool:
        print(">> Backups")
        if not self.Paths.Backups.is_dir():
            print("> No backups yet.")
            return False
        print("> Requesting File-manager..\n")
        try:
            subprocess.run(
                ["xdg-open", self.Paths.Backups],
                check=True,
                stdout=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
            )
        except (subprocess.SubprocessError, OSError):
            print(f"> File manager error its at: '{self.Paths.Backups}'")
        return False

    def CleanMenuAction(self) -> bool:
        print(">> Cleaner")
        if not AskPermission(
            f"Are you sure you want to clear the install data, the following items will be removed:\n > {self.Paths.Backups} (restore points before changes)\n > {self.Paths.Work} (git-copy)\n   --confirm deletion"
        ) or not AskPermission(
            "Confirm your choice it will wipe the backups/build-data."
        ):
            print("> clean-cancelled.")
            return False
        try:
            for folder in (self.Paths.Backups, self.Paths.Work):
                if folder.exists():
                    shutil.rmtree(folder)
        except OSError as e:
            raise HyprClaudeError(f"Clean failed: {e}") from e
        print(">> Backups and build-data removed, closing.")
        return True

    def ExitMenuAction(self) -> bool:
        print(">> Exited")
        return True

    def Pickint(self, Header: str = "") -> int | None:
        try:
            return int(input(f"{Header} ~> ")) - 1
        except ValueError:
            return None

    def RunChoice(self, Choice: int) -> bool:
        try:
            return self.Choices[Choice][1]()
        except HyprClaudeError as e:
            print(f">> {e}")
            return False

    def Mainloop(self) -> None:
        try:
            self.ShowNews()
            ShowMenu = True
            while True:
                if ShowMenu:
                    print("> Installer:")
                    for Index, Item in enumerate(self.Choices):
                        print(f"        - {Index + 1}: {Item[0]}")
                Choice = self.Pickint()
                ShowMenu = Choice is not None and 0 <= Choice < len(self.Choices)
                if Choice is None or not ShowMenu:
                    print("> no-target.")
                elif self.RunChoice(Choice):
                    break
        except (KeyboardInterrupt, EOFError):
            print()
        print(
            f"Installer finished - {'Enjoy hyprclaude!' if self.Installed else 'Goodbye.'}"
        )


def ParseArgs() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="HyprClaude installer/updater for Linux + Hyprland."
    )
    parser.add_argument("--disable-news", action="store_true")
    parser.add_argument(
        "--branch",
        default=DefaultBranch,
        help="branch to install and check for updates (default: %(default)s)",
    )
    return parser.parse_args()


def main() -> None:
    if sys.platform != "linux":
        sys.exit(
            f">> This installer script is only for linux/hyprland, {sys.platform} is not supported."
        )
    args = ParseArgs()
    print("* Lazy-Hyprclaude-installer *")
    if not AskPermission(
        "Allow the Installer to create temporary data and backups - required?"
    ):
        print("> Installer-Aborted.")
        sys.exit(2)
    paths = Paths.default()
    try:
        paths.Validate()
    except HyprClaudeError as e:
        sys.exit(f">> {e}")
    Program(paths, args.branch, not args.disable_news).Mainloop()


if __name__ == "__main__":
    main()
