import argparse
import json
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib import request

parser = argparse.ArgumentParser(
    description="HyprClaude installer/updater for Linux + Hyprland."
)
parser.add_argument("--disable-news", action="store_true")
args = parser.parse_args()

print("* Lazy-Hyprclaude-installer *")
sysplat = sys.platform
if sysplat in ("win32", "darwin"):
    raise NotImplementedError(
        f"This installer script is only for linux/hyprland, {sysplat} is not supported."
    )


def AskPermission(Question: str):
    return input(f"-> {Question} (Y/N):").lower() == "y"


if not AskPermission("Start installer - this will create tmp data?"):
    print("Install Aborted.")
    sys.exit()


class DCloud:
    gitnews = "https://raw.githubusercontent.com/classydeveloper-creator/HyprClaude/refs/heads/main/meta.json"
    gitRepo = "https://github.com/classydeveloper-creator/HyprClaude.git"


class DHyprland:
    Config = Path("~/.config/hypr").expanduser()
    Main = Config / "hyprland.lua"

    def __init__(self) -> None:
        if not self.Config.is_dir():
            raise FileNotFoundError(
                f"Hyprland config is not setup at ({self.Config}), Do you have hyprland installed?"
            )
        if not self.Main.is_file():
            raise FileNotFoundError(
                f"Hyprland config has no main file? add '{self.Main}' to ({self.Config})"
            )


class DInstaller:
    WorkFolder: Path = Path("/tmp/hyprclaude")
    Build: Path = WorkFolder / "build"
    # Builder
    Source: Path = Build / "src"
    Content: Path = Source / "hyprclaude.lua"
    # Backups
    Backup: Path = WorkFolder / "backups"

    def __init__(self) -> None:
        self.WorkFolder.mkdir(parents=True, exist_ok=True)
        shutil.rmtree(self.WorkFolder / "build", ignore_errors=True)
        self.Build.mkdir(parents=True, exist_ok=True)
        self.Backup.mkdir(parents=True, exist_ok=True)

    def checkBuild(self):
        if not self.Source.is_dir():
            raise FileNotFoundError(
                f"'{self.Source}' does not exist - src folder is required, malformed-build."
            )
        if not self.Content.is_file():
            raise FileNotFoundError(
                f"'{self.Content}' does not exist - main file was not found, malformed-build."
            )


class Directory:
    def __init__(self) -> None:
        self.Cloud: DCloud = DCloud()
        self.Hyprland: DHyprland = DHyprland()
        self.Installer: DInstaller = DInstaller()


print("Starting Installer...")
directory = Directory()
LinkerStart = "---#"
LinkerEnd = "#---"
LinkerHeader = f"{LinkerStart}Hyprclaude-Linked{LinkerEnd}"
LinkerBlock = f"""
{LinkerHeader}
local hyprclaude = require("hyprclaude")
hyprclaude:init()
{LinkerHeader}
"""


@dataclass
class Meta:
    Version: float
    Provider: str
    Branch: str

    @classmethod
    def from_dict(cls, data: dict) -> "Meta":
        required = {"Version": float, "Provider": str, "Branch": str}
        for key, expected_type in required.items():
            if key not in data:
                raise KeyError(f"Missing key: {key}")
            if not isinstance(data[key], expected_type):
                raise TypeError(
                    f"'{key}' expected {expected_type.__name__}, got {type(data[key]).__name__}"
                )
        return cls(**{k: data[k] for k in required})


def ParseMetaData() -> Meta:
    NewMeta = Meta(0, "?", "?")
    Lines = (
        Path(directory.Hyprland.Config / "hyprclaude.lua")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    EndLine = Lines[-1] if Lines else None
    if EndLine:
        Explode = EndLine.removeprefix(LinkerStart).removesuffix(LinkerEnd).split("~")
        if len(Explode) == 3:
            NewMeta.Version = float(Explode[0])
            NewMeta.Provider = str(Explode[1])
            NewMeta.Branch = str(Explode[2])
    return NewMeta


def RunBackup():
    print(">> Starting Backup...")
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    NewBackup = directory.Installer.Backup / now
    NewBackup.mkdir()
    ExistingHyprclaude = directory.Hyprland.Config / "hyprclaude.lua"
    ExistingMain = directory.Hyprland.Main
    if ExistingHyprclaude.is_file():
        shutil.copy(ExistingHyprclaude, NewBackup)
        print("Pervious hyprclaude saved.")
    shutil.copy(ExistingMain, NewBackup)
    shutil.make_archive(str(directory.Installer.Backup / now), "zip", NewBackup)
    shutil.rmtree(NewBackup)
    print(
        f">> Backup finished - The backup is stored at {directory.Installer.Backup / now}. (It is temporary move it out of /tmp if you want to keep it)"
    )


def ClearBuildData():
    for item in directory.Installer.Build.iterdir():
        if item.is_dir():
            shutil.rmtree(item)
        else:
            item.unlink()


def RunInstall(push: bool = True):
    ClearBuildData()
    try:
        subprocess.run(
            ["git", "clone", directory.Cloud.gitRepo, str(directory.Installer.Build)],
            check=True,
        )
        directory.Installer.checkBuild()
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        print(f">> Install failed: {e}")
        return
    if push:
        print(f"Install Finished - pushing to build to {directory.Hyprland.Config}...")
        shutil.copy(directory.Installer.Content, directory.Hyprland.Config)
        print(f"HyprClaude has been installed to {directory.Hyprland.Config}...")
    else:
        print(f"The build is installed at {directory.Installer.Build}...")


def IsMainLinked():
    with open(directory.Hyprland.Main, "r", encoding="utf-8") as file:
        if LinkerHeader in file.read():
            return True
    return False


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


def GetGitNews() -> GitNews:
    req = request.Request(directory.Cloud.gitnews)
    with request.urlopen(req) as response:
        data = json.load(response)
    return GitNews.from_dict(data)


def CheckVersionMatch():
    print("Matching verison:")
    News = GetGitNews()
    LatestMeta = News.meta
    SourceMeta = ParseMetaData()
    print(
        f"Source V-{SourceMeta.Version}, P-{SourceMeta.Provider}, B-{SourceMeta.Branch}"
    )
    print(
        f"Lastest V-{LatestMeta.Version}, P-{LatestMeta.Provider}, B-{LatestMeta.Branch}"
    )
    if (
        LatestMeta.Provider != SourceMeta.Provider
        or LatestMeta.Branch != SourceMeta.Branch
    ):
        print(
            "Provider does not match the source - Warning any-update could break existing code connections..."
        )
    if LatestMeta.Version > SourceMeta.Version:
        print("Hyprclaude is running an outdated version.")
    return News


def ShowNews():
    if args.disable_news:
        print("News is disabled.")
        return False
    try:
        print(f"Lastest News:\n\n {GetGitNews().news}\n")
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"Could not fetch news: {e}")
        return False
    return True


