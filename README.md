<div align="center">

# AI Relay Hub · 灵枢台

**A Sci-Fi Command Center that puts every AI on your PC right into your phone & tablet.**

No window switching. No laggy remote desktop. Get instant completion alerts, playful voice announcements, reply with one tap, and browse & attach files directly from your PC's hard drive.

**English** · [简体中文](README.zh-CN.md)

![Version](https://img.shields.io/badge/version-v0.1.0--alpha-22d3ee?style=flat-square)
![License](https://img.shields.io/badge/license-AGPL--3.0-818cf8?style=flat-square)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Android%20%7C%20Chrome%20%2F%20Edge-10b981?style=flat-square)

</div>

---

## Why AI Relay Hub?

If you run **Gemini, ChatGPT, Codex, Grok, Claude, WorkBuddy, Antigravity, or Ollama** on your computer, you know the pain:

- You step away while an AI agent is running a long task and have **no idea whether it finished or is stuck waiting for your approval**;
- You want to reply from your phone, but **the images, PDFs, or code files you need to attach live on your PC**;
- Pinning and zooming a full remote desktop on a phone screen is slow, tiny, and exhausting.

**AI Relay Hub (灵枢台)** is a lightweight, local-first bridge built specifically for AI workflows:

- **One Hub for Every AI**: Unify web AIs, desktop AI clients, and local models into clean sci-fi 3D folder cards with pulsing unread alerts.
- **Read, Approve & Reply Anywhere**: Clean Markdown rendering with copyable code blocks, clickable links, compact collapsible long messages (`⌄` / `⌃`), send queues, and optional **fun voice alerts**.
- **Reverse PC File Picker (4 Views)**: Browse folders on your PC right from your phone using **Large Grid, Small Grid, Masonry, or List** views, attach local PC files directly into your AI, or upload any file from your phone.
- **Pair Once, Reconnect Automatically**: Scan a QR code once on your home Wi-Fi; switch seamlessly to an encrypted HTTPS tunnel when you leave home (zero conflict with phone VPNs).
- **100% Local-First & Private**: Your chat history, credentials, and files stay strictly on your own machine—never stored on third-party clouds.

---

## Screenshots

### Windows Desktop Command Center (Frameless & System Tray)
Control everything with simple toggle switches—no manual config file editing required.

![Windows Desktop Command Center](docs/screenshots/pc-command-center.png)

### Responsive Tablet Split-Screen & Mobile 3D Folder Hierarchy
Tablets expand into a dual-pane command deck, while phones organize every AI into clean **Large Folder → Tree Subgroup → Compact Chat Row** tiers.

<p align="center">
  <img src="docs/screenshots/tablet-split-view.png" alt="Tablet Split View" width="64%" />
  <img src="docs/screenshots/mobile-folders.png" alt="Mobile 3D Folder Hierarchy" width="31%" />
</p>

### Clean Markdown Reading & 4-View PC File Picker
Collapsible long replies with a minimal chevron toggle, clickable cyan links, copyable code blocks, and a desktop-class multi-view PC file picker.

<p align="center">
  <img src="docs/screenshots/mobile-chat-markdown.png" alt="Mobile Chat and Collapsible Long Messages" width="46%" />
  <img src="docs/screenshots/mobile-file-picker.png" alt="4-View PC File Picker" width="46%" />
</p>

---

## Quick Start (3 Minutes)

> Currently **`v0.1.0` Public Alpha** (Windows-first, with macOS / Linux planned via our cross-platform abstraction layer).

### Step 1: Launch on Windows
1. Download **`AI-Relay-Hub-Windows.zip`** from the **[Releases page](https://github.com/xihaluandun/ai-relay-hub/releases)** and extract it;
2. Double-click to launch **AI Relay Hub** (runs cleanly without a console window; closing minimizes it to the system tray);
3. If Windows Firewall prompts, allow access on **Private networks**.

*(Running from source? Clone the repo and double-click `start_desktop.vbs` or `start_desktop.bat`.)*

### Step 2: Pair Your Phone or Tablet (One-Time Handshake)
1. Connect your phone/tablet to the **same Wi-Fi** as your PC;
2. Install **`AI-Relay-Hub-Android.apk`** from **[Releases](https://github.com/xihaluandun/ai-relay-hub/releases)** (or scan the QR code with your mobile browser to use the built-in web interface);
3. Scan the QR code on the right side of the PC app. Your device stays paired automatically on future launches.

### Step 3: Connect Your AIs (Just Flip Switches)
- **Web AIs (Gemini / ChatGPT / Grok / Claude)**:
  1. Click **Open Extension Folder** in the PC app (or extract `AI-Relay-Hub-Browser-Extension.zip` from Releases);
  2. Open `chrome://extensions` or `edge://extensions`, enable **Developer mode**, click **Load unpacked**, and select the folder;
  3. Paste the Extension Token from the PC app into the extension popup and connect. Future updates hot-reload automatically!
- **Desktop AIs (WorkBuddy / Antigravity / Codex / Cherry Studio)**:
  - Turn on **Desktop Adaptation** and **Auto-Focus & Send** in the PC app sidebar;
  - Pick presets or click **Scan Running Apps** to add any visible desktop AI; toggle **Local History Sync** to pull existing Codex / Antigravity history into your mobile hub.

### Step 4: Remote Access Away from Home (Optional, VPN-Friendly)
- Flip **Remote Access (HTTPS Tunnel)** in the PC sidebar to spin up a private, unique encrypted HTTPS tunnel automatically synced to your paired phone—zero conflict with mobile VPNs;
- Every user gets a completely unique tunnel URL protected by your private pairing token, and the PC admin panel is strictly blocked over remote connections;
- Want a permanent fixed domain that survives PC reboots? Paste your own Cloudflare Tunnel Token in the optional collapsible section (see [Cloudflare Tunnel Docs](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/)).

---

## Roadmap

- [x] **`v0.1.0` (Current)**: Bilingual Sci-Fi Command Center, frameless Windows desktop app, adaptive Android phone/tablet app, browser extension, desktop AI adapter & local history sync, 3D folder hierarchy, 4-view file picker, voice alerts, and HTTPS remote tunnel.
- [ ] **`v0.2.0`**: Full vendor-level unification (seamlessly merge web & desktop sessions per provider with deduplication) + broader AI adapter catalog + automated API quota tracking.
- [ ] **`v0.3.0`**: **Cross-AI Task Relay & Summary** (hand off one AI's output straight to another AI and aggregate results).
- [ ] **`v1.0.0`**: macOS / Linux support + optional zero-config hosted fixed relay service.

---

## License

Licensed under **[GNU AGPL-3.0](LICENSE)**. Free for personal use; contributions for new AI adapters and additional language packs are warmly welcome—see [CONTRIBUTING.md](CONTRIBUTING.md).
