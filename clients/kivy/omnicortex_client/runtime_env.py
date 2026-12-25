# Copyright (c) 2026 Alisha Faye
# SPDX-License-Identifier: BUSL-1.1
# Change-Date: 2030-12-25 -> AGPL-3.0-or-later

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
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Kivy 2.3.1 attempts to copy its optional bundled logo directory only
    # when KIVY_HOME/icon is absent. python-for-android can deny that copy on
    # Android even though the private cache root itself is writable. The app
    # does not use Kivy's desktop window icons, so create the optional target
    # directory before importing Kivy and keep it owner-writable.
    icon_dir = home / "icon"
    icon_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.chmod(home, 0o700)
        os.chmod(icon_dir, 0o700)
    except OSError:
        pass
    value = str(home)
    target["KIVY_HOME"] = value
    return value
