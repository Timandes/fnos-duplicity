# 本地构建验收记录

时间：2026-12-08 至 2026-12-09（Asia/Shanghai）。

## 产物

- 应用：`cn.timandes.fnos.duplicity`，应用版本 `0.1.0`，duplicity `3.2.2`，Linux x86-64。
- 本地文件：`dist/local-debug/cn.timandes.fnos.duplicity.fpk`。
- SHA-256：`c75c00847967363301938bddaa0627aa7a2bdffc2c4776de9e86295418aac211`。
- 使用锁定的飞牛官方 fnpack 1.3.4 macOS arm64，以 `--nosign` 生成；仅限本地调试。
- 校验侧文件位于相同目录。已从该目录执行 `shasum -a 256 -c cn.timandes.fnos.duplicity.fpk.sha256`，结果 `OK`。

## 已执行的验证

- `python3 -m unittest discover -s tests -v`：12 项通过。
- 所有生命周期脚本、命令启动器及 `scripts/smoke_test.sh` 通过 `sh -n`。
- 官方 fnpack 生成产物后，`scripts.build_cli.verify_fpk` 比较完整应用文件哈希、权限、符号链接、内外两份配置、生命周期脚本、manifest 与 `app.tgz` 校验值，通过。
- 锁定输入共 89 项，全部验证 SHA-256 后解包。没有 rclone 输入，也没有 `install_dep_apps` 声明。
- librsync 2.3.4 的上游许可证单独保留在 `licenses/librsync-COPYING`，其哈希与来源记录一致。

## Linux 运行检查

本机使用临时 Apple Virtualization Linux VM，无网络，只读挂载项目。内核来自官方 Alpine ARM64 netboot（6.12.115-0-virt），通过 Rosetta 运行包内 x86-64 ELF，以 UID 1000 执行。VM 没有系统 Python 和 GnuPG；它们均来自被验收的应用私有 runtime。测试数据和密钥目录只在 VM 的 `/tmp` 中创建，VM 完成后关机。

使用项目自带 `scripts/smoke_test.sh`，验证了：

1. `--version`；从含有恶意同名 `duplicity.py` 的目录启动时，仍运行包内模块。
2. 本地全量与增量备份，包括修改、删除、新增、中文及空格文件名和符号链接。
3. 使用独立缓存从远端清单恢复，并比较文件内容、删除状态和链接目标。
4. `verify --compare-data`，结果为 0 个差异。
5. GnuPG 对称加密全量备份及独立缓存解密恢复。
6. 未安装 rclone 时上述功能正常，选用该后端时提示 `rclone not found: please install rclone`。
7. 仅向临时 VM 单独加入官方 rclone 1.68.2 ARM64 二进制，校验官方 SHA-256 后，通过环境变量配置 local remote，完成 `rclone://` 备份与恢复。rclone 不进入 FPK。

最后两轮分别带有和不带有外部 rclone，均输出：

```text
PASS: version, full, incremental, deletion, Unicode, symlink, restore, verify, encryption, optional rclone
FNOS_DUPLICITY_SMOKE_EXIT=0
```

审查发现 Python `-s -m` 会搜索当前目录。真实 Linux runtime 的新增回归测试先输出 `untrusted CWD module was executed` 并失败；启动器增加 Python 3.11 的 `-P` 后，单元测试和完整 Linux 运行检查均通过。

## 范围与限制

- 这是 Linux VM 及本机打包验证，不是真实 fnOS 安装、升级、卸载或系统命令链接生命周期验收。
- 尚未使用开发者证书签名；签名记录检查不等于密码学验签。
- GitHub Actions 已提供但未运行；未创建远端仓库或发布。
- S3/SFTP 等真实服务未联机验收；S3 自定义 CA 使用独立的 `AWS_CA_BUNDLE`。
- 默认 GPG loopback 已验证；显式 `--use-agent` 的交互 pinentry 仍可能依赖系统环境，详见 README。
