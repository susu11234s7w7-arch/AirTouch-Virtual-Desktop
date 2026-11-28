import ctypes
import os
import shutil
import subprocess
from pathlib import Path


def resolve_app_executable(tile_id):
    """Resolve the Windows executable path for supported launcher apps."""
    local_app_data = Path(os.environ.get("LOCALAPPDATA", ""))
    app_data = Path(os.environ.get("APPDATA", ""))
    user_profile = Path(os.environ.get("USERPROFILE", ""))
    program_files = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
    program_files_x86 = Path(
        os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    )
    windows_root = Path(os.environ.get("SystemRoot", r"C:\Windows"))

    if tile_id == "antigravity":
        candidates = (
            local_app_data / "Programs/antigravity/Antigravity.exe",
            local_app_data / "Programs/Antigravity IDE/Antigravity IDE.exe",
        )
        for path in candidates:
            if path.is_file():
                return str(path)
        return shutil.which("antigravity")

    if tile_id == "telegram":
        candidates = (
            app_data / "Telegram Desktop/Telegram.exe",
            local_app_data / "Telegram Desktop/Telegram.exe",
            program_files / "Telegram Desktop/Telegram.exe",
        )
        for path in candidates:
            if path.is_file():
                return str(path)
        return shutil.which("Telegram.exe") or shutil.which("Telegram")

    if tile_id == "psiphon":
        search_dirs = (
            Path(r"D:\تطبيقات\psiphon-"),
            Path(r"D:\تطبيقات"),
            user_profile / "Desktop",
            user_profile / "Downloads",
            local_app_data / "Psiphon3",
        )
        for directory in search_dirs:
            if directory.is_dir():
                matches = sorted(
                    (
                        p
                        for p in directory.glob("*psiphon*.exe")
                        if p.is_file() and p.suffix.lower() == ".exe"
                    ),
                    reverse=True,
                )
                if matches:
                    return str(matches[0])
        return shutil.which("psiphon3.exe") or shutil.which("psiphon.exe")

    if tile_id == "pycharm":
        for root in (program_files / "JetBrains", local_app_data / "Programs"):
            if root.is_dir():
                matches = sorted(root.glob("PyCharm*/bin/pycharm64.exe"), reverse=True)
                if matches and matches[0].is_file():
                    return str(matches[0])
        return shutil.which("pycharm64.exe") or shutil.which("pycharm")

    static_candidates = {
        "chrome": (
            program_files / "Google/Chrome/Application/chrome.exe",
            program_files_x86 / "Google/Chrome/Application/chrome.exe",
            local_app_data / "Google/Chrome/Application/chrome.exe",
        ),
        "vscode": (
            local_app_data / "Programs/Microsoft VS Code/Code.exe",
            program_files / "Microsoft VS Code/Code.exe",
            program_files_x86 / "Microsoft VS Code/Code.exe",
        ),
        "edge": (
            program_files / "Microsoft/Edge/Application/msedge.exe",
            program_files_x86 / "Microsoft/Edge/Application/msedge.exe",
        ),
        "explorer": (windows_root / "explorer.exe",),
        "calculator": (windows_root / "System32/calc.exe",),
        "notepad": (windows_root / "System32/notepad.exe",),
        "settings": (windows_root / "ImmersiveControlPanel/SystemSettings.exe",),
    }

    for path in static_candidates.get(tile_id, ()):
        if path.is_file():
            return str(path)

    which_names = {
        "chrome": ("chrome.exe", "chrome"),
        "vscode": ("code",),
        "edge": ("msedge.exe", "msedge"),
    }
    for name in which_names.get(tile_id, ()):
        found = shutil.which(name)
        if found:
            return found

    return None


