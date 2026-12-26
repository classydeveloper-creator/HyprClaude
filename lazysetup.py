import shutil
import subprocess
import sys
from pathlib import Path

print("* Lazy Hyprclaude installer *\n> Checking Depends...")
hyprlandTarget = "~/.config/hypr"
mainTarget = "hyprland.lua"
gitRepo = "https://github.com/classydeveloper-creator/HyprClaude"
PhasingFolder = Path("/tmp/hyprclaude")
shutil.rmtree(PhasingFolder,ignore_errors=True)
PhasingFolder.mkdir(parents=True,exist_ok=True)
HyprFolder = Path(hyprlandTarget).expanduser()
if not HyprFolder.is_dir():
    raise FileNotFoundError(
        f"Hyprland config is not setup at ({hyprlandTarget}) or you not using hyprland."
    )
MainFile = HyprFolder / mainTarget
if not MainFile:
    raise FileNotFoundError(
        f"Hyprland config dose not have a main file? add '{mainTarget}' to ({hyprlandTarget})"
    )
print("> Passed...")
Choice = input("Install HyprClaude? (Y/N): ")
if Choice.lower() != "y":
    print("Instal Aborted.")
    sys.exit()
print("Installing...")
subprocess.run(["git","clone",gitRepo,str(PhasingFolder)],check=True)
print("Install Finished...")
SrcFolder = Path(PhasingFolder / "src")
if not SrcFolder.is_dir():
    raise FileNotFoundError(f"'{SrcFolder}' dose not exist.")
HyprclaudeFile = Path(SrcFolder / "hyprclaude.lua")
if not HyprclaudeFile:
    raise FileNotFoundError(f"'{HyprclaudeFile}' dose not exist.")
HyprclaudeFile.copy(HyprFolder)
print("Auto-linker tries to inject the Hypr-Claude into the hyprland main file \n > no: you must manually require and link hyprclaude to your main. \n > tries to inject hyprclaude into main.")
Choice = input("Use Auto-link to main? (Y/N): ")
if Choice.lower() != "y":
    print("Auto-Link choice skipped - you must manually link it.")
    sys.exit()
Choice = input("Confirm Use Auto-link it could break or cause issues? (Y/N):")
if Choice.lower() != "y":
    print("Auto-Link choice skipped - you must manually link it.")
    sys.exit()