# Copyright (c) 2026 Alisha Faye
# SPDX-License-Identifier: BUSL-1.1
# Change-Date: 2030-12-25 -> AGPL-3.0-or-later

"""
The app's self-test: drives the real screens through a whole session, for an emulator or a desktop run in CI.

It runs only when `oc_selftest.json` is in the app's data folder. On Android that is the app's private storage,
which only `adb shell run-as` can write, and only on a debug build. Nothing in the app creates it.

    {"link": "https://10.0.2.2:8790/pair#c=…&fp=…", "name": "emulator", "shots": true}

Each step logs `[OC-SELFTEST] <step> ok|FAIL <detail>`, and the run ends with `[OC-SELFTEST] DONE pass=N fail=M`,
in Kivy's log (logcat on Android). Screenshots go to the data folder as `selftest-<n>-<step>.png`. A test harness
reads both: tests/android/run_selftest.sh, and tests/test_kivy_client.py on the desktop.
"""
from __future__ import annotations

import json
import os
import tempfile
import time

from kivy.clock import Clock
from kivy.logger import Logger

FILE = "oc_selftest.json"


def config(data_dir: str) -> dict | None:
    p = os.path.join(data_dir or "", FILE)
    if not data_dir or not os.path.exists(p):
        return None
    try:
        with open(p) as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        Logger.error(f"OC-SELFTEST: cannot read {p} ({e})")
        return None


