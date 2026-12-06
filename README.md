# AI Relay Hub

[简体中文](README.zh-CN.md)

**v0.1.0 — public seed release.** AI Relay Hub (灵枢台) is a local-first hub for pairing mobile devices with AI conversations on a Windows computer. It provides a local web interface, browser extension, optional desktop adapters, and a Flutter Android client. Some integrations depend on the target application's interface and may change.

Repository and update checks: `xihaluandun/ai-relay-hub`.

## Getting started

1. On Windows, install Python 3.11 and Git, then start `start_hub.bat`. For the optional desktop window, install the desktop GUI requirements and run `start_desktop.vbs`.
2. Open `http://localhost:8765/admin` on the computer, select a network interface and pair a phone using the one-time code or QR code.
3. For browser integrations, load `browser-extension/` in Chrome or Edge developer mode and copy the extension credential from the local administration page. Review the settings before enabling optional desktop adapters.
4. Select Simplified Chinese or English in settings; the default follows the system language. Android language preference is stored on the device.

See [Hook setup](docs/HOOKS_SETUP.md), `config.example.yaml`, and `CONTRIBUTING.md` for details. Local configuration, data, uploads, logs, and credentials are excluded from Git.

## Security and limitations

Pairing codes are short-lived and single-use. Remote tunnel requests cannot access administration or hook endpoints. Limit file browsing roots and use trusted networks. Plain HTTP on a local network does not encrypt traffic; check your network and tunnel setup before enabling HTTPS remote access. Browser and desktop interfaces may change: verify delivery and attachments in the target app. Desktop focus and clipboard access are opt-in. Android and remote network behavior depend on the user's environment.

## Quality checks

```powershell
python -m pytest -q -W error
python scripts/check_privacy.py
cd android-app
flutter analyze --no-pub
flutter test --no-pub
```

Run `node --check` for each JavaScript file. The privacy check is an aid, not a guarantee. Do not commit private data or credentials.

## Roadmap

- Combine related services from the same vendor while retaining source routing.
- Support more AI web and desktop applications.
- Coordinate tasks across AI tools.
- Explore an optional, easier official remote relay service.

## License and commercial boundary

The open-source core is available free of charge under the [GNU Affero General Public License v3.0](LICENSE), including for personal use and learning. AGPL obligations apply to redistribution and network use; consult the license text. Future paid services, hosted relay or other commercial offerings may be separate from the open-source core; no paid service is included or required for local use.

## Release automation

After reviewing the repository and configuring GitHub Actions, push a release tag to build Windows and Android artifacts:

```powershell
git tag v0.1.0
git push origin v0.1.0
```

The workflow also supports manual dispatch. This preparation does not publish a repository, tag, release or binaries.
