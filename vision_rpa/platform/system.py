from __future__ import annotations

import platform
import subprocess
from abc import ABC, abstractmethod
from typing import Sequence

class WindowManager(ABC):
    @abstractmethod
    def launch_browser(self, executable: str, args: Sequence[str]) -> subprocess.Popen[str]:
        raise NotImplementedError

    @abstractmethod
    def focus_window(self, title_keywords: Sequence[str]) -> bool:
        raise NotImplementedError


class WindowsWindowManager(WindowManager):
    def launch_browser(self, executable: str, args: Sequence[str]) -> subprocess.Popen[str]:
        return subprocess.Popen([executable, *args], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True)

    def focus_window(self, title_keywords: Sequence[str]) -> bool:
        import win32con
        import win32gui
        import win32process
        from win32com.client import Dispatch

        keywords = [keyword.lower() for keyword in title_keywords]

        def match_title(hwnd: int) -> bool:
            title = win32gui.GetWindowText(hwnd).lower()
            return bool(title) and any(keyword in title for keyword in keywords)

        def match_process(hwnd: int) -> bool:
            try:
                _thread_id, process_id = win32process.GetWindowThreadProcessId(hwnd)
                handle = win32gui.GetParent(hwnd)
                _ = handle
                import win32api
                import win32con as _win32con
                process = win32api.OpenProcess(_win32con.PROCESS_QUERY_INFORMATION | _win32con.PROCESS_VM_READ, False, process_id)
                executable = win32process.GetModuleFileNameEx(process, 0).lower()
                return any(keyword in executable for keyword in keywords)
            except Exception:
                return False

        windows: list[int] = []

        def enum_handler(hwnd: int, _ctx) -> None:
            if not win32gui.IsWindowVisible(hwnd):
                return
            if match_title(hwnd) or match_process(hwnd):
                windows.append(hwnd)

        win32gui.EnumWindows(enum_handler, None)
        if not windows:
            return False

        shell = Dispatch("WScript.Shell")
        shell.SendKeys("%")
        hwnd = windows[0]
        try:
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(hwnd)
            return True
        except Exception:
            return False
        return False


class MacOSWindowManager(WindowManager):
    def launch_browser(self, executable: str, args: Sequence[str]) -> subprocess.Popen[str]:
        return subprocess.Popen([executable, *args], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True)

    def focus_window(self, title_keywords: Sequence[str]) -> bool:
        script = """
        tell application "System Events"
            set frontmost of the first process whose name contains "{name}" to true
        end tell
        """
        for keyword in title_keywords:
            result = subprocess.run(
                ["osascript", "-e", script.format(name=keyword)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if result.returncode == 0:
                return True
        return False


class LinuxWindowManager(WindowManager):
    def launch_browser(self, executable: str, args: Sequence[str]) -> subprocess.Popen[str]:
        return subprocess.Popen([executable, *args], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True)

    def focus_window(self, title_keywords: Sequence[str]) -> bool:
        for keyword in title_keywords:
            result = subprocess.run(
                ["xdotool", "search", "--name", keyword, "windowactivate"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if result.returncode == 0:
                return True
        return False


def build_window_manager() -> WindowManager:
    system_name = platform.system()
    if system_name == "Windows":
        return WindowsWindowManager()
    if system_name == "Darwin":
        return MacOSWindowManager()
    if system_name == "Linux":
        return LinuxWindowManager()
    raise RuntimeError(f"Unsupported operating system: {system_name}")