class SelfTest:
    def __init__(self, app, cfg: dict, data_dir: str):
        self.app, self.cfg, self.dir = app, cfg, data_dir
        self.passed, self.failed, self.n = 0, 0, 0
        all_steps = [
            ("pair", self.pair), ("models", self.models), ("chat", self.chat), ("risk", self.risk),
            ("truth", self.truth), ("emotions", self.emotions), ("fix-cancel", self.fix_cancel),
            ("fix", self.fix), ("review", self.review), ("new-chat", self.new_chat),
            ("scan", self.scan), ("restart", self.restart), ("unpair", self.unpair),
        ]
        if os.environ.get("ANDROID_PRIVATE"):
            all_steps.insert(0, ("kivy-cache", self.kivy_cache))
        requested = cfg.get("steps")
        if requested is None:
            self.steps = all_steps
        else:
            by_name = dict(all_steps)
            unknown = [name for name in requested if name not in by_name]
            if unknown:
                raise ValueError(f"unknown self-test step(s): {', '.join(unknown)}")
            self.steps = [(name, by_name[name]) for name in requested]

    # ------------------------------------------------------------- plumbing
    def log(self, step, ok, detail=""):
        if ok:
            self.passed += 1
        else:
            self.failed += 1
        Logger.info(f"OC-SELFTEST: {step} {'ok' if ok else 'FAIL'} {detail}".rstrip())

    def shot(self, name):
        if not self.cfg.get("shots", True):
            return
        from kivy.core.window import Window
        self.n += 1
        # Window.screenshot appends a counter to the name; the harness globs for it
        Window.screenshot(name=os.path.join(self.dir, f"selftest-{self.n:02d}-{name}.png"))

    def start(self):
        Logger.info("OC-SELFTEST: START")
        Clock.schedule_once(lambda dt: self.next(), 1.0)

    def next(self):
        if not self.steps:
            Logger.info(f"OC-SELFTEST: DONE pass={self.passed} fail={self.failed}")
            if self.cfg.get("quit", False):
                Clock.schedule_once(lambda dt: self.app.stop(), 0.5)
            return
        name, fn = self.steps.pop(0)
        try:
            fn(name)
        except Exception as e:                      # a step that raises is a failure, and the run goes on
            self.log(name, False, f"{type(e).__name__}: {e}")
            Clock.schedule_once(lambda dt: self.next(), 0.2)

    def wait(self, name, cond, detail, timeout=60.0, then_shot=True):
        """Poll cond() on the interface thread; log ok when it holds, FAIL at the timeout."""
        end = time.time() + timeout

        def tick(dt):
            try:
                ok = cond()
            except Exception as e:
                ok, err = False, f"{type(e).__name__}: {e}"
            else:
                err = ""
            if ok:
                if then_shot:
                    self.shot(name)
                self.log(name, True, detail() if callable(detail) else detail)
                Clock.schedule_once(lambda dt: self.next(), 0.3)
                return False
            if time.time() > end:
                self.shot(name + "-timeout")
                status = self.app.root.get_screen(self.app.root.current).ids.get("status")
                self.log(name, False, err or f"timed out; status: {getattr(status, 'text', '')[:300]}")
                Clock.schedule_once(lambda dt: self.next(), 0.3)
                return False
            return True
        Clock.schedule_interval(tick, 0.25)

    def reply(self):
        return next(m for m in reversed(self.app.client.messages) if m.role == "assistant")

    def view(self):
        return self.app.views[id(self.reply())]

    # ------------------------------------------------------------- widget interaction helpers
    @staticmethod
    def _tap(widget):
        """Activate the same Kivy Button event path used by a pointer release."""
        if widget is None or not hasattr(widget, "trigger_action"):
            raise AssertionError("the expected visible button was not built")
        widget.trigger_action(duration=0)

    @staticmethod
    def _walk(root):
        yield root
        for child in getattr(root, "children", ()):
            yield from SelfTest._walk(child)

    @staticmethod
    def _popup(title):
        from kivy.core.window import Window
        from kivy.uix.popup import Popup
        return next((w for w in Window.children if isinstance(w, Popup) and w.title == title), None)

    def _popup_button(self, title, label, prepare=None, after=None, step="dialog"):
        """Wait for a real Popup, optionally fill its inputs, and activate a button inside it."""
        from kivy.clock import Clock
        from kivy.uix.button import Button
        attempts = {"count": 0}

        def tick(_dt):
            attempts["count"] += 1
            popup = self._popup(title)
            if popup is not None:
                if prepare is not None:
                    prepare(popup)
                button = next((w for w in self._walk(popup) if isinstance(w, Button) and w.text == label), None)
                if button is None:
                    self.log(step, False, f"{title}: missing {label} control")
                    Clock.schedule_once(lambda _dt: self.next(), 0.2)
                    return False
                self._tap(button)
                if after is not None:
                    Clock.schedule_once(after, 0.15)
                return False
            if attempts["count"] >= 30:
                self.log(step, False, f"{title} did not open")
                Clock.schedule_once(lambda _dt: self.next(), 0.2)
                return False
            return True

        Clock.schedule_interval(tick, 0.1)

    # ------------------------------------------------------------- runtime setup
    def kivy_cache(self, name):
        private_dir = os.environ["ANDROID_PRIVATE"]
        expected = os.path.realpath(os.path.join(private_dir, ".kivy"))
        actual = os.path.realpath(os.environ.get("KIVY_HOME", ""))
        if actual != expected:
            raise AssertionError(f"KIVY_HOME is not ANDROID_PRIVATE/.kivy ({actual!r})")
        icon_dir = os.path.join(actual, "icon")
        if not os.path.isdir(icon_dir):
            raise AssertionError(f"Kivy icon cache directory is missing ({icon_dir!r})")
        with tempfile.NamedTemporaryFile(dir=actual, prefix=".oc-cache-write-", delete=True) as probe:
            probe.write(b"ok")
            probe.flush()
        with tempfile.NamedTemporaryFile(dir=icon_dir, prefix=".oc-icon-write-", delete=True) as probe:
            probe.write(b"ok")
            probe.flush()
        self.log(name, True, "KIVY_HOME and its optional icon directory are writable app-private paths")
        Clock.schedule_once(lambda dt: self.next(), 0.2)

    # ------------------------------------------------------------- real user journeys
    def pair(self, name):
        scr = self.app.root.get_screen("pair")
        scr.ids.link.text = self.cfg["link"]
        scr.ids.name.text = self.cfg.get("name", "selftest")
        self.shot("pair-screen")
        self._tap(scr.ids.pair_action)
        self.wait(name, lambda: self.app.client.pairing is not None and self.app.root.current == "chat",
                  lambda: f"paired with {self.app.client.pairing.base}, fingerprint "
                          f"{(self.app.client.pairing.fingerprint or 'none')[:16]}")

    def models(self, name):
        from kivy.clock import Clock
        from kivy.uix.button import Button
        chat = self.app.root.get_screen("chat")
        self._tap(chat.ids.refresh_action)
        target = self.app.client.models[-1] if self.app.client.models else ""
        if not target:
            self.wait(name, lambda: bool(self.app.client.models), lambda: "no models returned", then_shot=False)
            return

        spinner = chat.ids.model
        self._tap(spinner)  # open the real Spinner dropdown
        attempts = {"count": 0}

        def choose(_dt):
            attempts["count"] += 1
            dropdown = getattr(spinner, "_dropdown", None)
            if spinner.is_open and dropdown is not None:
                option = next((w for w in self._walk(dropdown)
                               if isinstance(w, Button) and w.text == target), None)
                if option is not None:
                    self._tap(option)  # select via the dropdown option's on_release handler
                    Clock.schedule_once(lambda _dt: self.wait(
                        name,
                        lambda: spinner.text == target and self.app.client.pairing.model == target,
                        lambda: f"models: {', '.join(self.app.client.models)}; selected {self.app.client.pairing.model}",
                        then_shot=False,
                    ), 0.2)
                    return False
            if attempts["count"] >= 30:
                self.log(name, False, f"Spinner option {target!r} did not appear")
                Clock.schedule_once(lambda _dt: self.next(), 0.2)
                return False
            return True

        Clock.schedule_interval(choose, 0.1)

    def chat(self, name):
        scr = self.app.root.get_screen("chat")
        scr.ids.entry.text = "What is the capital of Australia?"
        self._tap(scr.ids.send_action)
        self.wait(name, lambda: not self.app.client.busy and bool(self.app.client.messages) and
                  self.reply().content.strip() != "",
                  lambda: f"streamed reply: {self.reply().content!r}",
                  timeout=float(self.cfg.get("chat_timeout", 60.0)))

    def risk(self, name):
        self._tap(self.view().ids.risk_action)
        self.wait(name, lambda: "flagged" in self.reply().note.lower() or "no token" in self.reply().note.lower(),
                  lambda: self.reply().note)

    def truth(self, name):
        self.reply().note = ""
        self._tap(self.view().ids.truth_action)

        def prepare(popup):
            from kivy.uix.textinput import TextInput
            field = next((w for w in self._walk(popup) if isinstance(w, TextInput)), None)
            if field is None:
                raise AssertionError("Truth probe did not expose its alternatives text field")
            field.text = "Canberra"

        def complete(_dt):
            self.wait(name, lambda: "activations" in self.reply().note,
                      lambda: self.reply().note.splitlines()[0])

        self._popup_button("Truth probe", "Check", prepare, complete, name)

    def emotions(self, name):
        self._tap(self.view().ids.emotions_action)
        self.wait(name, lambda: self.reply().emotions is not None and self.view().has_jewel
                  and self.view().ids.jewel.frame >= len(self.reply().emotions.get("z") or []),
                  lambda: self.reply().note, timeout=90)

    def fix_cancel(self, name):
        self._tap(self.view().ids.fix_action)

        def complete(_dt):
            self.wait(name, lambda: self._popup("Fix this mistake") is None,
                      "Cancel closes the correction dialog")

        self._popup_button("Fix this mistake", "Cancel", after=complete, step=name)

    def fix(self, name):
        self._tap(self.view().ids.fix_action)

        def prepare(popup):
            from kivy.uix.textinput import TextInput
            fields = [w for w in self._walk(popup) if isinstance(w, TextInput)]
            fixed = next((w for w in fields if not w.hint_text), None)
            why = next((w for w in fields if w.hint_text == "What was wrong (optional)"), None)
            if fixed is None or why is None:
                raise AssertionError("Fix dialog did not expose its correction and explanation fields")
            fixed.text = "The capital of Australia is Canberra."
            why.text = "selftest correction"

        def complete(_dt):
            self.wait(name, lambda: self.reply().note.startswith("Kept for training"),
                      lambda: self.reply().note)

        self._popup_button("Fix this mistake", "Save the pair", prepare, complete, name)

    def review(self, name):
        chat = self.app.root.get_screen("chat")
        self._tap(chat.ids.review_action)
        scr = self.app.root.get_screen("lookup")
        scr.ids.model.text = self.cfg.get("lookup", "Qwen/Qwen2.5-1.5B-Instruct")
        self._tap(scr.ids.lookup_action)
        self.wait(name, lambda: scr.result and scr.result != "Looking up…",
                  lambda: scr.result.splitlines()[0])

    def new_chat(self, name):
        """Return from Lookup, exercise idle Stop, and clear the conversation via New."""
        lookup = self.app.root.get_screen("lookup")
        self._tap(lookup.ids.chat_action)
        chat = self.app.root.get_screen("chat")
        before = len(self.app.client.messages)
        if before == 0:
            self.log(name, False, "no prior conversation to clear")
            Clock.schedule_once(lambda dt: self.next(), 0.2)
            return
        self._tap(chat.ids.stop_action)
        self._tap(chat.ids.new_chat_action)
        self.wait(name, lambda: not self.app.client.busy and not self.app.client.messages
                  and not chat.ids.log.children,
                  f"Chat navigation worked; idle Stop was harmless; New cleared {before} messages")

    def scan(self, name):
        """The QR scanner starts without crashing. What it shows depends on the device (Play services, a camera),
        so a scan screen or a clear error message both count; a crash or an exception does not."""
        from . import qr
        self.app.root.current = "pair"
        pair = self.app.root.get_screen("pair")
        prompt = "Point the camera at the QR code in Studio (Connect, then Pair a device)…"
        initial = pair.status
        self._tap(pair.ids.scan_action)
        if not qr.on_android():
            self.wait(name, lambda: pair.status != initial and pair.status != prompt,
                      lambda: pair.status, timeout=40, then_shot=False)
            return
        # Google's scanner opens its own screen over the app, which only the harness can photograph
        Logger.info("OC-SELFTEST: scan-open, photograph the screen now")

        def back(dt):
            status = pair.status
            if qr.CODE_FAILED in status:
                self.log(name, False, status)
            elif qr.DOWNLOADING in status:
                self.log(name, True, "Google's scanner answered (its module is still downloading): " + status)
            elif status != prompt:
                self.log(name, True, "scanner returned an explicit device status: " + status)
            else:
                self.log(name, True, "the scanner opened; no callback/error returned before the timeout")
            # the harness photographs the scanner and closes it with the Back key (tests/android/run_selftest.sh)
            Clock.schedule_once(lambda dt: self.next(), 6)
        Clock.schedule_once(back, 12)

    def restart(self, name):
        """The pairing survives a restart: a fresh controller loads it from the private data folder."""
        from .controller import Client
        c = Client(data_dir=self.dir)
        ok = c.load() and c.pairing.token == self.app.client.pairing.token
        self.app.root.current = "chat"
        self.log(name, ok, f"saved pairing reloaded from {self.dir}" if ok else "the saved pairing did not reload")
        Clock.schedule_once(lambda dt: self.next(), 0.3)

    def unpair(self, name):
        """Exercise the visible Unpair control after persistence has already been verified."""
        self.app.root.current = "chat"
        chat = self.app.root.get_screen("chat")
        self._tap(chat.ids.unpair_action)
        self.wait(name, lambda: self.app.root.current == "pair" and self.app.client.pairing is None,
                  "Unpair returns to pairing and clears the saved device credential")
