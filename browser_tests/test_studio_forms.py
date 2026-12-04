"""Interaction-driven coverage for dynamic Studio forms and reversible settings dialogs.

These tests use the disposable Studio fixture. They exercise rendered controls and
their browser event handlers, but deliberately do not submit jobs, approve permissions,
or persist connector/settings changes.
"""
from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from test_studio import studio_srv  # noqa: E402,F401


def _dismiss_onboarding(page) -> None:
    prompt = page.locator('.ns-tour[role="dialog"]').filter(has_text="New here?")
    if prompt.count():
        prompt.get_by_role("button", name="Not now").click()
        expect(prompt).to_have_count(0)


def _exercise_reversible_controls(container, page) -> int:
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
            control_id = control.get_attribute("id") or ""
            label = container.locator(f'label[for="{control_id}"]')
            if label.count() == 0:
                label = control.locator("xpath=ancestor::label[1]")

            def pointer_click(target):
                target.evaluate("el => el.scrollIntoView({block:'center', inline:'nearest'})")
                box = target.bounding_box()
                assert box, f"checkbox target {control_id} has no visible bounding box"
                point = {"x": box["x"] + box["width"] / 2,
                         "y": box["y"] + box["height"] / 2}
                hit = target.evaluate("""(el, point) => {
                    const node = document.elementFromPoint(point.x, point.y);
                    return {
                        tag: node?.tagName || null, id: node?.id || "",
                        isTarget: node === el,
                        isLabelForControl: node instanceof HTMLLabelElement &&
                            (node.control?.id === el.id || node.contains(el))
                    };
                }""", point)
                if target == control and not hit["isTarget"]:
                    raise AssertionError(f"checkbox {control_id} hit test missed input: {hit}")
                page.mouse.click(point["x"], point["y"])
                return {"box": box, "point": point, "hit": hit}

            layout = control.evaluate("""el => {
                const rect = el.getBoundingClientRect();
                const label = el.labels?.[0] || el.closest("label");
                const lr = label?.getBoundingClientRect();
                return {
                    viewport: {width: innerWidth, height: innerHeight, scrollY},
                    input: {x: rect.x, y: rect.y, width: rect.width, height: rect.height},
                    label: lr ? {x:lr.x, y:lr.y, width:lr.width, height:lr.height} : null,
                    checked: el.checked, disabled: el.disabled,
                    labels: [...(el.labels || [])].map(x => x.outerHTML)
                };
            }""")
            control.evaluate("""el => {
                window.__ocCheckboxEvents = [];
                window.__ocCheckboxMutations = [];
                const form = document.querySelector("#form");
                for (const type of ["click", "input", "change"]) {
                    document.addEventListener(type, event => {
                        window.__ocCheckboxEvents.push({
                            type, target: event.target.id || event.target.tagName,
                            x: event.clientX, y: event.clientY,
                            checked: el.checked, trusted: event.isTrusted,
                            hit: document.elementFromPoint(event.clientX, event.clientY)?.id ||
                                 document.elementFromPoint(event.clientX, event.clientY)?.tagName
                        }, true);
                    }, true);
                }
                if (form) new MutationObserver(records => {
                    for (const record of records) window.__ocCheckboxMutations.push({
                        target: record.target.id || record.target.tagName,
                        removed: [...record.removedNodes].map(n => n.id || n.tagName),
                        added: [...record.addedNodes].map(n => n.id || n.tagName)
                    });
                }).observe(form, {childList:true, subtree:true});
            }""")

            # First activate the visible label using a real pointer coordinate.
            label_action = pointer_click(label if label.count() else control)
            page.wait_for_timeout(100)
            after_label = control.is_checked()
            if after_label == original:
                diagnostic = control.evaluate("""el => ({
                    id:el.id, checked:el.checked, connected:el.isConnected,
                    events:window.__ocCheckboxEvents||[],
                    mutations:window.__ocCheckboxMutations||[]
                })""")
                page.screenshot(path="ui-artifacts/jobs-checkbox-label-failure.png", full_page=True)
                raise AssertionError(
                    f"checkbox {control_id} label pointer did not toggle; "
                    f"layout={layout}, action={label_action}, events={diagnostic}"
                )

            # Then activate the native checkbox itself and restore its initial value.
            input_action = pointer_click(control)
            page.wait_for_timeout(100)
            after_input = control.is_checked()
            if after_input != original:
                diagnostic = control.evaluate("""el => ({
                    id:el.id, checked:el.checked, connected:el.isConnected,
                    events:window.__ocCheckboxEvents||[],
                    mutations:window.__ocCheckboxMutations||[]
                })""")
                page.screenshot(path="ui-artifacts/jobs-checkbox-input-failure.png", full_page=True)
                raise AssertionError(
                    f"checkbox {control_id} native-input pointer did not restore; "
                    f"layout={layout}, action={input_action}, events={diagnostic}"
                )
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
    profile_ready: set[str] = set()
    options_ready: set[str] = set()

    def track_schema_response(response) -> None:
        parsed = urlparse(response.url)
        query = parse_qs(parsed.query)
        if parsed.path == "/api/profiles":
            scope = query.get("scope", [""])[0]
            if scope.startswith("job:") and response.ok:
                profile_ready.add(scope[4:])
        elif parsed.path == "/api/jobs/options":
            kind_value = query.get("kind", [""])[0]
            if kind_value and response.ok:
                options_ready.add(kind_value)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("response", track_schema_response)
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
                if kind_picker.input_value() != kind:
                    kind_picker.select_option(value=kind)

                # openKind() loads saved profiles and each job's --help schema asynchronously.
                # Wait for both before touching controls so the saved-profile response cannot
                # re-render the form midway through a pointer interaction.
                def profile_predicate(response):
                    parsed = urlparse(response.url)
                    return parsed.path == "/api/profiles" and parse_qs(parsed.query).get("scope") == [f"job:{kind}"]

                def options_predicate(response):
                    parsed = urlparse(response.url)
                    return parsed.path == "/api/jobs/options" and parse_qs(parsed.query).get("kind") == [kind]

                if kind not in profile_ready:
                    with page.expect_response(profile_predicate, timeout=15_000) as profile_response:
                        page.wait_for_timeout(20)
                    assert profile_response.value.ok, f"profile lookup failed for {kind}"
                if kind not in options_ready:
                    with page.expect_response(options_predicate, timeout=15_000) as options_response:
                        page.wait_for_timeout(20)
                    assert options_response.value.ok, f"option schema lookup failed for {kind}"

                expect(page.locator("#form")).to_be_visible()
                expect(page.locator("#profbar")).to_have_attribute(
                    "data-profile-ready", kind, timeout=15_000
                )
                exercised_fields += _exercise_reversible_controls(page.locator("#form"), page)

                advanced = page.locator("#allopts")
                has_options = not advanced.evaluate("(el) => el.hidden")
                if has_options:
                    summary = advanced.locator("summary")
                    if not advanced.evaluate("(el) => el.open"):
                        summary.click()
                    exercised_fields += _exercise_reversible_controls(page.locator("#extra"), page)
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
