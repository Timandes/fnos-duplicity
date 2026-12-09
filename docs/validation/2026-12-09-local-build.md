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
- 本地验收完成后已追加创建远端仓库与真实 CI，见下节；未发布 Release。
- S3/SFTP 等真实服务未联机验收；S3 自定义 CA 使用独立的 `AWS_CA_BUNDLE`。
- 默认 GPG loopback 已验证；显式 `--use-agent` 的交互 pinentry 仍可能依赖系统环境，详见 README。

## GitHub 与真实 fnOS 追加验收

用户随后要求建仓、推送并在指定设备验收。已创建公开仓库 `Timandes/fnos-duplicity`，推送源码与常规/签名两条工作流，默认分支为 `main`。`fpk-release` 环境仅允许 `main`。

初次 CI 在容器 256 MiB 临时盘处被 duplicity 的默认卷预留检查拒绝（需要约 460 MiB）。提交 `705bbd1` 将三个隔离运行步骤的上限统一改为 1 GiB，保留非 root、无网络和只读条件。[常规 CI 48295885279](https://github.com/Timandes/fnos-duplicity/actions/runs/48295885279) 全部通过，包含两个容器运行、官方 fnpack 组包及回读。

实际目标为 fnOS 1.2.0800、x86-64。以普通 UID 1000 校验并解出本记录同一个 FPK，运行更新后的 `scripts/smoke_test.sh`，原生版本、CWD 导入保护、全量/增量、删除、中文/空格文件名、符号链接、独立缓存恢复、逐文件比较、GPG 对称加密恢复与系统已有外部 rclone 后端均通过，最终退出状态为 0。测试使用临时独立 HOME、GNUPGHOME、TMPDIR 和空 RCLONE_CONFIG，没有读取真实远端配置或访问真实备份。

[签名 CI 48295885273](https://github.com/Timandes/fnos-duplicity/actions/runs/48295885273) 已通过输入和运行验证，仅因新仓库签名机密缺失而在显式检查处停止。GitHub 不能导出参考仓库已有机密；已请用户自行配置或提供本机材料路径，不索取私钥内容。

目标 SSH 账户没有执行应用安装器的权限，现有浏览器管理会话停在登录页；已请用户登录。当前未正式安装 FPK，未验证应用中心安装和系统命令链接生命周期。设备身份、私有地址和原始日志仅记录在私有知识库。

## 签名完成与安装失败的后续记录

用户更新签名机密并登录管理页后，签名构建 [48298308472](https://github.com/Timandes/fnos-duplicity/actions/runs/48298308472) 成功。包内公开证书的签发者字段为 `fnOS App Center CA`，但设备仍显示未知发布者提示。用户明确同意本次实际免责文字后，通过正常应用中心安装，失败于软件包处理阶段。

排查发现私有 runtime 有三个悬空链接；提交 `d56dd47` 补齐私有 CA 和 UTC 数据、移除可选 rmt 残链并增加完整性检查。十四项测试、独立审查及两条真实 CI 通过，但实际重试仍提示“解压app.tgz失败”。同一实际包在同一设备用 GNU tar 解压成功。

提交 `83101a2` 将全部私有链接物化为相同内容/权限的普通文件或目录，拒绝目录递归及越界。十五项测试、全树内容/权限比对、[常规 CI 48303273010](https://github.com/Timandes/fnos-duplicity/actions/runs/48303273010) 和 [签名 CI 48303272990](https://github.com/Timandes/fnos-duplicity/actions/runs/48303272990) 均通过。该签名 FPK 为 78018965 字节，SHA-256 `a85e5fdf25e4b7dbb40355395c7d15f453f01d56ac6298bb6bd2fb44441a1a92`，本机完整回读及设备传输校验通过。

零链接包仍被应用中心以同样的 `解压app.tgz失败` 拒绝，应用目录与全局命令均未创建。因此这些兼容修改不能被记为已解决安装问题。下一步需要安装器详细日志；普通账户不能读取，已请求用户仅复制相关日志到专用私有测试目录，不改系统权限或安装器。未切换未签名包或关闭设备校验。
