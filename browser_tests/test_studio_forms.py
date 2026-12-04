"""Interaction-driven coverage for dynamic Studio forms and reversible settings dialogs.

These tests use the disposable Studio fixture. They exercise rendered controls and
their browser event handlers, but deliberately do not submit jobs, approve permissions,
or persist connector/settings changes.
"""
from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from test_studio import studio_srv  # noqa: E402,F401


def _dismiss_onboarding(page) -> None:
    prompt = page.locator('.ns-tour[role="dialog"]').filter(has_text="New here?")
    if prompt.count():
        prompt.get_by_role("button", name="Not now").click()
        expect(prompt).to_have_count(0)


def _exercise_reversible_controls(container) -> int:
    """Change and restore visible controls without submitting their parent form."""
    count = 0
    controls = container.locator("input:not([type=hidden]), select, textarea")
    for index in range(controls.count()):
        control = controls.nth(index)
        if not control.is_visible() or not control.is_enabled():
            continue
        tag = control.evaluate("(el) => el.tagName.toLowerCase()")
        kind = (control.get_attribute("type") or "text").lower()
        if tag == "select":
            values = control.locator("option").evaluate_all(
                "els => els.filter(o => !o.disabled).map(o => o.value)"
            )
            original = control.input_value()
            alternative = next((value for value in values if value != original), None)
            if alternative is None:
                continue
            control.select_option(value=alternative)
            expect(control).to_have_value(alternative)
            control.select_option(value=original)
            expect(control).to_have_value(original)
            count += 1
        elif tag == "textarea":
            original = control.input_value()
            control.fill("e2e")
            expect(control).to_have_value("e2e")
            control.fill(original)
            expect(control).to_have_value(original)
            count += 1
        elif kind == "checkbox":
            original = control.is_checked()
            control.click()
            if original:
                expect(control).not_to_be_checked()
            else:
                expect(control).to_be_checked()
            control.click()
            if original:
                expect(control).to_be_checked()
            else:
                expect(control).not_to_be_checked()
            count += 1
        elif kind in {"text", "search", "url", "email", "number", "tel"}:
            original = control.input_value()
            probe = "e2e"
            if kind == "number":
                probe = control.get_attribute("min") or "1"
            control.fill(probe)
            expect(control).to_have_value(probe)
            control.fill(original)
            expect(control).to_have_value(original)
            count += 1
    return count


def test_jobs_wizard_exercises_every_job_kind_and_field(studio_srv: str) -> None:
    """Open every advertised job kind and exercise its generated form and extra options."""
    errors: list[str] = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("pageerror", lambda error: errors.append(str(error)))
        try:
            page.goto(studio_srv + "/jobs", wait_until="domcontentloaded")
            _dismiss_onboarding(page)
            kind_picker = page.locator("#kind")
            expect(kind_picker).to_be_visible(timeout=15_000)
            page.wait_for_function(
                "() => document.querySelectorAll('#kind option').length > 10",
                timeout=15_000,
            )
            kinds = kind_picker.locator("option").evaluate_all(
                "els => els.map(o => o.value).filter(Boolean)"
            )
            assert len(kinds) > 10, f"job schema inventory unexpectedly small: {kinds}"

            exercised_fields = 0
            advanced_forms = 0
            for kind in kinds:
                kind_picker.select_option(value=kind)
                expect(page.locator("#form")).to_be_visible()
                page.wait_for_timeout(75)  # allow the async --help/extra-options response to render
                exercised_fields += _exercise_reversible_controls(page.locator("#form"))

                advanced = page.locator("#allopts")
                has_options = not advanced.evaluate("(el) => el.hidden")
                if has_options:
                    summary = advanced.locator("summary")
                    if not advanced.evaluate("(el) => el.open"):
                        summary.click()
                    exercised_fields += _exercise_reversible_controls(page.locator("#extra"))
                    advanced_forms += 1
                    if advanced.evaluate("(el) => el.open"):
                        summary.click()

            # Run is intentionally left untouched: job kinds can start expensive operations.
            expect(page.locator("#run")).to_be_visible()
            assert exercised_fields >= 20, (
                f"too few generated fields were exercised ({exercised_fields}) across {len(kinds)} job kinds"
            )
            assert advanced_forms > 0, "no job kind exposed its advanced-option form"
            assert not errors, "uncaught browser JavaScript errors: " + "; ".join(errors)
        finally:
            browser.close()


def test_settings_connector_dialog_all_auth_modes_are_reversible(studio_srv: str) -> None:
    """Exercise connector auth/transport variants, then cancel without saving."""
    errors: list[str] = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("pageerror", lambda error: errors.append(str(error)))
        try:
            page.goto(studio_srv + "/settings", wait_until="domcontentloaded")
            _dismiss_onboarding(page)
            add = page.locator("#cnadd")
            expect(add).to_be_visible(timeout=15_000)
            add.click()

            dialog = page.locator("#cndlg")
            expect(dialog).to_be_visible()
            page.locator("#cnname").fill("ui-e2e-temporary")
            page.locator("#cnurl").fill("https://example.invalid/mcp")

            auth = page.locator("#cnauth")
            for mode, visible in (
                ("env", "#cnauthenv"),
                ("headers", "#cnauthhdr"),
                ("file", "#cnauthfile"),
                ("none", None),
            ):
                auth.select_option(mode)
                expect(page.locator("#cnurlbox")).to_be_visible()
                if visible:
                    expect(page.locator(visible)).to_be_visible()
                else:
                    expect(page.locator("#cnauthfile")).to_be_hidden()
                    expect(page.locator("#cnauthenv")).to_be_hidden()
                    expect(page.locator("#cnauthhdr")).to_be_hidden()

            # Switch transport modes through the actual radio inputs.
            cmd_radio = page.locator('input[name="cnkind"][value="cmd"]')
            page.locator(".seg label").filter(has=cmd_radio).click()
            expect(cmd_radio).to_be_checked()
            expect(page.locator("#cncmdbox")).to_be_visible()
            expect(page.locator("#cnurlbox")).to_be_hidden()
            page.locator("#cncmd").fill("python")
            url_radio = page.locator('input[name="cnkind"][value="url"]')
            page.locator(".seg label").filter(has=url_radio).click()
            expect(url_radio).to_be_checked()
            expect(page.locator("#cnurlbox")).to_be_visible()
            expect(page.locator("#cncmdbox")).to_be_hidden()

            auto = page.locator("#cnauto")
            original = auto.is_checked()
            auto.click()
            if original:
                expect(auto).not_to_be_checked()
            else:
                expect(auto).to_be_checked()
            auto.click()
            if original:
                expect(auto).to_be_checked()
            else:
                expect(auto).not_to_be_checked()

            # Cancel is a real dialog action. No connector is added or persisted.
            dialog.get_by_role("button", name="Cancel").click()
            expect(dialog).to_be_hidden()
            assert not errors, "uncaught browser JavaScript errors: " + "; ".join(errors)
        finally:
            browser.close()
