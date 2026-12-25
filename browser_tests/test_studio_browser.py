# Copyright (c) 2026 Alisha Faye
# SPDX-License-Identifier: BUSL-1.1
# Change-Date: 2030-12-25 -> AGPL-3.0-or-later

"""Real-browser smoke test for Studio's main user journeys.

This uses the existing disposable Studio fixture and fake llama-server. The browser
interacts through the rendered UI; it does not call UI APIs directly to simulate
button clicks or form submission.
"""
from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

from test_studio import CODER, studio_srv  # noqa: E402,F401


def _screenshot_path(tmp_path: Path) -> Path:
    configured = os.environ.get("OC_UI_SCREENSHOT")
    path = Path(configured) if configured else tmp_path / "studio-ui.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path




def _dismiss_onboarding_prompt(page) -> None:
    """Dismiss the optional first-run prompt through its visible control."""
    prompt = page.locator('.ns-tour[role="dialog"]').filter(has_text="New here?")
    expect(prompt).to_be_visible(timeout=5_000)
    prompt.get_by_role("button", name="Not now").click()
    expect(prompt).to_have_count(0)


def test_studio_real_browser_user_journey(studio_srv: str, tmp_path: Path) -> None:
    """Exercise onboarding/help, chat, Docs, Tasks navigation, and mobile nav."""
    errors: list[str] = []
    screenshot = _screenshot_path(tmp_path)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("pageerror", lambda error: errors.append(str(error)))

        try:
            page.goto(studio_srv, wait_until="domcontentloaded")
            expect(page.locator("#ns-rail")).to_be_visible(timeout=15_000)
            _dismiss_onboarding_prompt(page)

            # The help control opens and closes its menu without navigating away.
            help_button = page.get_by_role("button", name="Tour and help")
            expect(help_button).to_be_visible()
            help_button.click()
            help_menu = page.locator("#ns-help-menu")
            expect(help_menu).to_be_visible()
            expect(help_menu.get_by_role("link", name="Getting started")).to_be_visible()
            help_button.click()
            expect(help_menu).to_be_hidden()

            # A real user picks a discovered model and submits a chat via Enter.
            expect(page.locator(f'#modelPick option[value="{CODER}"]')).to_have_count(1, timeout=15_000)
            page.locator("#modelPick").select_option(CODER)
            marker = "quartz-otter-729"
            page.locator("#in").fill(f"Please include the unique browser chat-search marker {marker}.")
            page.locator("#in").press("Enter")
            expect(page.locator("#log")).to_contain_text(
                f"model={CODER} mmproj=no image=no", timeout=30_000
            )
            expect(page.locator("#send")).to_have_text("Send", timeout=15_000)

            # Search the just-saved conversation, open the message-level result, and
            # verify Studio restored the source transcript rather than a copied snippet.
            chat_search = page.locator("#chatSearch")
            expect(chat_search).to_be_visible()
            chat_search.fill(marker)
            page.locator("#chatSearchGo").click()
            message_hit = page.locator('#chats .m[data-mid="0"]')
            expect(message_hit).to_be_visible(timeout=15_000)
            expect(message_hit).to_contain_text(marker)
            message_hit.click()
            expect(page.locator("#log .msg").first).to_contain_text(marker)
            chat_search.fill("")
            page.locator("#chatSearchGo").click()
            expect(page.locator("#chats .m").first).to_be_visible(timeout=10_000)

            # Navigate by clicking the injected Studio sidebar, then create a collection.
            page.locator('#ns-rail a[href="/#docs"]').click()
            expect(page.locator("#tab-docs")).to_be_visible()
            collection = "ci-ui-" + uuid.uuid4().hex[:10]
            page.locator("#newcoll").fill(collection)
            page.locator("#mkcoll").click()
            expect(page.locator("#collname")).to_have_text(collection, timeout=15_000)
            expect(page.locator("#colls")).to_contain_text(collection)

            # The Tasks group opens its keyboard/mouse flyout. Choose Jobs as a person would.
            tasks = page.locator('#ns-rail a.grp').filter(has_text="Tasks")
            tasks.hover()
            jobs_link = page.locator('#ns-fly a[href="/jobs"]')
            expect(jobs_link).to_be_visible(timeout=5_000)
            jobs_link.click()
            page.wait_for_url("**/jobs", timeout=15_000)
            expect(page.locator("header h1")).to_have_text("Jobs")
            expect(page.locator("#kind option[value='littlebit_acceptance']")).to_have_count(1, timeout=15_000)
            page.locator("#kind").select_option("littlebit_acceptance")
            expect(page.locator("#form label").first).to_be_visible(timeout=10_000)
            expect(page.locator("#run")).to_be_visible()

            # Mobile navigation must replace the desktop rail at a phone-sized viewport.
            page.set_viewport_size({"width": 390, "height": 844})
            page.goto(studio_srv, wait_until="domcontentloaded")
            expect(page.locator("#ns-rail")).to_be_hidden(timeout=10_000)
            expect(page.locator("#ns-bar")).to_be_visible(timeout=10_000)
            # A new document offers the session-local prompt again; dismiss it on mobile too.
            _dismiss_onboarding_prompt(page)

            # Exercise More with keyboard as well as pointer input, including Escape dismissal.
            more_button = page.get_by_role("button", name="More")
            expect(more_button).to_be_visible()
            expect(more_button).to_have_attribute("aria-controls", "ns-more")
            expect(more_button).to_have_attribute("aria-expanded", "false")
            mobile_menu = page.locator("#ns-more")
            expect(mobile_menu).to_be_hidden()
            more_button.focus()
            more_button.press("Space")
            expect(mobile_menu).to_be_visible()
            expect(more_button).to_have_attribute("aria-expanded", "true")
            page.keyboard.press("Escape")
            expect(mobile_menu).to_be_hidden()
            expect(more_button).to_have_attribute("aria-expanded", "false")
            expect(more_button).to_be_focused()

            # Reopen with a pointer and navigate through the grouped Tasks link.
            more_button.click()
            expect(mobile_menu).to_be_visible()
            mobile_jobs = mobile_menu.get_by_role("link", name="Jobs")
            expect(mobile_jobs).to_be_visible()
            mobile_jobs.click()
            page.wait_for_url("**/jobs", timeout=15_000)
            expect(page.locator("header h1")).to_have_text("Jobs")
            expect(page.locator("#ns-bar")).to_be_visible()
            expect(page.locator("#ns-more")).to_be_hidden()

            assert not errors, "uncaught browser JavaScript errors: " + "; ".join(errors)
            page.screenshot(path=str(screenshot), full_page=True)
        except Exception:
            try:
                page.screenshot(path=str(screenshot), full_page=True)
            except Exception:
                pass
            raise
        finally:
            browser.close()
