# Cross-client UI end-to-end testing

This is the test contract for user-facing OmniCortex clients. A UI test must activate controls through their real widget/browser event paths and assert the resulting state or service interaction. API/controller tests and static inventories remain useful supporting checks, but do not count as a completed user journey.

## CI entry points

| Client | CI coverage | User interactions exercised | Boundary |
|---|---|---|---|
| Studio web, desktop + mobile | `.github/workflows/tests.yml`, job `browser-ui` | Existing journey: onboarding, Help menu, chat model selection/submission, Docs collection creation, desktop Tasks flyout → Jobs, job form selection, mobile More keyboard/pointer/Escape flows. Navigation inventory clicks every desktop rail and grouped-flyout destination. The form suite opens every advertised Jobs kind, changes/restores each generated field and available advanced option, and opens Settings → Add connector to exercise URL/command transport, all four auth modes and the auto-run toggle before Cancel. | Chromium only. Job submission, connector Add/save, permissions, other per-page destructive actions, and all remaining Settings sections are intentionally not executed. Generated boolean controls wrap their native checkbox and visible text in one label; help icons remain outside the label. Playwright independently activates the visible label and native input, then verifies that the original state is restored. |
| Android Kivy | `.github/workflows/android.yml`, jobs `apk` and `emulator` | Builds the distributable APK and x86_64 emulator APK. The emulator installs and launches the real app against deterministic fake Studio over pinned TLS. Its 13-step self-test activates Pair, Refresh, Spinner model selection, Send, Risk, Truth and Emotions buttons, fills and submits the Truth dialog, opens/cancels and opens/saves the Fix dialog, navigates to Review and submits lookup, returns to Chat, exercises idle Stop and New, activates Scan QR, verifies saved pairing reload, then activates Unpair. | Emulator only; fake Studio, not a live deployment. x86_64 emulator success does not qualify physical Android, ARM ABI/device compatibility, camera hardware, Play Services on user devices, or real network conditions. |
| Godot native client | `.github/workflows/tests.yml`, job `godot-ui` | Imports the project and visits all seven top-level tabs and both grouped tab sets. On each active page it inventories buttons, selectors, checkboxes, line edits and text edits; cycles selectors through their `item_selected` signal, toggles/restores checkboxes, changes/restores editable text, and keyboard-activates safe local/disconnected actions. New chat is checked for the resulting empty state. A separate synthetic-trace smoke test builds real MultiMeshes and exercises layer filtering, risk-strip/emotion-graph seeking, playback, axis-ball and Frame/Projection/Sway gizmo buttons, wheel zoom and screenshot output. A second fake-Studio journey uses the real HTTPRequest client to connect, load/select a model, send and check chat, submit a fake Jobs form, create/approve a draft project, save a tool-policy setting, and visit Review, Features, 3D, Lab and Setup pages. | Native UI under Xvfb with Mesa software OpenGL and deterministic synthetic trace data; no real Studio server is connected. The test drives real redraw scheduling and verifies state/control wiring plus PNG creation, but does not qualify hardware GPU drivers, high-density traces or physical-device rendering. Fake-Studio contract is local and deterministic; it does not qualify a live deployment, authentication over TLS, or external model/job execution. |
| Kivy desktop | `.github/workflows/tests.yml`, job `kivy-desktop-ui` | Installs Kivy 2.3.1 and its desktop runtime, then runs the screen-build check and the 13-step widget-driven self-test under Xvfb against fake Studio. This drives the same Pair/Chat/Lookup buttons and dialogs as the Android emulator. | Virtual display, not a physical desktop or phone; no live Studio deployment. |

## Running the checks locally

### Browser

```bash
python -m pip install -r browser_tests/requirements.txt
python -m playwright install --with-deps chromium
python -m pytest -q -ra browser_tests
```

### Android

The Android workflow runs on pull requests touching `clients/kivy/**`, `tests/android/**`, `tests/test_kivy_client.py`, or its workflow. It builds both APK variants, then runs `tests/android/run_selftest.sh`.

### Desktop Kivy

The `kivy-desktop-ui` job installs Kivy 2.3.1 plus Xvfb/SDL2 runtime packages, then runs the screen-build test and the fake-Studio widget self-test. Locally, install those dependencies and run:

```bash
python -m pytest -q -ra tests/test_kivy_client.py::test_kivy_app_screens_build tests/test_kivy_client.py::test_app_selftest_on_the_desktop
```

### Godot

The CI job downloads Godot 4.7.2 using the repository's SHA-512-verifying downloader, imports the project, and runs:

```bash
godot --headless --editor --path plugins/godot-client/client --quit
godot --headless --path plugins/godot-client/client --script res://tests/ui_smoke.gd
sudo apt-get install xvfb libgl1-mesa-dri libegl1
LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a godot --rendering-method gl_compatibility --path plugins/godot-client/client --script res://tests/3d_smoke.gd
```

## Coverage rules and remaining work

1. Keep browser navigation coverage inventory-driven so new rail destinations and grouped flyout links are visited automatically. Keep dynamic Jobs form coverage schema-driven so new job kinds are exercised without launching jobs. Jobs with an intentionally empty `fields` schema (for example `env_snapshot`) have no generated form controls; assert that they remain control-free rather than requiring an empty form container to be visible, and continue exercising any advertised advanced options.
2. Extend the deterministic Godot fake-Studio journey to cover pairing/TLS, model loading, project task lifecycle, owner/device permissions, and the remaining settings/setup actions. The current fake server covers the owner HTTP path and deliberately stubs expensive work.
3. The deterministic synthetic Godot 3D smoke test now exercises layer filters, frame stepping, playback, axis-ball and gizmo-button input, wheel zoom and screenshot-file output under Mesa software rendering. Extend it with hardware rendered-pixel qualification, including high-density traces and screenshot comparisons; the software renderer does not establish GPU-driver correctness.
4. Continue browser journeys page-by-page for remaining forms, dialogs, settings and review flows. Exercise reversible controls and representative rejected submissions against the disposable Studio fixture; never blindly invoke destructive actions or launch expensive jobs.
5. Preserve Android screenshots, logcat and self-test step records as CI artifacts. Add physical-device qualification separately; emulator success is not a phone compatibility claim.
6. Treat the current Kivy control coverage as a real widget-event path, not proof of every possible native OS gesture, keyboard/accessibility behavior or device integration.

Generated boolean controls should keep the native checkbox and its visible text inside one wrapping `<label>`, with tooltips/help affordances outside that label. Browser coverage must activate the visible label and native input independently, then restore the original value. Long-field focus help uses a fixed-position overlay, not an inline row that changes document flow during blur. Pointer diagnostics must guard `elementFromPoint()` with finite client coordinates because `input` and `change` events do not carry pointer coordinates.

A check is complete only when it runs on the exact branch head and its logs/artifacts are inspected. A workflow definition, successful build, API unit test or static UI inventory is not by itself proof that a person can complete the corresponding workflow.
