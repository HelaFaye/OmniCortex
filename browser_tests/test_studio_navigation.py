# Copyright (c) 2026 Alisha Faye
# SPDX-License-Identifier: BUSL-1.1
# Change-Date: 2030-12-25 -> AGPL-3.0-or-later

"""Inventory-driven Playwright coverage for Studio's navigation rail."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from test_studio import studio_srv  # noqa: E402,F401


def _dismiss_onboarding_prompt(page) -> None:
    prompt = page.locator('.ns-tour[role="dialog"]').filter(has_text="New here?")
    expect(prompt).to_be_visible(timeout=5_000)
    prompt.get_by_role("button", name="Not now").click()
    expect(prompt).to_have_count(0)


def _screenshot_path(tmp_path: Path) -> Path:
    configured = os.environ.get("OC_UI_SCREENSHOT")
    path = Path(configured).with_name("studio-navigation.png") if configured else tmp_path / "studio-navigation.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def test_studio_sidebar_navigation_inventory(studio_srv: str, tmp_path: Path) -> None:
    """Visit every desktop rail destination and every grouped flyout destination by clicking it."""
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

            rail_links = page.locator("#ns-rail a[href]").evaluate_all(
                """els => els.map(a => ({
                    href: a.getAttribute("href"),
                    label: (a.innerText || a.getAttribute("aria-label") || "").trim(),
                    group: a.classList.contains("grp")
                }))"""
            )
            destinations = {
                item["href"]: item["label"]
                for item in rail_links
                if item["href"] and item["href"] != "#" and not item["group"]
                and not item["href"].startswith(("http://", "https://", "javascript:"))
            }
            assert destinations, "the desktop rail exposed no navigable destinations"

            visited: set[str] = set()
            for href, label in destinations.items():
                link = page.locator(f'#ns-rail a[href="{href}"]').first
                expect(link).to_be_visible()
                link.click()
                expect(page.locator("#ns-rail")).to_be_visible()
                assert href in page.url, f"clicking {label!r} did not navigate to {href!r}: {page.url}"
                visited.add(href)

            groups = page.locator("#ns-rail a.grp")
            for group_index in range(groups.count()):
                group = page.locator("#ns-rail a.grp").nth(group_index)
                group_label = group.inner_text().strip()
                group.hover()
                flyout = page.locator("#ns-fly")
                expect(flyout).to_be_visible(timeout=5_000)
                entries = flyout.locator("a[href]").evaluate_all(
                    """els => els.map(a => ({
                        href: a.getAttribute("href"),
                        label: (a.innerText || a.getAttribute("aria-label") || "").trim()
                    }))"""
                )
                for entry in entries:
                    href = entry["href"]
                    if not href or href == "#" or href.startswith(("http://", "https://", "javascript:")):
                        continue
                    group.hover()
                    target = page.locator(f'#ns-fly a[href="{href}"]').first
                    expect(target).to_be_visible(timeout=5_000)
                    target.click()
                    assert href in page.url, (
                        f"clicking {group_label} → {entry['label']} did not navigate to {href}: {page.url}"
                    )
                    visited.add(href)

            assert len(visited) >= 8, f"navigation inventory unexpectedly small: {sorted(visited)}"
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
