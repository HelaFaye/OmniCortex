# Copyright (c) 2026 Alisha Faye
# SPDX-License-Identifier: BUSL-1.1
# Change-Date: 2030-12-25 -> AGPL-3.0-or-later

"""Drive Studio's real web chat UI against the pinned LittleBit inference runtime."""

from __future__ import annotations

import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
import pytest


def test_studio_web_chat_uses_real_littlebit_model(tmp_path: Path) -> None:
    required = ("OC_STUDIO_URL", "OC_STUDIO_TOKEN", "OC_LITTLEBIT_MODEL")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        pytest.skip("requires the dedicated live LittleBit Studio workflow: " + ", ".join(missing))
    base = os.environ["OC_STUDIO_URL"].rstrip("/")
    token = os.environ["OC_STUDIO_TOKEN"]
    model = os.environ["OC_LITTLEBIT_MODEL"]
    artifacts = Path(os.environ.get("OC_LITTLEBIT_ARTIFACTS", tmp_path))
    artifacts.mkdir(parents=True, exist_ok=True)
    screenshot = artifacts / "littlebit-browser-chat.png"
    reply_path = artifacts / "browser-chat-reply.txt"
    report_path = artifacts / "browser-client.json"
    errors: list[str] = []
    answer = ""
    failure: str | None = None
    browser = context = page = None

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            context.add_cookies([{"name": "oc_token", "value": token, "url": base}])
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            try:
                page.goto(base + "/", wait_until="domcontentloaded")
                expect(page.locator("#ns-rail")).to_be_visible(timeout=20_000)

                tour = page.locator('.ns-tour[role="dialog"]').filter(has_text="New here?")
                if tour.count():
                    tour.get_by_role("button", name="Not now").click()

                picker = page.locator("#modelPick")
                expect(picker.locator(f'option[value="{model}"]')).to_have_count(1, timeout=30_000)
                picker.select_option(model)
                expect(picker).to_have_value(model)

                page.locator("#in").fill("Reply with one short sentence: say hello.")
                page.locator("#send").click()
                expect(page.locator("#send")).to_have_text("Send", timeout=240_000)

                messages = page.locator("#log .msg")
                expect(messages).to_have_count(2, timeout=20_000)
                assistant = messages.nth(1)
                expect(assistant.locator(".who")).to_contain_text("assistant")
                body = assistant.locator(".body")
                expect(body).not_to_be_empty(timeout=10_000)
                answer = body.inner_text().strip()

                # Save the raw reply and UI state before assertions can fail.
                reply_path.write_text(answer + "\n", encoding="utf-8")
                page.screenshot(path=str(screenshot), full_page=True)
                assert answer, "the streamed model response was empty"
                assert "error:" not in answer.lower(), answer[:500]
                assert "http 4" not in answer.lower(), answer[:500]

                # Exercise a second real UI action and the conversation persistence path.
                expect(page.locator("#newchat")).to_be_visible()
                page.locator("#newchat").click()
                expect(page.locator("#log .msg")).to_have_count(0, timeout=10_000)
                page.locator("#chatSearch").fill("Reply with one short sentence")
                page.locator("#chatSearchGo").click()
                expect(page.locator("#chats .m").first).to_be_visible(timeout=20_000)

                assert not errors, "browser JavaScript errors: " + "; ".join(errors)
            except Exception as exc:
                failure = f"{type(exc).__name__}: {exc}"
                raise
            finally:
                if page is not None:
                    try:
                        if not page.is_closed():
                            page.screenshot(path=str(screenshot), full_page=True)
                    except Exception:
                        pass
                if not reply_path.exists():
                    reply_path.write_text(answer + "\n", encoding="utf-8")
                report = {
                    "schema": "omnicortex.littlebit-client-smoke/1",
                    "client": "studio-web",
                    "model": model,
                    "reply_characters": len(answer),
                    "javascript_errors": errors,
                    "error": failure,
                    "status": "failed" if failure else "passed",
                }
                report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
                if context is not None:
                    context.close()
                if browser is not None:
                    browser.close()
    except Exception as exc:
        # Startup failures before a page is available still get a report.
        if failure is None:
            failure = f"{type(exc).__name__}: {exc}"
        if not report_path.exists():
            reply_path.write_text(answer + "\n", encoding="utf-8")
            report_path.write_text(json.dumps({
                "schema": "omnicortex.littlebit-client-smoke/1",
                "client": "studio-web",
                "model": model,
                "reply_characters": len(answer),
                "javascript_errors": errors,
                "error": failure,
                "status": "failed",
            }, indent=2) + "\n", encoding="utf-8")
        raise
