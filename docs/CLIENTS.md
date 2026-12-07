# Three ways to use Studio: web, terminal, Godot

Studio is the workbench and control plane. It can run beside a local inference engine or on a separate
computer, where it connects to remote inference endpoints and keeps the workbench's jobs, projects, review data
and settings. Browser pages, Godot, Kivy/Android and terminal clients use the same Studio API.

For a Proxmox-hosted inference deployment, keep the engine and gateway in the LXC and run the interactive Studio
dashboard/client on a workstation or laptop. Studio can link an OpenAI-compatible gateway such as Carbide without
installing the desktop client on Proxmox; see [CARBIDE.md](CARBIDE.md).


| | web pages | terminal (`scripts/oc.py`) | Godot (`plugins/godot-client/client`) |
|---|---|---|---|
| start | `./omnicortex` (opens the browser) | `./omnicortex cli …` | `./omnicortex godot`, or the Godot client tab (the `godot-client` add-on: gets Godot, opens the client, or downloads it for another computer) |
| chat, `auto` routing, check a reply, mark it right/wrong | ✓ (plus tools and documents) | ✓ `chat` (`/check`, `/right`, `/wrong`) | ✓ |
| models: list, stats, load | ✓ (plus downloads, per-model settings) | ✓ `list-models`, `load-model` | ✓ |
| jobs: start any kind, follow the log | ✓ | ✓ `start-job`, `follow` | ✓ (forms filled from the workspace) |
| projects: plan, approve, start, review results, answer questions | ✓ | ✓ `create-project`, `get-project`, `review-task`… | ✓ |
| project requirements | ✓ | ✓ `project-requirements` | status and check |
| neuron review | ✓ | ✓ `review-summary` | ✓ summary, and the 3D view natively |
| features and emotions: train, read a reply, circuits, steer | ✓ | ✓ `list-features`; train with `start-job --kind feat_*` / `emo_*` | the list and the jobs; reading and steering open in the browser |
| 3D views of replies and review periods | three.js in the browser | the link to the browser view | **native**: orbit, layer filter, F12 screenshots |
| workspaces, models per subject, tool approval | ✓ (edit everything) | ✓ switch, pick, quick settings | ✓ switch, pick, quick settings |
| setup: health check, requirements, build llama.cpp, restart | ✓ | ✓ `doctor`, `requirements`, `start-job --kind build_llama`, `restart` | ✓ |
| labs | ✓ | `python viz/hub.py` | start, stop, open |
| remote hosts (LM Studio, Ollama… without OmniCortex) | ✓ add, pair, send models | ✓ `remote-hosts`, `remote-call` | their models in the model list |
| OpenAI-compatible inference endpoints (including Carbide) | ✓ verify and link | use the endpoint's URL and key with compatible tools | models appear as `name:model`; inference only |

Edited only on the web pages (or their own command-line tools): workspace
folders, ordered tool rules with argument regexes (`scripts/tool_rules.py`),
per-model llama-server settings, MCP servers, documents for chat, pairing,
linked machines and adding remote hosts ([REMOTE.md](REMOTE.md)). These are
set up once, not used from minute to minute.

## Installation profiles

The repository provides three source-checkout bootstrap profiles. Run them from the repository root with Python 3.10 or newer:

```bash
python scripts/install_product.py --profile studio
python scripts/install_product.py --profile client
python scripts/install_product.py --profile combined
python scripts/install_product.py --profile client --check
```

- **`studio`** installs the local Studio service, browser UI and terminal tools. This is the default when the existing Windows, macOS or Linux double-click installer is run without extra arguments.
- **`client`** copies only the Godot client project and its launcher to the current user's application-data directory. It does not install Studio, PyTorch, llama.cpp or model weights. The first launch downloads Godot `4.7.2-stable` from the official Godot GitHub release and verifies the asset against that release's `SHA512-SUMS.txt` before extraction.
- **`combined`** runs the Studio installer first, then installs the independent Godot desktop client. Use `--yes --torch none` to choose the smaller CPU/llama.cpp Studio path; it still does not install model weights.

The client runtime mapping follows `plugins/godot-client/get_godot.py`: Linux x86-64, ARM64 and ARMv7; Windows x64 and ARM64; and the universal macOS build for Intel and Apple silicon. Linux ARMv7 is supported through Godot's official linux.arm32 release asset; Windows x86 remains unsupported and is rejected rather than silently falling back. This is installer/runtime mapping, not physical board qualification.

