# Cross-client UI end-to-end testing

This is the test contract for user-facing OmniCortex clients. Tests must drive the rendered interface or its actual application controls; API-only tests and static DOM assertions are useful supporting checks, but do not count as an end-to-end UI journey.

## CI entry points

| Client | CI coverage | User interactions exercised | Boundary |
|---|---|---|---|
| Studio web, desktop + mobile | `.github/workflows/tests.yml`, job `browser-ui` | Onboarding dismissal, Help menu open/close, chat model selection and submission, Docs collection creation, desktop Tasks flyout → Jobs, job kind/form selection, mobile More open/close, Space activation, Escape/focus return, pointer activation and navigation | Chromium only; the inventory test visits rail and grouped-flyout destinations, but does not yet exercise every action inside every page |
| Android Kivy | `.github/workflows/android.yml`, jobs `apk` and `emulator` | Build debug APK; install and launch it in an x86_64 Android emulator; pair over pinned TLS; load models; stream chat; run risk, truth, emotion and correction flows; review lookup; open QR scanner or validate the device's explicit unavailable/downloading state; reload saved pairing after app restart | Uses a deterministic fake Studio; emulator is not a physical phone and does not qualify ARM/native Android behavior |
| Godot native client | `.github/workflows/tests.yml`, job `godot-ui` | Import/parse the project, visit all seven top-level tabs and both grouped tab sets, cycle available option selections, toggle reversible checkboxes, and invoke the local New chat action | Headless UI/control smoke only; no rendered-pixel, pointer/keyboard, real Studio network, model, job, project, TLS-pairing or 3D interaction qualification yet |
| Kivy desktop | Python API/controller tests in `tests/test_kivy_client.py` and `tests/test_kivy_client.py`-related suite | Pinned-TLS pairing, models, streaming, reply checks, lookup and credential persistence at the client API/controller layer | A real desktop Kivy window and its controls are not yet driven end-to-end |

## Running the checks locally

### Browser

```bash
python -m pip install -r browser_tests/requirements.txt
python -m playwright install --with-deps chromium
python -m pytest -q -ra browser_tests
```

### Android

Run the `android` workflow manually or on a pull request touching `clients/kivy/**`, `tests/android/**`, `tests/test_kivy_client.py`, or its workflow. It builds both the distributable APK and an x86_64 emulator APK, then runs `tests/android/run_selftest.sh`.

### Godot

The CI job downloads Godot 4.7.2 using the repository's SHA-512-verifying downloader, imports the project, and runs:

```bash
godot --headless --editor --path plugins/godot-client/client --quit
godot --headless --path plugins/godot-client/client --script res://tests/ui_smoke.gd
```

## Coverage rules and remaining work

1. Keep browser navigation coverage inventory-driven so new rail destinations and grouped flyout links are visited automatically.
2. Add a fake Studio contract for the Godot client, then drive Connect/pairing, model selection, chat, Jobs, Projects, Settings and Setup against it. Keep destructive or expensive operations stubbed and assert their outgoing requests and resulting UI state.
3. Extend Godot's 3D view checks with a deterministic trace fixture; verify layer filters, frame stepping, playback, camera controls and screenshot output. Headless control tests alone do not establish rendering correctness.
4. Extend browser journeys page-by-page: enumerate forms, selects, toggles and dialogs, exercise reversible controls, and test representative successful and rejected submissions against the disposable Studio fixture. Never blindly click destructive actions or launch expensive jobs.
5. Preserve Android screenshots, logcat and self-test step records as CI artifacts. Add physical-device qualification separately; emulator success is not a phone compatibility claim.
6. Add a real desktop Kivy UI run under a virtual display using the same disposable fake Studio and self-test, rather than treating controller tests as UI coverage.

A check is complete only when it runs on the exact branch head and its logs/artifacts are inspected. A workflow definition, successful build, API unit test or static UI inventory is not by itself proof that a person can complete the corresponding workflow.
