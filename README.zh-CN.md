<div align="center">

# 灵枢台 · AI Relay Hub

**把电脑上所有 AI 装进手机与平板的科幻指挥台**

不用切窗口、不用装远程桌面，躺着就能收到 AI 完成提醒、听有趣语音播报、直接回消息，还能顺手挑电脑里的任意文件发给 AI。

[English](README.md) · **简体中文**

![Version](https://img.shields.io/badge/version-v0.1.0--alpha-22d3ee?style=flat-square)
![License](https://img.shields.io/badge/license-AGPL--3.0-818cf8?style=flat-square)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Android%20%7C%20Chrome%20%2F%20Edge-10b981?style=flat-square)

</div>

---

## 灵枢台能帮你解决什么？

如果你电脑上同时开着 **Gemini、ChatGPT、Codex、Grok、Claude、WorkBuddy、Antigravity（反重力）、Ollama**……你一定受够了这些时刻：

- AI 在后台跑长任务，你离开工位去倒水、上厕所或者瘫在沙发上，**根本不知道它跑完没有、是不是卡在弹窗等你点“允许”**；
- 想在手机上接着聊，结果**需要发给 AI 的图片、PDF 或文档全在家里电脑硬盘里**；
- 装个远程桌面在手机上放大缩小点按钮，**字小得要命，还卡顿费电**。

**灵枢台（AI Relay Hub）** 不是笨重的远程桌面，它是你专属的**轻量化 AI 消息中枢**：

- **一个大厅管全套 AI**：不管是浏览器网页版 AI，还是电脑桌面客户端、本地模型，全部收进科幻立体文件夹，有新回复自动脉冲闪烁提醒。
- **看回复、点审批、直接回消息**：手机和平板上直接看带高亮代码框、可点击链接的清晰排版，长文默认收起配精致小箭头展开，还能开启**科幻舰桥/幽默语音播报**。
- **手机反向翻电脑文件夹并挂载**：点一下「挂载电脑文件」，像在电脑上一样用**大图、小图、瀑布流、列表**四种视图逛遍电脑文件夹，选中直接发给电脑上的 AI；也能直接传手机里的任意文件。
- **一次扫码握手，永久自动重连**：在家连 Wi-Fi 毫秒级直连；出门在外（即使手机挂着 VPN 也 0 冲突）可通过加密远程通道继续连回你的电脑。
- **100% 本地优先，隐私完全归你**：聊天记录和凭据全部存在你自己电脑本地，绝不经过第三方云端，开源代码透明可查。

---

## 界面一览

### 电脑端：科幻三栏指挥台（无黑框，缩进托盘常驻）
所有功能都是直观的滑动开关，不用懂代码、不用手改配置文件。

![电脑端科幻指挥台](docs/screenshots/pc-command-center.png)

### 平板双栏指挥台 & 手机竖屏自适应
平板自动展开为左右双栏，手机采用「大文件夹 → 树状子分组 → 紧凑对话行」三层清晰结构，告别杂乱刷屏。

<p align="center">
  <img src="docs/screenshots/tablet-split-view.png" alt="平板双栏指挥台" width="64%" />
  <img src="docs/screenshots/mobile-folders.png" alt="手机端立体文件夹层级" width="31%" />
</p>

### 清晰排版 + 四视图电脑文件选择器
支持 Markdown 粗体、可点击超链接、带一键复制的高亮代码块、长文默认折叠小箭头（`⌄` / `⌃`），以及像电脑资源管理器一样顺手的 4 视图文件挂载器。

<p align="center">
  <img src="docs/screenshots/mobile-chat-markdown.png" alt="手机端对话与长文折叠" width="46%" />
  <img src="docs/screenshots/mobile-file-picker.png" alt="手机端多视图电脑文件选择器" width="46%" />
</p>

---

## 3 分钟零基础上手指南

> 当前为 **`v0.1.0` 公开种子版**（Windows 优先，后续将逐步扩展 macOS / Linux）。

### 第 1 步：打开电脑端灵枢台
1. 前往本仓库右侧的 **[Releases 页面](https://github.com/xihaluandun/ai-relay-hub/releases)**，下载最新的 Windows 压缩包（`AI-Relay-Hub-Windows.zip`）并解压；
2. 双击启动 **灵枢台**（没有黑框命令行窗口，点关闭会自动缩进右下角系统托盘后台常驻）；
3. 首次启动如果 Windows 防火墙弹出提醒，勾选**「专用网络」**并点击**「允许访问」**。

*(如果你习惯从源码运行：克隆仓库后直接双击 `start_desktop.vbs` 或 `start_desktop.bat` 即可。)*

### 第 2 步：手机 / 平板扫码「一次握手」
1. 让手机（或平板）与电脑连在**同一个 Wi-Fi** 下；
2. 在 **[Releases 页面](https://github.com/xihaluandun/ai-relay-hub/releases)** 下载安装 **`AI-Relay-Hub-Android.apk`**（或者直接用手机浏览器扫电脑界面右侧的二维码打开网页版）；
3. 扫一下电脑右侧的配对二维码，握手成功后手机会自动记住凭据——**以后回家打开即自动连上，不用再反复扫码**。

### 第 3 步：把你的 AI 接进来（全靠点开关）
- **接管网页版 AI（Gemini / ChatGPT / Grok / Claude）**：
  1. 在电脑客户端里点击**「打开扩展文件夹」**（或从 Releases 下载 `AI-Relay-Hub-Browser-Extension.zip` 解压）；
  2. 打开 Chrome（`chrome://extensions`）或 Edge（`edge://extensions`），打开右上角**开发者模式**，点击**「加载已解压的扩展程序」**选中该文件夹；
  3. 点浏览器右上角的灵枢台扩展图标，把电脑端里的「扩展凭据」复制进去点连接——以后网页 AI 回复完手机秒弹提醒，软件更新时扩展还会自动热重载！
- **接管电脑桌面 AI（WorkBuddy / Antigravity / Codex / Cherry Studio）**：
  - 在电脑客户端左栏直接打开**「启用桌面客户端适配」**和**「允许自动切窗并发送消息」**开关；
  - 勾选预设软件，或点**「扫描当前打开的软件」**一键接管；打开**「本地历史同步」**，点一下按钮就能把 Codex、反重力等本地历史记录同步到手机。

### 第 4 步：出门在外也能连回家（选配，跟 VPN 0 冲突）
- 在电脑端左栏打开**「远程访问（HTTPS 隧道）」**开关，软件会自动准备好开源组件并生成一条专属于你这台电脑的加密远程地址，自动同步给你的手机；
- 每个人的远程地址都全球唯一，且强制校验你的专属配对 Token，电脑管理页也严格禁止远程访问，外人绝对进不来；
- 如需电脑重启也不变地址的永久固定域名，可在开关下方的折叠区选填自己的 Cloudflare 固定 Tunnel Token（详见 [Cloudflare Tunnel 官方指南](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/)）。

---

## 常见问题（FAQ）

**Q：手机扫码后打不开页面怎么办？**
- 确认手机和电脑连的是同一个 Wi-Fi，且电脑管理页右侧的「连接网卡」选的是你家的局域网 IP（不要选虚拟网卡）；
- 检查 Windows 防火墙是否放行了本程序在「专用网络」的入站连接。

**Q：我的聊天记录、电脑文件和账号信息会被上传到别人的服务器吗？**
- **绝不会。** 灵枢台是 100% 本地优先架构，历史数据库、配对 Token 和临时附件全部存在你自己的电脑硬盘里，代码完全开源透明；文件浏览器还内置了敏感目录黑名单（自动屏蔽 `.ssh`、`.env`、密钥文件等）。

**Q：手机上点选电脑文件挂载，支持哪些格式？**
- **任意格式都支持**（图片、PDF、Word/Excel、代码文件、压缩包等），同时也能从手机直接上传任意文件到电脑再转发给 AI。

---

## 后续路线图（Roadmap）

- [x] **`v0.1.0`（当前）**：双语科幻指挥台、Windows 无黑框桌面端、Android 手机/平板原生 App、网页 AI 扩展、桌面 AI 接管与本地历史同步、双轨立体文件夹、4 视图文件挂载器、语音提醒、远程隧道。
- [ ] **`v0.2.0`**：全厂商多端自动合并去重（同一家 AI 的网页版与客户端无缝合一）+ 更多国产主流 AI 适配 + 官方余额接口自动用量监测。
- [ ] **`v0.3.0`**：**跨 AI 任务自动流转与汇总**（一键把 AI A 的输出流转给 AI B 执行并合并统计结果）。
- [ ] **`v1.0.0`**：macOS / Linux 跨平台支持 + 官方免折腾永久固定远程中转服务。

---

## 开源协议

本项目采用 **[GNU AGPL-3.0](LICENSE)** 协议开源。欢迎个人免费使用、提 Issue 反馈建议，或参与新 AI 站点适配器与多语言翻译（详见 [CONTRIBUTING.md](CONTRIBUTING.md)）。
