# 灵枢台（AI Relay Hub）

[English](README.md)

**v0.1.0 公开种子版。** 灵枢台是本地优先的 AI 会话中枢，可让手机连接 Windows 电脑上的 AI 会话。项目包含本地网页、浏览器扩展、可选桌面适配和 Flutter 安卓客户端。部分适配依赖目标软件的界面，可能随软件更新而变化。

开源仓库与更新检查：`xihaluandun/ai-relay-hub`。

## 快速开始

1. 在 Windows 安装 Python 3.11 和 Git，运行 `start_hub.bat`。如需桌面窗口，安装桌面界面依赖后运行 `start_desktop.vbs`。
2. 在电脑打开 `http://localhost:8765/admin`，选择网卡，并用一次性配对码或二维码连接手机。
3. 要接入浏览器网页，在 Chrome 或 Edge 扩展管理页开启开发者模式，加载 `browser-extension/`，再从本机管理页复制扩展凭据。桌面接管为可选功能，请先阅读相关设置。
4. 在设置中选择简体中文或 English；默认跟随系统语言。安卓端语言偏好保存在设备上。

Hook 接入见 [配置说明](docs/HOOKS_SETUP.md)，其他配置和开发说明见 `config.example.yaml` 与 `CONTRIBUTING.md`。本地配置、数据、上传文件、日志和凭据均由 Git 忽略。

## 安全与限制

配对码有效期较短且只能使用一次；远程隧道不能访问管理和 Hook 接口。请限制允许浏览的文件根目录，并在可信网络使用。局域网 HTTP 不加密传输；启用 HTTPS 远程访问前请检查网络及隧道配置。网页和桌面软件的界面可能发生变化，发送与附件结果应在目标软件中确认。自动切窗和剪贴板使用需主动开启。安卓真机和远程网络表现取决于实际环境。

## 验证

```powershell
python -m pytest -q -W error
python scripts/check_privacy.py
cd android-app
flutter analyze --no-pub
flutter test --no-pub
```

所有 JavaScript 文件应运行 `node --check`。隐私脚本只能辅助检查，不能保证发现全部敏感信息；不要提交私有数据或凭据。

## 路线图

- 合并同厂商入口，同时保留原始来源和路由。
- 适配更多网页及桌面 AI 软件。
- 支持跨 AI 任务流转。
- 探索可选的、更易使用的官方远程中转服务。

## 开源协议与商业边界

开源核心采用 [GNU Affero General Public License v3.0](LICENSE)，个人使用和学习可免费使用；分发和网络使用须遵守 AGPL 条款，具体以协议全文为准。未来可能提供独立的付费服务、托管中转或其他商业服务；本地使用不依赖这些尚未交付的服务。

## 发布自动化

检查仓库并配置 GitHub Actions 后，可推送以下标签构建 Windows 和 Android 产物：

```powershell
git tag v0.1.0
git push origin v0.1.0
```

工作流也支持手动触发。本次准备不等于已经推送仓库、标签、发布页或二进制文件。
