"""Runtime environment setup that must happen before Kivy is imported."""
from __future__ import annotations

import os
from pathlib import Path
from typing import MutableMapping


def configure_android_kivy_home(env: MutableMapping[str, str] | None = None) -> str | None:
    """Place Kivy's writable cache under Android's app-private directory.

    An explicit KIVY_HOME remains authoritative. Desktop runs are unchanged.
    """
    target = os.environ if env is None else env
    private_dir = target.get("ANDROID_PRIVATE")
    if not private_dir or target.get("KIVY_HOME"):
        return target.get("KIVY_HOME")

    home = Path(private_dir) / ".kivy"
    home.mkdir(parents=True, exist_ok=True)
    value = str(home)
    target["KIVY_HOME"] = value
    return value
