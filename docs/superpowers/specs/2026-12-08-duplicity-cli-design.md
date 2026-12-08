# duplicity 命令行飞牛应用包

用户已确认直接实施：纯 CLI，rclone 不打包，也不作为强制依赖。

## 目标与约束

- 应用 ID `cn.timandes.fnos.duplicity`，显示名称 `Duplicity`，应用版本 `0.1.0`。
- 首版面向 Linux x86-64。固定 duplicity 3.2.2、CPython 3.11 和 Debian 12 运行库；包内保留上游许可证和来源清单。
- 由 `usr-local-linker.bin` 暴露原名 `duplicity`，无桌面入口、端口或后台服务。
- 离线安装；生命周期脚本不下载依赖、不执行 APT/pip、不修改 PATH 或用户配置。命令运行时只在子进程环境中配置私有运行路径。
- 私有动态加载器显式指定私有库目录，不把 LD_LIBRARY_PATH 传给外部 rclone。保留调用者的 HOME、GNUPGHOME、缓存目录选择与权限。
- rclone 后端随 duplicity 上游保留；用户选择 `rclone://` 时需要自行安装并配置 rclone。不附带二进制、不声明强制应用依赖。
- 随包提供 local、S3/boto3、SFTP/paramiko 和 HTTP/WebDAV 常用依赖；其他上游可选后端不承诺可用，明确记入 README。

## 方案取舍

用户选择包内附带运行环境，避免依赖系统 Python 或飞牛 Python 应用。另一个方案为声明外部 Python 运行时依赖，体积较小但不符合本次独立离线安装方向。

实现选择：从 Debian 官方 HTTPS 索引固定运行包版本和 SHA-256，解出私有 runtime，不执行 DEB 维护脚本；从 PyPI 固定 Linux wheel，保留其自带 librsync。所有输入先校验后解包。使用官方 fnpack 1.3.4 生成 FPK，支持显式证书签名和本地 `--nosign` 调试。当前任务不包含配置远端仓库、签名密钥、发布或在真实 NAS 安装。

## 验证

先测试校验失败、恶意归档路径/链接、已存在输出目录和 FPK 回读；再组装实际上游输入并用官方 fnpack 构建、校验包内容。Linux 集成检查覆盖命令链接、全量/增量/恢复/比较、GPG 对称加密恢复、私有 HOME 和用户权限、外部 rclone 可选性。实机安装、系统链接生命周期和签名验收单独报告，不能由本机结构检查替代。
