# Copyright (c) 2026 Alisha Faye
# SPDX-License-Identifier: BUSL-1.1
# Change-Date: 2030-12-25 -> AGPL-3.0-or-later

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
                    const control = el.matches?.('input[type="checkbox"]')
                        ? el : el.querySelector?.('input[type="checkbox"]');
                    const label = control?.labels?.[0] || control?.closest('label') || null;
                    const hitLabel = node?.closest?.('label') || null;
                    return {
                        tag: node?.tagName || null, id: node?.id || "",
                        isTarget: node === el,
                        labelControlId: label?.control?.id || "",
                        isLabelForControl: !!control && !!label && hitLabel === label &&
                            (label.control === control || label.contains(control))
                    };
                }""", point)
                if target == control and not hit["isTarget"]:
                    raise AssertionError(f"checkbox {control_id} hit test missed input: {hit}")
                page.mouse.click(point["x"], point["y"])
                return {"box": box, "point": point, "hit": hit}

            layout = control.evaluate("""el => {
                const rect = el.getBoundingClientRect();
                const label = el.labels?.[0] || el.closest("label");
                const wrapper = el.closest(".boolfield");
                const lr = label?.getBoundingClientRect();
                return {
                    viewport: {width: innerWidth, height: innerHeight, scrollY},
                    input: {x: rect.x, y: rect.y, width: rect.width, height: rect.height},
                    label: lr ? {x:lr.x, y:lr.y, width:lr.width, height:lr.height} : null,
                    checked: el.checked, disabled: el.disabled,
                    labels: [...(el.labels || [])].map(x => x.outerHTML),
                    wrapper: wrapper?.outerHTML || null
                };
            }""")
            control.evaluate("""el => {
                window.__ocCheckboxEvents = [];
                window.__ocCheckboxMutations = [];
                if (window.__ocCheckboxAbort) window.__ocCheckboxAbort.abort();
                if (window.__ocCheckboxMutationObserver) window.__ocCheckboxMutationObserver.disconnect();
                const controller = new AbortController();
                window.__ocCheckboxAbort = controller;
                const initialLabel = el.labels?.[0] || el.closest("label");
                const initialWrapper = el.closest(".boolfield");
                const form = document.querySelector("#form");
                for (const type of ["pointerdown", "mousedown", "pointerup", "mouseup", "click", "input", "change"]) {
                    document.addEventListener(type, event => {
                        const hasPoint = Number.isFinite(event.clientX) && Number.isFinite(event.clientY);
                        const hit = hasPoint ? document.elementFromPoint(event.clientX, event.clientY) : null;
                        window.__ocCheckboxEvents.push({
                            type,
                            target: event.target.id || event.target.tagName,
                            path: event.composedPath().slice(0, 8).map(node =>
                                node.tagName ? (node.id ? node.tagName + "#" + node.id : node.tagName) : node.nodeName
                            ),
                            x: event.clientX, y: event.clientY,
                            checked: el.checked, trusted: event.isTrusted,
                            defaultPrevented: event.defaultPrevented,
                            hit: hit ? (hit.id || hit.tagName) : null,
                            inputConnected: el.isConnected,
                            sameLabel: !!initialLabel && (el.labels?.[0] || el.closest("label")) === initialLabel,
                            labelConnected: !!initialLabel && initialLabel.isConnected,
                            sameWrapper: !!initialWrapper && el.closest(".boolfield") === initialWrapper,
                            wrapperConnected: !!initialWrapper && initialWrapper.isConnected
                        });
                    }, {capture:true, signal:controller.signal});
                }
                if (form) {
                    const observer = new MutationObserver(records => {
                        for (const record of records) window.__ocCheckboxMutations.push({
                            target: record.target.id || record.target.tagName,
                            removed: [...record.removedNodes].map(n => ({
                                tag:n.tagName, id:n.id || "", className:String(n.className || ""),
                                containsCheckbox:n.contains?.(el) || false
                            })),
                            added: [...record.addedNodes].map(n => ({
                                tag:n.tagName, id:n.id || "", className:String(n.className || ""),
                                containsCheckbox:n.contains?.(el) || false
                            }))
                        });
                    });
                    observer.observe(form, {childList:true, subtree:true});
                    window.__ocCheckboxMutationObserver = observer;
                }
            }""")

            # Exercise the label and native input independently. Keep the original
            # state even when the label path fails so the test cannot leak state.
            label_action = pointer_click(label if label.count() else control)
            page.wait_for_timeout(100)
            after_label = control.is_checked()
            label_toggled = after_label != original

            input_action = pointer_click(control)
            page.wait_for_timeout(100)
            after_input = control.is_checked()
            input_toggled = after_input != after_label

            if after_input != original:
                restore_action = pointer_click(control)
                page.wait_for_timeout(100)
            else:
                restore_action = None
            restored = control.is_checked()

            diagnostic = control.evaluate("""el => ({
                id:el.id, checked:el.checked, connected:el.isConnected,
                parent:el.parentElement?.outerHTML || null,
                events:window.__ocCheckboxEvents||[],
                mutations:window.__ocCheckboxMutations||[]
            })""")
            if (not label_toggled or not label_action["hit"]["isLabelForControl"]
                    or not input_toggled or restored != original):
                page.screenshot(path="ui-artifacts/jobs-checkbox-pointer-failure.png", full_page=True)
                raise AssertionError(
                    f"checkbox {control_id} pointer paths failed: original={original}, "
                    f"after_label={after_label}, after_input={after_input}, restored={restored}, "
                    f"label_action={label_action}, input_action={input_action}, "
                    f"restore_action={restore_action}, label_control={label_action['hit']['isLabelForControl']}, "
                    f"layout={layout}, events={diagnostic}"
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
    option_responses: dict[str, object] = {}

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
                # Keep the Response object here; consuming its body inside the
                # event callback can block the sync Playwright dispatcher.
                option_ready_response = response
                option_responses[kind_value] = option_ready_response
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
            schemas_response = page.request.get(studio_srv + "/api/jobs/specs")
            assert schemas_response.ok, "could not read the advertised job schemas"
            job_schemas = schemas_response.json()
            kinds = kind_picker.locator("option").evaluate_all(
                "els => els.map(o => o.value).filter(Boolean)"
            )
            assert len(kinds) > 10, f"job schema inventory unexpectedly small: {kinds}"
            assert set(kinds) == set(job_schemas), (
                f"job selector/schema mismatch: selector={kinds}, schemas={sorted(job_schemas)}"
            )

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
                    option_responses[kind] = options_response.value

                # Read response bodies in the main test flow, not in the event callback.
                option_response = option_responses.get(kind)
                assert option_response is not None, f"no options response captured for {kind}"
                option_payload = option_response.json()
                assert isinstance(option_payload, list), f"options response for {kind} was not a list"
                expected_flags = [
                    item["flag"] for item in option_payload
                    if isinstance(item, dict) and isinstance(item.get("flag"), str)
                ]

                # The HTTP response event precedes the async loadExtra() DOM update.
                # openKind() can render twice (initial form, then saved-profile form),
                # so response readiness alone can leave #allopts showing the previous
                # job kind while the current renderer is still replacing its controls.
                page.wait_for_function(
                    """expected => {
                        const details = document.querySelector('#allopts');
                        if (!details) return false;
                        const actual = Array.from(
                            document.querySelectorAll('#extra [data-flag]'),
                            element => element.dataset.flag
                        );
                        return details.hidden === (expected.length === 0)
                            && actual.length === expected.length
                            && actual.every((flag, index) => flag === expected[index]);
                    }""",
                    arg=expected_flags,
                    timeout=15_000,
                )

                form = page.locator("#form")
                fields = job_schemas[kind].get("fields", [])
                if fields:
                    expect(form).to_be_visible()
                else:
                    # Some jobs (for example env_snapshot) are action-only and
                    # intentionally have no generated form controls. Do not
                    # mistake their empty form container for a rendering bug.
                    expect(
                        form.locator("input:not([type=hidden]), select, textarea")
                    ).to_have_count(0)

                expect(page.locator("#profbar")).to_have_attribute(
                    "data-profile-ready", kind, timeout=15_000
                )
                exercised_fields += _exercise_reversible_controls(form, page)

                advanced = page.locator("#allopts")
                has_options = bool(expected_flags)
                if has_options:
                    summary = advanced.locator("summary")
                    expect(summary).to_be_visible()
                    if not advanced.evaluate("(el) => el.open"):
                        summary.click()
                    exercised_fields += _exercise_reversible_controls(page.locator("#extra"), page)
                    advanced_forms += 1
                    if advanced.evaluate("(el) => el.open"):
                        summary.click()
                else:
                    expect(advanced).to_be_hidden()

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
            trust = page.locator("#cntrust")
            expect(trust).to_have_value("unknown")
            expect(auto).to_be_disabled()

            # autoApprove is unavailable until the operator explicitly trusts the server.
            trust.select_option("trusted")
            expect(auto).to_be_enabled()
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

            trust.select_option("untrusted")
            expect(auto).to_be_disabled()
            trust.select_option("unknown")
            expect(auto).to_be_disabled()

            # Cancel is a real dialog action. No connector is added or persisted.
            dialog.get_by_role("button", name="Cancel").click()
            expect(dialog).to_be_hidden()
            assert not errors, "uncaught browser JavaScript errors: " + "; ".join(errors)
        finally:
            browser.close()