def RunLinker():
    if IsMainLinked():
        print("Skipped auto linker - Existing Link.")
        return
    print(
        r"""
                           - !! IMPORTANT !! -
Auto-linker tries to inject the Hypr-Claude into the hyprland main file 
 |-> no: you must manually require and link hypr-claude into your main file.
  \_ -> yes: tries to inject hypr-claude into main file.
    """
    )
    if not AskPermission("Use Auto-link to main?"):
        print("Auto-Link choice skipped - you must manually link it.")
        return
    if not AskPermission(
        "Confirm Use Auto-link.. It will try to append the link to the bottom of your main hyprland file..."
    ):
        print("Auto-Link confirm choice skipped - you must manually link it.")
        return
    print("Writing-Link...")
    with open(directory.Hyprland.Main, "a") as file:
        file.write(LinkerBlock)
    print("Linked...")


# Main-Program


def InstallMenuAction() -> bool:
    print(">> Main Installer.")
    if AskPermission(
        f"Perform backup before installing its recommended - it will be stored at {directory.Installer.Backup}."
    ):
        RunBackup()
    RunInstall()
    RunLinker()
    return False


def UpdateMenuAction() -> bool:
    print(">> Update")
    if AskPermission(
        f"Perform backup before installing its recommended - it will be stored at {directory.Installer.Backup}."
    ):
        RunBackup()
    if AskPermission(
        "This will override any changes you made in hyprclaude.lua - If you edited the code do not update it, create an fork for it."
    ):
        RunInstall()
    return False


def BackupsMenuAction() -> bool:
    print(">> Backups")
    print("Requesting File-manager..\n")
    try:
        subprocess.run(
            ["xdg-open", directory.Installer.Backup],
            check=True,
            stdout=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
        )
    except subprocess.SubprocessError:
        print(f"File manager error its at: '{directory.Installer.Backup}'")
    return False


def CleanMenuAction() -> bool:
    print(">> Cleaner")
    if not AskPermission(
        "Are you sure you want to clear the install data, the following items will be removed:\n > backups(restore points before changes)\n > build(git-copy)\n   --confirm deletion"
    ):
        print("clean-cancelled.")
        return False
    if not AskPermission("Confirm your choice it will wipe the backups/build-data."):
        print("clean-cancelled.")
        return False
    shutil.rmtree(directory.Installer.WorkFolder)
    print("Temp-data cleared.")
    return True


def CheckUpdatesMenuAction() -> bool:
    print("Checking for updates...")
    CheckVersionMatch()
    return False


def ExitMenuAction() -> bool:
    print(">> Exit")
    return True


Choices: list[tuple[str, Callable[[], bool]]] = [
    ("Install", InstallMenuAction),
    ("Update", UpdateMenuAction),
    ("Check Updates", CheckUpdatesMenuAction),
    ("Open Backups", BackupsMenuAction),
    ("Clean (Removes backups/builds)", CleanMenuAction),
    ("Exit", ExitMenuAction),
]


def Pickint(Header: str = "") -> int | None:
    try:
        return int(input(f"{Header} ~> ")) - 1
    except ValueError:
        return None


ShowNews()

NoSend = False
while True:
    if not NoSend:
        print("> Installer:")
        for Index, Item in enumerate(Choices):
            print(f"        - {Index + 1}: {Item[0]}")
    NoSend = False
    Choice = Pickint()
    if Choice is not None and 0 <= Choice < len(Choices):
        Call = Choices[Choice]
        if Call and Call[1]():
            break
    else:
        print(">> not-found.")
        NoSend = True

print("Goodbye.")