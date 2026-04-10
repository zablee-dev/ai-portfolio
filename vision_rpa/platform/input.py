from __future__ import annotations

import platform
from dataclasses import dataclass


@dataclass(slots=True)
class InputPlatformAdapter:
    select_all_keys: tuple[str, str]


def build_input_adapter() -> InputPlatformAdapter:
    system_name = platform.system()
    if system_name == "Darwin":
        return InputPlatformAdapter(select_all_keys=("command", "a"))
    return InputPlatformAdapter(select_all_keys=("ctrl", "a"))
