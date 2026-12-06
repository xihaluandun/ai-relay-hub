# AI Relay Hub · 灵枢台

[简体中文](README.zh-CN.md) · [Download releases](https://github.com/xihaluandun/ai-relay-hub/releases) · [Build status](https://github.com/xihaluandun/ai-relay-hub/actions)

**Bring AI conversations from your computer to your phone or tablet.** AI Relay Hub is a local-first hub: run the service on a Windows computer, then connect from a mobile browser or Android app to view conversations, reply, browse computer files and receive alerts. This is the **v0.1.0 public seed release**; integrations depend on third-party websites and applications and can change.

> Every screenshot below uses isolated synthetic data. Conversations, files, pairing code and QR image are examples and cannot be used to pair a device.

![Three-column desktop command center with controls, AI status and pairing](docs/screenshots/pc-command-center.png)

![Tablet split view with conversations on the left and chat on the right](docs/screenshots/tablet-split-view.png)

| Folder hierarchy | Markdown conversation | Computer file picker |
|:---:|:---:|:---:|
| ![Mobile folders](docs/screenshots/mobile-folders.png) | ![Mobile conversation](docs/screenshots/mobile-chat-markdown.png) | ![Mobile file picker](docs/screenshots/mobile-file-picker.png) |

## Before you start

- A Windows computer and a phone or tablet on the same trusted local network.
- Chrome or Edge, signed in to the relevant AI websites, for browser integration.
- A mobile browser can be used now; an Android APK appears in Releases only after a successful release build.
- Keep the computer service running. Treat pairing codes, extension credentials and tunnel credentials as private.

## ① Download and start the computer app

1. Open [Releases](https://github.com/xihaluandun/ai-relay-hub/releases), choose the latest release, expand **Assets**, download the Windows archive and extract it.
2. Start `AI-Relay-Hub.exe` from the extracted folder and wait for the administration page. Closing the window normally hides it to the system tray; choose Quit from the tray menu to stop it.
3. If no files are available, check [Actions](https://github.com/xihaluandun/ai-relay-hub/actions). **The current v0.1.0 Android build failed, so the final Release has not been published automatically.** A tag alone does not mean installers are available.
4. Source users can install Python 3.11 and Git and run `start_hub.bat` in the project folder. For the desktop window, install the dependencies in `pc-hub/requirements-desktop-gui.txt` and run `start_desktop.vbs`. The source-based administration page is `http://localhost:8765/admin` and opens on the computer itself.

## ② Pair a phone or tablet once

1. In the computer administration page, find **Mobile pairing** and select a network interface reachable by the phone. Keep both devices on the same trusted network and allow Windows Firewall access if needed.
2. In the Android app choose **Scan pairing QR code**. For the web client, scan the administration page QR code with the phone to open the page; you can also enter the one-time code when prompted.
3. After pairing, the AI lobby opens. Pairing codes expire and are single-use; select **Refresh pairing code** if needed. The app or browser stores the device pairing, so subsequent connections usually do not require pairing again.
4. To revoke devices, select **Revoke all devices** on the computer; pairing will then be required again. The QR image in this README is a nonfunctional illustration: use the live QR code on your own computer.

## ③ Connect Gemini, Grok, Claude and ChatGPT websites

1. Extract the published extension archive, or use `browser-extension` from a source checkout. **Browser extension → Open extension folder** in the administration page can also locate the project extension.
2. Open Chrome or Edge's extensions page, enable **Developer mode**, choose **Load unpacked**, and select the extension folder.
3. On the computer, expand **Extension and hook connection** and copy the extension credential. Open the extension popup, enter the credential and save/connect. Do not share it.
4. Open and sign in to the AI website, refresh it and wait for the extension to connect. When its conversation appears in the mobile lobby, try a message and verify in the target website that the message and attachments arrived.
5. Hub synchronizes extension files and requests a reload when it detects a newer version. You can also choose **Reload extension** in the administration page or reload it manually in the browser. If an installed development version has a higher version number than the current build, refresh it manually once.

Website layout, browser permissions and page state affect integrations; the extension does not replace the AI account sign-in. See [Hook setup](docs/HOOKS_SETUP.md) for hooks. The project does not automatically rewrite other AI application configuration.

## ④ Desktop AI integration and local history

1. Enable **Desktop integration** in the computer administration page. Expand its settings and choose a preset or scan open applications and select one. WorkBuddy and Antigravity can be selected when detected; Codex can also be used through local-history import.
2. To send to desktop windows from a phone, separately enable **Allow automatic window switching and sending**. This temporarily changes focus and uses the clipboard, so save anything you need from the clipboard first. Notification monitoring is also opt-in and depends on operating-system permissions.
3. Enable **Local history sync**, select **Sync local history**, and wait for the result. The report lists additions and skip categories by source. What can be imported from Codex, Antigravity and Cherry Studio depends on source databases and files present on that computer.
4. Return to the mobile lobby. Zero additions may mean records were already imported, a source is empty, files are missing or an app was not detected. Read the source result rather than assuming every conversation has been imported.

## ⑤ Files, groups, search, voice and remote access

### Attach computer files

Open a conversation and choose **Attach computer files**. Navigate folders using breadcrumbs, search or filter by type; switch between large grid, small grid, masonry and list views. Select files, choose **Attach selected**, then send the message. Allowed roots and sensitive-path filters restrict browsing; verify the target AI accepts the attachments.

### Organize and read conversations

The lobby groups conversations by AI and project. ChatGPT / Codex share a display group by default, while each row retains its source and replies use the original route. Create global collections and long-press a conversation for grouping actions. Expand or collapse long messages with the arrow. Search supports keywords and date ranges. Markdown messages provide links, code blocks and copy buttons.

### Playful voice alerts

Open **Voice settings** on the mobile client, enable announcements and choose sci-fi bridge, playful, brief or custom text; preview the voice first. Chinese and English follow the interface language. Browsers may require a click or permission before speaking; if a matching voice is unavailable, a fallback may be used.

### Remote HTTPS tunnel

1. First complete pairing and test on a trusted local network. Enable **Remote access (HTTPS tunnel)** in the computer administration page. If Windows cannot find `cloudflared`, Hub attempts to download it from the official release, shows progress and starts a quick tunnel. If that fails, use the [official Cloudflare download](https://github.com/cloudflare/cloudflared/releases/latest).
2. A quick address is intended for testing and normally needs no account or domain; it stops working when the process stops. Keep the resulting HTTPS URL and device credentials private. [Cloudflare's Quick Tunnel guide](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)
3. For a fixed hostname, [create or sign in to a Cloudflare account](https://dash.cloudflare.com/sign-up), then follow the [official tunnel guide](https://developers.cloudflare.com/tunnel/get-started/) to create a tunnel and application route. A domain is normally required. Enter the tunnel credential and public HTTPS address under **Named tunnel (optional)**, save, select fixed mode and enable remote access. Credentials stay in an ignored local directory; never commit or share screenshots of them.
4. Tunnel requests cannot access the administration page, administration API or hook API. Returning from HTTPS to a LAN connection can be limited by browser mixed-content or local-network permissions. Disable the tunnel when not needed.

## ⑥ Frequently asked questions

**The phone cannot scan or connect.** Confirm that the computer service is running, the correct interface is selected, both devices share a trusted network, and the firewall permits access. Refresh an expired code. Some browser features require a secure context.

**A website conversation is missing.** Check that the extension is loaded, the credential is correct, and the AI website is signed in and refreshed. Inspect extension status in the administration page. Website redesigns may break selectors.

**Local history shows zero additions.** Inspect the skip categories. Repeated imports are deduplicated; missing source files cannot be recreated from an index. Other Cherry Studio storage locations are not guaranteed to be covered.

**Sending, attachments or notifications fail.** Check the target app, window-focus permission, existing drafts and notification permissions. Verify the result in the target app; after a disconnect, do not blindly resend.

**Why is there no APK in Releases?** The tag and workflow files were pushed, but the Android cloud build for this version failed. Check the Release run in [Actions](https://github.com/xihaluandun/ai-relay-hub/actions) and wait for a fix and rebuild.

## Privacy, contribution and license

Pairing codes are short-lived and single-use. Device credentials, local databases, uploads, logs and tunnel credentials are stored in Git-ignored locations. Sensitive-path filtering assists file browsing; restrict allowed roots as well. LAN HTTP is not encrypted: use it only on a trusted network and use HTTPS for remote access. Never commit real conversations, accounts or secrets in screenshots, logs, reports or code.

The open-source core is licensed under [AGPL-3.0](LICENSE) and is free for personal use and learning; follow the full license when distributing it or providing network access. Separate commercial services may be offered in the future and are not required for local use. See [CONTRIBUTING](CONTRIBUTING.md). Before contributing, run `python scripts/check_privacy.py` and `python -m pytest -q -W error`; automated privacy checks do not replace manual review.

Roadmap: more same-vendor grouping, additional AI integrations, cross-AI task flows, and an optional official remote relay.
