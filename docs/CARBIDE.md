# Carbide and external OmniCortex clients

This is the integration guide for a **headless inference server on Proxmox with the OmniCortex dashboard and
interactive clients outside Proxmox**. Carbide owns the hardened inference service; OmniCortex owns the workbench,
dashboard and model-research workflows. Keep those process and privilege boundaries separate.

## Deployment topology

```text
Workstation / laptop / phone                    Proxmox VE host
┌──────────────────────────────────┐            ┌───────────────────────────────┐
│ OmniCortex Studio (workbench)    │            │ LXC                          │
│   ├─ browser dashboard           │  HTTPS /   │  carbide-gateway             │
│   ├─ Godot client                │  VPN        │       │ private Unix socket   │
│   ├─ Kivy / Android client       │◄───────────►│  carbide-engine (llama-server)│
│   └─ terminal client             │            │       │ /dev/kfd + DRM         │
│                                  │            │       └─ GPU + model storage   │
└──────────────────────────────────┘            └───────────────────────────────┘
```

The Proxmox LXC hosts Carbide's inference engine and gateway. It does not need a desktop environment, Studio browser,
Godot client, Kivy UI or interactive login. The engine remains behind Carbide's private Unix socket; clients talk
only to the authenticated gateway. The optional Carbide Studio service is a separate workbench process with a
loopback-only listener and no GPU access; it is not required when the dashboard runs on a workstation.

Carbide's authoritative architecture and service contracts live in the
[Carbide repository](https://github.com/HelaFaye/Carbide):
[AGENTS.md](https://github.com/HelaFaye/Carbide/blob/main/AGENTS.md),
[architecture](https://github.com/HelaFaye/Carbide/blob/main/docs/ARCHITECTURE.md),
[server README](https://github.com/HelaFaye/Carbide/blob/main/server/README.md),
[security baseline](https://github.com/HelaFaye/Carbide/blob/main/docs/SECURITY-BASELINE.md), and
[engine review](https://github.com/HelaFaye/Carbide/blob/main/docs/ENGINE-REVIEW.md).

## Link the external Studio to Carbide

In the OmniCortex Studio instance running on your workstation:

1. Start Studio locally and authenticate to it as its owner.
2. Open **Link → Link an OpenAI-compatible inference endpoint**.
3. Give the connection a short name such as `carbide`.
4. Enter the HTTPS origin exposed by the Carbide gateway. Its internal default is `http://127.0.0.1:7869`;
   that loopback address is only usable by services on the Proxmox host/LXC and is not the workstation URL.
5. Enter Carbide's **client API token** (not the engine API token and not the Studio token).
6. When a private/self-signed TLS certificate is used, enter the certificate's SHA-256 fingerprint. Otherwise the
   workstation must trust the endpoint certificate through its normal CA store.
7. Choose **Verify and link**. Studio calls `GET /v1/models`; if the gateway accepts the client credential and
   returns a nonempty OpenAI-compatible model list, the endpoint is saved and its models appear in the picker.

The client-facing token is used by the gateway to authenticate the external request. Carbide's gateway replaces it
with a separate engine credential for the private engine hop. Never use or copy the engine credential to the
workstation.

The Studio saves linked-host credentials in its protected `links.json` file (mode `0600`). The add API never
returns the submitted token. Removing the link deletes the saved endpoint record from that file.

## What this link provides

An OpenAI-compatible endpoint is an inference connection, not a full Studio or Proxmox management connection:

- model discovery through `GET /v1/models`;
- chat/completions and streaming through the supported `/v1` routes;
- model IDs shown as `carbide:<model-id>` in the external Studio's model picker.

The endpoint does not provide Studio pairing, Carbide host administration, Proxmox VM/LXC lifecycle operations,
GPU telemetry, or OmniCortex's activation-dependent H-Neuron trace, Truth Probe or emotion analysis APIs unless a
separate service implements those APIs. The integration deliberately does not infer GPU ownership or health from a
model list.

For the same reason, a Godot or Kivy client pairs with the **external OmniCortex Studio**, not directly with the
Carbide gateway. Generic OpenAI-compatible applications can call the gateway directly using its client token.

## Network exposure is a separate Carbide deployment task

The current Carbide gateway service template listens on `127.0.0.1:7869`. This is intentionally local-only. It is
not remotely reachable from another machine by default. Before using this link from a workstation, Carbide must
be configured with a secure external path, such as its own TLS-protected listener or an explicitly trusted VPN /
TLS-terminating reverse proxy. Retain its client-token check and keep the engine on the private Unix socket.
Do not publish the llama-server engine port, expose the Unix socket, or weaken the gateway's route/method allowlist.

This OmniCortex integration adds the endpoint configuration and forwarding support; it does not change Carbide's
gateway bind address, certificate, firewall, VPN or reverse-proxy configuration.

## Reusing the dashboard for Carbide operations

The same external Studio dashboard can be the workbench UI for Carbide. The inference endpoint is one adapter. Future
Carbide-specific status/operations should use a separately designed, narrowly scoped API with its own authorization
and audit model, not new administrative endpoints on the OpenAI inference gateway. This preserves Carbide's
separation between inference policy, host administration, and OmniCortex workbench features.

## Hardware evidence

A successful endpoint probe proves only that `/v1/models` was reachable and returned model identifiers. It does
not qualify the LXC device mapping, MI50 PCIe/KFD/ROCm/HIP execution, engine parity, model correctness, thermal
stability or performance. Those are Carbide's separate platform and engine acceptance gates.
