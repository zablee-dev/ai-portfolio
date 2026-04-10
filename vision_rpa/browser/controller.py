from __future__ import annotations

import csv
import os
import platform
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class BrowserSpec:
    name: str
    executable_candidates: list[str]


@dataclass(slots=True)
class BrowserSession:
    name: str
    executable: str
    url: str
    profile_dir: Path
    process: subprocess.Popen[str]

    @property
    def pid(self) -> int:
        return int(self.process.pid)


class BrowserController:
    def __init__(self) -> None:
        self._system_name = platform.system()
        self._browsers = self._build_specs()
        self._sessions: dict[str, BrowserSession] = {}

    def available_browsers(self) -> list[str]:
        return [name for name, spec in self._browsers.items() if self._resolve_executable(spec) is not None]

    def launch(self, browser_name: str, url: str) -> BrowserSession:
        normalized = browser_name.lower()
        spec = self._browsers[normalized]
        executable = self._resolve_executable(spec)
        if executable is None:
            raise RuntimeError(f"Browser not installed: {browser_name}")
        profile_dir = Path(tempfile.mkdtemp(prefix=f"vision_rpa_{normalized}_"))

        process = subprocess.Popen(
            [executable, *self._build_launch_args(normalized, url, profile_dir)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        session = BrowserSession(
            name=normalized,
            executable=executable,
            url=url,
            profile_dir=profile_dir,
            process=process,
        )
        self._sessions[normalized] = session
        return session

    def focus(self, browser_name: str, extra_keywords: list[str] | None = None) -> bool:
        _ = extra_keywords
        session = self._sessions.get(browser_name.lower())
        if session is None or session.process.poll() is not None:
            return False
        pid_set = self._collect_pid_tree(session.pid)
        return self._focus_by_pid_set(pid_set)

    def _focus_by_pid_set(self, pid_set: set[int]) -> bool:
        if self._system_name == "Windows":
            return self._focus_windows_pid_set(pid_set)
        if self._system_name == "Darwin":
            return self._focus_macos_pid_set(pid_set)
        if self._system_name == "Linux":
            return self._focus_linux_pid_set(pid_set)
        raise RuntimeError(f"Unsupported operating system: {self._system_name}")

    def _focus_windows_pid_set(self, pid_set: set[int]) -> bool:
        import win32con
        import win32gui
        import win32process
        from win32com.client import Dispatch

        candidates: list[tuple[int, int]] = []

        def enum_handler(hwnd: int, _ctx) -> None:
            if not win32gui.IsWindowVisible(hwnd):
                return
            if win32gui.GetParent(hwnd):
                return
            _thread_id, window_pid = win32process.GetWindowThreadProcessId(hwnd)
            if window_pid not in pid_set:
                return
            left, top, right, bottom = win32gui.GetWindowRect(hwnd)
            area = max((right - left) * (bottom - top), 0)
            candidates.append((area, hwnd))

        win32gui.EnumWindows(enum_handler, None)
        if not candidates:
            return False

        candidates.sort(reverse=True)
        hwnd = candidates[0][1]
        shell = Dispatch("WScript.Shell")
        shell.SendKeys("%")

        try:
            if win32gui.IsIconic(hwnd):
                win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            else:
                win32gui.ShowWindow(hwnd, win32con.SW_SHOW)
            win32gui.BringWindowToTop(hwnd)
            win32gui.SetForegroundWindow(hwnd)
            return win32gui.GetForegroundWindow() == hwnd
        except Exception:
            return False

    def _focus_macos_pid_set(self, pid_set: set[int]) -> bool:
        for pid in sorted(pid_set, reverse=True):
            script = f'''
            tell application "System Events"
                set frontmost of the first process whose unix id is {pid} to true
            end tell
            '''
            result = subprocess.run(
                ["osascript", "-e", script],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if result.returncode == 0:
                return True
        return False

    def _focus_linux_pid_set(self, pid_set: set[int]) -> bool:
        for pid in sorted(pid_set, reverse=True):
            result = subprocess.run(
                ["xdotool", "search", "--onlyvisible", "--pid", str(pid), "windowactivate"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if result.returncode == 0:
                return True
        return False

    def _resolve_executable(self, spec: BrowserSpec) -> str | None:
        for candidate in spec.executable_candidates:
            expanded = os.path.expandvars(candidate)
            if Path(expanded).exists():
                return expanded
            resolved = shutil.which(candidate)
            if resolved:
                return resolved
        return None

    def _build_launch_args(self, browser_name: str, url: str, profile_dir: Path) -> list[str]:
        if browser_name in {"chrome", "brave", "opera"}:
            return [
                f"--user-data-dir={profile_dir}",
                "--new-window",
                "--no-first-run",
                "--no-default-browser-check",
                url,
            ]
        if browser_name == "firefox":
            return ["-new-instance", "-profile", str(profile_dir), url]
        return [url]

    def _collect_pid_tree(self, root_pid: int) -> set[int]:
        if self._system_name == "Windows":
            return self._collect_pid_tree_windows(root_pid)
        return self._collect_pid_tree_posix(root_pid)

    def _collect_pid_tree_windows(self, root_pid: int) -> set[int]:
        command = (
            "Get-CimInstance Win32_Process | "
            "Select-Object ProcessId, ParentProcessId | "
            "ConvertTo-Csv -NoTypeInformation"
        )
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", command],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            check=False,
        )
        if result.returncode != 0 or not result.stdout.strip():
            return {root_pid}

        children_by_parent: dict[int, set[int]] = {}
        for row in csv.DictReader(result.stdout.splitlines()):
            try:
                pid = int(row["ProcessId"])
                parent_pid = int(row["ParentProcessId"])
            except (KeyError, TypeError, ValueError):
                continue
            children_by_parent.setdefault(parent_pid, set()).add(pid)

        return self._walk_pid_tree(root_pid, children_by_parent)

    def _collect_pid_tree_posix(self, root_pid: int) -> set[int]:
        children_by_parent: dict[int, set[int]] = {}
        pending = [root_pid]
        visited: set[int] = set()

        while pending:
            current = pending.pop()
            if current in visited:
                continue
            visited.add(current)
            result = subprocess.run(
                ["pgrep", "-P", str(current)],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                check=False,
            )
            if result.returncode not in {0, 1}:
                continue
            child_pids = set()
            for line in result.stdout.splitlines():
                try:
                    child_pid = int(line.strip())
                except ValueError:
                    continue
                child_pids.add(child_pid)
                pending.append(child_pid)
            if child_pids:
                children_by_parent[current] = child_pids

        return self._walk_pid_tree(root_pid, children_by_parent)

    def _walk_pid_tree(self, root_pid: int, children_by_parent: dict[int, set[int]]) -> set[int]:
        pid_set: set[int] = set()
        stack = [root_pid]
        while stack:
            current = stack.pop()
            if current in pid_set:
                continue
            pid_set.add(current)
            stack.extend(children_by_parent.get(current, set()))
        return pid_set

    def _build_specs(self) -> dict[str, BrowserSpec]:
        if self._system_name == "Windows":
            return {
                "chrome": BrowserSpec("chrome", [
                    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                    "chrome",
                ]),
                "firefox": BrowserSpec("firefox", [
                    r"C:\Program Files\Mozilla Firefox\firefox.exe",
                    "firefox",
                ]),
                "brave": BrowserSpec("brave", [
                    r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
                    "brave",
                ]),
                "opera": BrowserSpec("opera", [
                    r"%LOCALAPPDATA%\Programs\Opera\opera.exe",
                    "opera",
                ]),
            }
        if self._system_name == "Darwin":
            return {
                "chrome": BrowserSpec("chrome", ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]),
                "firefox": BrowserSpec("firefox", ["/Applications/Firefox.app/Contents/MacOS/firefox"]),
                "brave": BrowserSpec("brave", ["/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"]),
                "opera": BrowserSpec("opera", ["/Applications/Opera.app/Contents/MacOS/Opera"]),
            }
        return {
            "chrome": BrowserSpec("chrome", ["google-chrome", "chrome", "chromium"]),
            "firefox": BrowserSpec("firefox", ["firefox"]),
            "brave": BrowserSpec("brave", ["brave-browser", "brave"]),
            "opera": BrowserSpec("opera", ["opera"]),
        }