The existing double-click launchers accept the same profile argument. For example, run `Install OmniCortex.bat --profile client` on Windows, `./Install OmniCortex.command --profile combined` on macOS, or `./install-gui.sh --profile client` on Linux. Native `.deb`, AUR/PKGBUILD, MSI/MSIX, DMG and PKG packages are still separate work; these scripts run from a repository checkout.

## Client and server on different machines

Godot, Kivy/Android and the terminal client can run independently of Studio. The browser is simply the web client
for the Studio instance you choose to run. For a Proxmox/Carbide deployment, Studio itself can run on the workstation:
it links to the inference gateway, while the LXC remains headless. This keeps rendering and user interaction off the
GPU server.

1. On the inference machine, start the inference service. For Carbide, its gateway defaults to loopback; an external
   Studio requires a deliberately configured TLS/VPN/reverse-proxy path, not a direct engine listener
   ([CARBIDE.md](CARBIDE.md)).
2. On the workstation, run OmniCortex Studio locally. Open **Link** and add an OpenAI-compatible inference endpoint:
   enter a stable name, the gateway's HTTPS origin, and its client API token. Studio verifies `GET /v1/models`
   before saving the endpoint. For a private/self-signed TLS certificate, provide its SHA-256 fingerprint.
3. Start the user-facing client against that workstation's Studio:
   - **Godot**: **Connect** → address, owner token and certificate file for a self-signed Studio; or pair with a
     link from Studio's **Link** page. Connections are remembered.
   - **Kivy/Android**: pair with the QR code or link from Studio's **Link** page. The client receives its own
     revocable device token.
   - **Terminal**:
     `python scripts/oc.py --studio https://workstation:7870 --token-file studio.token --cafile studio.pem list-models`,
     or set `OC_STUDIO_URL` and `OC_STUDIO_TOKEN`.
4. For a standalone OmniCortex worker instead of Carbide, the GPU machine can run OmniCortex Remote and Studio on
   another computer pairs it through **Remote → Add a host**. A raw OpenAI-compatible endpoint is not a Studio
   pairing server.

The Studio owner token can do everything. A paired computer may use models, chat and checks; jobs, projects, review
and settings need the owner. The Godot client greys out the tabs a pairing cannot use.

## The Godot client

```bash
./omnicortex godot                                     # or: godot --path plugins/godot-client/client
OC_STUDIO=https://gpu-box:7870 OC_TOKEN=… godot --path plugins/godot-client/client
OC_API=http://127.0.0.1:7880 godot --path plugins/godot-client/client res://main.tscn   # the 3D viewer alone (viz/bloom.py)
```

Tabs, grouped as in the web sidebar: Connect, Chat, Models, **Tasks** (Jobs,
Projects), **Studio** (Features, Review, 3D, Lab), Settings, Setup.
`OC_TAB` opens any of them, including a page inside a group. Links in
messages work as on the web pages: "Setup → Build llama.cpp" opens the build
job, "Jobs → Evaluate" opens TestQA filled in for a model, and a checked
reply's *open in 3D* switches to the 3D tab. The 3D tab:
- plays a checked reply token by token, or a review's periods frame by frame;
- plays a decoding-lab recording with its emotion lanes, the emotion jewel and the features at each token;
- keeps its controls on screen however you move the camera: orbit, pan, zoom, preset views and the sway toggle ([WIDGETS.md](WIDGETS.md));
- **Layers** limits the view to a range of layers;
- **Screenshot** or F12 saves a PNG under the app's user folder;
- keys: Space play/pause, ←/→ step, N next flagged token.

`OC_SHOTS=<folder>` makes the client screenshot every tab and quit, which
is how the docs' images are made.

Needs Godot 4.7 or newer (the standard build; .NET is not needed). The headless UI smoke test is in `plugins/godot-client/client/tests/ui_smoke.gd`; it visits all top-level and grouped tabs and exercises reversible controls. It does not yet test live API workflows or rendered 3D interactions; see [UI_E2E.md](UI_E2E.md).

## The terminal client

```bash
python scripts/oc.py                                  # the commands
python scripts/oc.py chat --model auto                # interactive
python scripts/oc.py start-job --kind testqa --values '{"endpoint": ["m=http://127.0.0.1:7870/v1@MODEL"], "out": "runs/t.json"}'
python scripts/oc.py follow JOB_ID
python scripts/oc.py subject-defaults --set code=acme/coder-q4_k_m
python scripts/oc.py tool-approval --kind destructive=deny
```

Every MCP tool ([CONNECT.md](CONNECT.md)) is a command, with the same
arguments; `--json` prints the raw answer.
