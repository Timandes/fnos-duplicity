# ChangeLog

## [0.1.0](https://github.com/Timandes/fnos-duplicity/releases/tag/v0.1.0) - 2026-12-09

首次正式发布，版本号为飞牛应用包版本；上游 duplicity 版本为 3.2.2。

- 为 x86-64 fnOS 提供原生 `duplicity` 命令，安装后注册 `/usr/local/bin/duplicity`，无网页界面和后台服务。
- 随包提供私有 Python 3.11、GnuPG、librsync、CA 和常用 Python 后端依赖，安装不需要 APT、pip 或联网下载。
- 支持全量与增量备份、恢复、数据校验及 GPG 加密；rclone 保持外部可选工具，不打包、不设为强制依赖。
- 包含开发期安装兼容修复：移除带冒号的可选 Perl 手册，保留版权声明，补齐 CA/UTC 数据并校验链接和归档路径。
- 增加 Release 自动校验、官方 fnpack 签名、FPK 回读及签名包/SHA-256 附件上传。

发布前核心运行和正常安装已在 fnOS 1.2.0800、x86-64 上使用开发编号 0.1.1 验收；本次将正式包版本统一为 0.1.0，保留上述全部兼容修复。真实云端服务、应用升级/卸载和长期负载未作为本次验收结论。
