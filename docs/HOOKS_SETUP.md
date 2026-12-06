# Hook 接入说明

本项目不会修改任何应用配置。以下为配置形状示例，先备份现有配置并核对所安装版本的官方文档和信任机制，再由用户手动合并；不要覆盖已有 hooks。设置当前进程环境变量 `AI_RELAY_HOOK_SECRET` 为管理页复制的 Hook 凭据，可选 `AI_RELAY_PORT`，不要写进仓库或配置模板。`<PYTHON>` 和 `<RELAY_HOOK>` 须由用户替换为当前机器上的可执行文件和本项目脚本位置，并正确转义。

## Codex

在用户级 hooks 配置中合并，例如：

```json
{"hooks":{"SessionStart":[{"hooks":[{"type":"command","command":"<PYTHON> <RELAY_HOOK> --agent codex --mode notify","timeout":3}]}],"PermissionRequest":[{"hooks":[{"type":"command","command":"<PYTHON> <RELAY_HOOK> --agent codex --mode approval","timeout":130}]}]}}
```

按所装版本文档启用和信任 hooks；`config.toml` 的 hooks 开关可能随版本变化，不应盲目覆盖配置。服务不可用时 PermissionRequest 返回空结果，让客户端沿用本地审批；PreToolUse 的问询模式不受当前 Codex 支持，不建议用其绕过审批。参见 [Codex Hooks](https://learn.chatgpt.com/docs/hooks)。

## Antigravity

在工作区 `.agents/hooks.json` 或用户级配置中合并：

```json
{"hooks":{"SessionStart":[{"hooks":[{"type":"command","command":"<PYTHON> <RELAY_HOOK> --agent antigravity --mode notify","timeout":3}]}],"PreToolUse":[{"hooks":[{"type":"command","command":"<PYTHON> <RELAY_HOOK> --agent antigravity --mode approval","timeout":130}]}]}}
```

此模板针对官方文档所列 App/CLI 的事件形状，旧版 IDE 兼容性未经验证。离线审批返回 `ask`，在线拒绝返回 `deny`，手机同意映射为 `auto_approve`。参见 [Antigravity Hooks](https://antigravity.google/docs/hooks/)。先用无风险操作验证，确保本地审批仍可用。Hook 请求与命令预览可能包含敏感内容，仅在可信网络使用。
