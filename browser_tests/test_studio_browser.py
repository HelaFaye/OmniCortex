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


def test_studio_real_browser_user_journey(studio_srv: str, tmp_path: Path) -> None:
    """Chat, create a Docs collection, use the Tasks flyout, and verify mobile nav."""
    errors: list[str] = []
    screenshot = _screenshot_path(tmp_path)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("pageerror", lambda error: errors.append(str(error)))

        try:
            page.goto(studio_srv, wait_until="domcontentloaded")
            expect(page.locator("#ns-rail")).to_be_visible(timeout=15_000)
            expect(page.locator("#modelPick option").filter(has=page.locator(f'option[value="{CODER}"]'))).to_have_count(0)

            # A real user picks a discovered model and submits a chat via Enter.
            expect(page.locator(f'#modelPick option[value="{CODER}"]')).to_have_count(1, timeout=15_000)
            page.locator("#modelPick").select_option(CODER)
            page.locator("#in").fill("Please return the browser UI smoke-test response.")
            page.locator("#in").press("Enter")
            expect(page.locator("#log")).to_contain_text(
                f"model={CODER} mmproj=no image=no", timeout=30_000
            )
            expect(page.locator("#send")).to_have_text("Send", timeout=15_000)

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