class WindowsCommandExecutor:
    """Execute explicitly approved desktop and application commands on Windows."""

    def __init__(self):
        if os.name != "nt":
            raise OSError("This executor supports Windows only.")

        self.user32 = ctypes.windll.user32

    def minimize_all(self):
        """Send Win + D to show the Windows desktop."""
        VK_LWIN = 0x5B
        VK_D = 0x44
        KEYUP = 0x0002

        self.user32.keybd_event(VK_LWIN, 0, 0, 0)
        self.user32.keybd_event(VK_D, 0, 0, 0)
        self.user32.keybd_event(VK_D, 0, KEYUP, 0)
        self.user32.keybd_event(VK_LWIN, 0, KEYUP, 0)

        return "MINIMIZE_ALL executed"

    def show_desktop(self):
        """Minimize standard windows without toggling already-minimized ones."""
        WM_COMMAND = 0x0111
        MINIMIZE_ALL_WPARAM = 419
        tray_hwnd = self.user32.FindWindowW("Shell_TrayWnd", None)
        if tray_hwnd and self.user32.PostMessageW(
            tray_hwnd, WM_COMMAND, MINIMIZE_ALL_WPARAM, 0
        ):
            return "SHOW_DESKTOP executed"

        VK_LWIN = 0x5B
        VK_M = 0x4D
        KEYUP = 0x0002
        self.user32.keybd_event(VK_LWIN, 0, 0, 0)
        self.user32.keybd_event(VK_M, 0, 0, 0)
        self.user32.keybd_event(VK_M, 0, KEYUP, 0)
        self.user32.keybd_event(VK_LWIN, 0, KEYUP, 0)
        return "SHOW_DESKTOP executed"

    def find_vscode(self):
        return resolve_app_executable("vscode")

    def find_chrome(self):
        return resolve_app_executable("chrome")

    def find_edge(self):
        return resolve_app_executable("edge")

    def find_antigravity(self):
        return resolve_app_executable("antigravity")

    def find_telegram(self):
        return resolve_app_executable("telegram")

    def find_psiphon(self):
        return resolve_app_executable("psiphon")

    def find_pycharm(self):
        return resolve_app_executable("pycharm")

    def _launch_system_app(self, executable, command_name, set_cwd=False):
        """Launch a standard Windows executable via subprocess."""
        kwargs = {}
        if set_cwd:
            exe_path = Path(executable)
            if exe_path.parent.is_dir():
                kwargs["cwd"] = str(exe_path.parent)
        subprocess.Popen([executable], **kwargs)
        return f"{command_name} executed"

    def open_antigravity(self):
        """Launch Antigravity IDE when installed."""
        executable = self.find_antigravity()
        if not executable:
            return "ANTIGRAVITY_NOT_FOUND"
        return self._launch_system_app(executable, "OPEN_ANTIGRAVITY", set_cwd=True)

    def open_telegram(self):
        """Launch Telegram Desktop when installed."""
        executable = self.find_telegram()
        if not executable:
            return "TELEGRAM_NOT_FOUND"
        return self._launch_system_app(executable, "OPEN_TELEGRAM", set_cwd=True)

    def open_psiphon(self):
        """Launch Psiphon VPN when installed."""
        executable = self.find_psiphon()
        if not executable:
            return "PSIPHON_NOT_FOUND"
        return self._launch_system_app(executable, "OPEN_PSIPHON", set_cwd=True)

    def open_pycharm(self):
        """Launch JetBrains PyCharm when installed."""
        executable = self.find_pycharm()
        if not executable:
            return "PYCHARM_NOT_FOUND"
        return self._launch_system_app(executable, "OPEN_PYCHARM", set_cwd=True)

    def open_vscode(self):
        """Launch VS Code or display a missing-installation warning."""
        vscode_path = self.find_vscode()

        if not vscode_path:
            self.user32.MessageBoxW(
                0,
                "Visual Studio Code is not installed or could not be found.",
                "AirTouch Virtual Desktop",
                0x30,
            )
            return "VSCODE_NOT_FOUND"

        return self._launch_system_app(vscode_path, "OPEN_VSCODE")

    def open_chrome(self):
        """Launch Google Chrome when installed."""
        executable = self.find_chrome()
        if not executable:
            return "CHROME_NOT_FOUND"
        return self._launch_system_app(executable, "OPEN_CHROME")

    def open_explorer(self):
        """Launch Windows File Explorer."""
        return self._launch_system_app("explorer.exe", "OPEN_EXPLORER")

    def open_calculator(self):
        """Launch Windows Calculator."""
        return self._launch_system_app("calc.exe", "OPEN_CALCULATOR")

    def open_notepad(self):
        """Launch Windows Notepad."""
        return self._launch_system_app("notepad.exe", "OPEN_NOTEPAD")

    def open_edge(self):
        """Launch Microsoft Edge when installed."""
        executable = self.find_edge()
        if not executable:
            return "EDGE_NOT_FOUND"
        return self._launch_system_app(executable, "OPEN_EDGE")

    def open_settings(self):
        """Open the Windows Settings URI through the registered shell handler."""
        os.startfile("ms-settings:")
        return "OPEN_SETTINGS executed"


if __name__ == "__main__":
    import sys

    executor = WindowsCommandExecutor()

    cli_actions = {
        "minimize": executor.minimize_all,
        "antigravity": executor.open_antigravity,
        "telegram": executor.open_telegram,
        "psiphon": executor.open_psiphon,
        "pycharm": executor.open_pycharm,
        "chrome": executor.open_chrome,
        "vscode": executor.open_vscode,
        "explorer": executor.open_explorer,
        "edge": executor.open_edge,
        "settings": executor.open_settings,
        "calculator": executor.open_calculator,
        "notepad": executor.open_notepad,
    }

    if len(sys.argv) != 2:
        print("Usage:")
        for key in cli_actions:
            print(f"python windows_command_executor.py {key}")
        raise SystemExit(1)

    command = sys.argv[1].lower()
    action = cli_actions.get(command)
    if action is None:
        print(f"Unknown command: {command}")
        raise SystemExit(1)

    print(action())
