# Contributing

请先阅读项目说明，在隔离环境中运行测试，并避免提交本地配置、聊天、凭据、数据库、日志或生成物。平台接入应通过适配器与核心事件协议交互；危险操作必须由用户确认。

提交前执行 `python -m pytest -q -W error`、全部 JavaScript 的 `node --check`、`python scripts/check_privacy.py`。安卓工程使用 Flutter 3.38 和 Java 17，运行 `flutter pub get`、`flutter analyze`、`flutter test`；涉及 Android 原生能力的改动应补充真机验证。
