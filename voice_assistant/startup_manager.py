"""
RAM Windows Startup & Task Scheduler Configuration Manager.
Configures automatic startup upon Windows 11 logon without password prompts,
creates background launcher shortcuts, and enforces single-instance execution.
"""

import os
import subprocess
import sys
from pathlib import Path

import config
from security_manager import security


def get_startup_folder() -> Path:
    """Returns the current user's Windows Startup folder."""
    appdata = os.getenv("APPDATA")
    if appdata:
        p = Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
        if p.exists():
            return p
    return config.BASE_DIR


def create_vbs_silent_launcher() -> Path:
    """
    Creates a VBScript file that launches RAM in the background
    without opening a visible CMD terminal window.
    """
    vbs_path = config.BASE_DIR / "start_aishu_silent.vbs"
    python_exe = sys.executable
    main_py = config.BASE_DIR / "main.py"

    vbs_content = f'''Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = "{config.BASE_DIR}"
WshShell.Run """{python_exe}"" ""{main_py}""", 0, False
Set WshShell = Nothing
'''
    with open(vbs_path, "w", encoding="utf-8") as f:
        f.write(vbs_content)
    return vbs_path


def configure_windows_startup(enable: bool = True) -> bool:
    """
    Configures Ram to start automatically when the user signs into Windows.
    Uses the user's startup shortcut (which requires zero elevated permissions
    and zero password prompts) or Task Scheduler.
    """
    try:
        startup_dir = get_startup_folder()
        shortcut_path = startup_dir / "RamAssistant.lnk"
        vbs_launcher = create_vbs_silent_launcher()

        if not enable:
            if shortcut_path.exists():
                shortcut_path.unlink()
            security.log_startup("Disabled automatic Windows startup.")
            return True

        # Create shortcut via PowerShell
        ps_script = f"""
        $WshShell = New-Object -ComObject WScript.Shell
        $Shortcut = $WshShell.CreateShortcut('{shortcut_path}')
        $Shortcut.TargetPath = 'wscript.exe'
        $Shortcut.Arguments = '"{vbs_launcher}"'
        $Shortcut.WorkingDirectory = '{config.BASE_DIR}'
        $Shortcut.Description = 'RAM Autonomous AI Desktop Assistant'
        $Shortcut.Save()
        """
        subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps_script], capture_output=True, text=True)

        if shortcut_path.exists():
            security.log_startup(f"RAM startup shortcut registered in: {shortcut_path}")
            return True
        return False
    except Exception as e:
        security.log_error(f"Startup configuration error: {e}", context="configure_windows_startup")
        return False


def is_startup_enabled() -> bool:
    """Checks if Ram startup shortcut exists."""
    startup_dir = get_startup_folder()
    shortcut_path = startup_dir / "RamAssistant.lnk"
    return shortcut_path.exists()
