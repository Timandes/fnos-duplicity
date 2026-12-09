# Duplicity（飞牛 fnOS 命令行包）

面向 x86-64 飞牛 fnOS 的第三方原生 FPK，提供 `duplicity` 命令，无网页界面和后台服务。正式应用版本为 **0.1.0**，打包的上游版本为 **duplicity 3.2.2**。

效仿 [fnos-pbs-client-cli](https://github.com/Timandes/fnos-pbs-client-cli) 的 CLI 应用结构。duplicity 需要 Python 与本地库，因此本包将 CPython 3.11、GnuPG、运行库和常用后端的 Python 依赖放入应用私有目录。安装无需联网，不执行 APT、pip 或 DEB 维护脚本，不更改系统 Python、用户配置或系统 PATH。

## 安装与使用

在飞牛应用中心选择「手动安装」，导入签名后的 `cn.timandes.fnos.duplicity.fpk`。官方 `fnpack --nosign` 生成的包仅用于本地调试，不用于发布或分发。

系统通过 `usr-local-linker.bin` 注册 `/usr/local/bin/duplicity`：

```sh
duplicity --version
duplicity --help
```

也可以使用绝对路径：

```sh
/var/apps/cn.timandes.fnos.duplicity/target/bin/duplicity --version
```

命令以当前调用者身份运行，文件访问权限由该账户决定；安装应用不会自动授予读取所有共享目录的权限。任务调度、缓存目录和 GPG 密钥由使用者管理。默认缓存遵循 duplicity 原有规则，可用 `--archive-dir` 指定；包不会代替用户配置备份任务。

已验证的加密方式是 duplicity 默认的口令收集与 GPG loopback。显式使用 `--use-agent` 且需要交互口令时，仍可能依赖用户已有 agent 或系统 pinentry；本包尚未为随包 pinentry-curses 提供私有加载入口。

以下示例把测试目录备份到本地目录，然后恢复到一个不存在的目录。`--no-encryption` 表示明确不加密；省略该选项时遵循 duplicity 的 GPG 加密行为。

```sh
duplicity full --no-encryption /path/to/test-source file:///path/to/test-backups
duplicity incremental --no-encryption /path/to/test-source file:///path/to/test-backups
duplicity restore --no-encryption file:///path/to/test-backups /path/to/new-restore-directory
duplicity verify --compare-data --no-encryption file:///path/to/test-backups /path/to/test-source
```

### 可选的 rclone 后端

**FPK 不包含 rclone，manifest 也不声明 rclone 为强制依赖。** 使用 `file://` 等其他后端不需要 rclone。选择 `rclone://` 时，duplicity 调用当前进程 PATH 中的外部 `rclone`，并使用该用户的 rclone 配置。

用户另行安装、配置 rclone 后，例如：

```sh
rclone config
rclone lsf myremote:/backups
duplicity /path/to/source rclone://myremote:/backups
```

如需其他配置文件，可以设置 `RCLONE_CONFIG=/path/to/rclone.conf`。没有安装 rclone 时，仅使用该后端的命令会失败并提示安装；duplicity 本体仍可使用。

### 其他后端

私有运行环境附带 boto3（S3）、paramiko（SFTP）以及 requests/requests-oauthlib（HTTP/WebDAV 等）的依赖。本地文件后端和外部 rclone 后端有集成测试。S3、SFTP 和真实云端服务尚未进行联机验收。

并非所有上游可选后端都已附带依赖，例如 Azure、Dropbox、Google Drive、B2、OpenStack Swift、FTP/lftp 等不在本包承诺支持的范围内。不要向系统 Python 安装依赖来修复本包：它使用独立运行环境。完整用法参见 [duplicity 3.2.2 手册](https://duplicity.gitlab.io/stable/duplicity.1.html)。

## 构建

构建脚本只使用 Python 标准库，兼容 Python 3.9 及以上版本。正式包使用 Linux CI 构建和验收；macOS 可作本地调试，但默认文件系统可能合并 Debian 中大小写不同的目录。安装内容逐项比对应使用原始签名 tar 路径。打包工具使用[飞牛官方 fnpack 1.3.4](https://developer.fnnas.com/docs/cli/fnpack/)。

```sh
# 联网准备固定版本的原始输入，所有文件均校验 SHA-256。
python3 -m scripts.build_cli fetch --inputs inputs

# 此后可离线组装；输出目录必须尚不存在。
python3 -m scripts.build_cli stage --inputs inputs --destination dist/cli-stage

# 用明确指定的官方 fnpack 生成本地调试包。
python3 -m scripts.build_cli pack \
  --stage dist/cli-stage --output dist/debug \
  --fnpack /absolute/path/to/fnpack --nosign

python3 -m scripts.build_cli verify \
  --fpk dist/debug/cn.timandes.fnos.duplicity.fpk --stage dist/cli-stage
```

`upstream/runtime-amd64.lock.json` 记录 Debian 12 官方主仓库/安全更新、PyPI wheel 的准确版本、URL、SHA-256、大小和源码参考。Debian 包索引通过官方 HTTPS 获取，记录了索引的 SHA-256；本项目当前不执行 Debian 索引的 OpenPGP 验签，不把这些哈希描述为签名验证。下载失败或哈希不符即停止，不回退到其他版本或来源。锁定材料被上游移除时需要维护者显式更新锁文件。

`upstream/fnpack.lock.json` 固定 macOS arm64、Linux amd64 官方工具。下载后应先核对其中的 SHA-256，再赋予执行权限。CI 自动执行这一过程；本机可按所在平台的锁文件记录下载。

离线组装只解出 DEB 的数据归档，不执行其控制脚本。绝对符号链接会改成指向私有运行环境的相对链接。程序通过包内 ELF 加载器及 `--library-path` 加载其依赖，不向外部 rclone 等命令传递私有 `LD_LIBRARY_PATH`。Python 禁用当前目录模块搜索和用户 site-packages。`HOME`、`GNUPGHOME` 保持调用者设置；Python SSL/requests 默认使用随包 CA，可用 `SSL_CERT_FILE`/`REQUESTS_CA_BUNDLE` 指定。S3/botocore 有独立的 CA 选择机制，需要自定义时使用 `AWS_CA_BUNDLE`。

组装时还会生成私有 CA 汇总文件和 zoneinfo 所需的 UTC 数据文件，移除未使用的远程磁带辅助链接，并拒绝其他悬空或越界链接。运行环境不包含 Debian 的 `usr/share/man`，其中 Perl 文件名的 `::` 会被 fnOS 解包器拒绝；版权与许可证记录仍完整保留在 `usr/share/doc/`。组装和 FPK 回读都会拒绝包含冒号的其他路径，不运行上游维护脚本。

### 签名

取得飞牛官方开发者证书及匹配私钥后，在本机通过明确路径签名：

```sh
python3 -m scripts.build_cli pack \
  --stage dist/cli-stage --output dist/signed \
  --fnpack /absolute/path/to/fnpack \
  --key /private/path/developer.key --cert /private/path/developer.crt
```

成功后得到 `.fpk` 和 `.fpk.sha256`。脚本回读包内文件、权限、链接、配置及 manifest 校验值；签名模式还检查官方签名记录存在。此结构检查不替代密码学验签和 fnOS 的安装校验。

### GitHub Actions 下载签名包

向 `main` 推送或在 Actions 中手动运行 [Build signed FPK](https://github.com/Timandes/fnos-duplicity/actions/workflows/sign-fpk.yml) 后，工作流先验证运行环境，再签名、回读 FPK 并上传 `cn.timandes.fnos.duplicity-signed-运行编号-尝试次数`。Summary 中提供下载链接，Artifact 保留 30 天。

签名使用 `fpk-release` 环境中的 `FNPACK_CERT_B64` 和 `FNPACK_KEY_B64`，分别保存官方证书及匹配私钥的完整 Base64 文件内容。该环境允许 `main` 分支和 `v*` 标签。新仓库需要单独配置：GitHub 不允许从参考仓库导出已有机密。不要在聊天、代码或日志中粘贴私钥。签名输入和原始签名日志仅保存在短期临时目录，结束后清理，不上传。

常规 `CLI FPK` 工作流的 verify 阶段运行单元测试、两个隔离 Linux 容器中的备份恢复和未签名组包检查，不使用签名机密，也不上传未签名包。独立的 `Build signed FPK` 继续提供安装测试用 Artifact。

### 正式发布

从最新 `origin/main` 创建 `release/vx.y`，更新 `packages/cli/manifest`、README、`CHANGELOG.md` 和 `docs/release/` 中的提交资料。发布分支 CI 通过后合并到 `main`，在通过检查的提交创建并推送附注 tag（例如 `v0.1.0`），再基于该 tag 创建正式 GitHub Release。

`CLI FPK` 接收 `release: published` 事件，先严格核对 tag 为 `v` 加 manifest 的稳定版本，再执行完整 verify。publish 依赖 verify 成功，固定检出同一事件提交，通过官方 fnpack 签名并回读，然后校验 SHA-256、上传 `.fpk` 与 `.fpk.sha256` 到已有 Release。仅 publish 拥有 `contents: write`；上传不覆盖已有附件。创建 Release 后需等待该工作流通过、附件出现，才能使用下载链接。

飞牛“创建应用”填写：注册包名 **`cn.timandes.fnos.duplicity`**，应用名称 **`Duplicity`**。完整发布资料见 [0.1.0 提交说明](docs/release/0.1.0.md)，正式下载见 [v0.1.0 Release](https://github.com/Timandes/fnos-duplicity/releases/tag/v0.1.0)。

## 验证与当前状态

```sh
python3 -m unittest discover -s tests -v
# Linux 上运行实际应用的备份恢复检查，全部数据位于新建临时目录。
sh scripts/smoke_test.sh "$PWD/dist/cli-stage/app/bin/duplicity"
```

- 官方 macOS arm64 fnpack 1.3.4 已构建 x86-64 本地调试 FPK，并回读校验应用内容与元数据。
- 已在本机临时 ARM64 Linux VM 中通过 Rosetta 执行实际 x86-64 包内容。VM 无网络、项目只读，以 UID 1000 运行；环境没有系统 Python 或 GnuPG。已通过版本、全量/增量、删除同步、中文文件名、符号链接、独立缓存恢复、逐文件比较和 GPG 对称加密恢复检查。
- 首轮运行未安装 rclone，duplicity 本体正常；选用 rclone 后端得到安装提示。
- 第二轮仅在临时 VM 中另行安装官方 rclone 1.68.2 ARM64 测试工具；通过 `rclone://` 的备份和恢复，FPK 的内容与依赖声明均不包含 rclone。
- `.github/workflows/cli-fpk.yml` 包含 Linux amd64 单元测试、锁定下载、两个只读/无网络/非 root 容器中的运行检查，以及官方 fnpack 构建回读。第二个容器单独安装测试用 rclone，它不进入 FPK。工作流不上传未签名包。[首次完整通过的 GitHub Actions](https://github.com/Timandes/fnos-duplicity/actions/runs/48295885279) 已验证这些步骤；容器临时盘上限为 1 GiB，满足 duplicity 默认卷大小的预留检查。
- 已在真实 fnOS 1.2.0800、x86-64 设备，以 UID 1000 对原始 FPK 解出的程序完成全量、增量、删除、中文/空格文件名、符号链接、独立缓存恢复、逐文件验证、GPG 对称加密恢复及现有外部 rclone 的备份恢复。测试使用独立临时目录与空 rclone 配置，没有修改真实备份或系统包。
- `0.1.1` 的 [签名工作流](https://github.com/Timandes/fnos-duplicity/actions/runs/48324209769) 已成功，包含离线运行、签名、回读校验和 Artifact 上传；[对应常规 CI](https://github.com/Timandes/fnos-duplicity/actions/runs/48324209765) 同样通过，单元测试共 16 项。
- **真实 fnOS 安装与核心验收已通过。** fnOS 1.2.0800、x86-64 的应用中心已安装 `0.1.1`，系统建立 `duplicity` 命令链接。普通 UID 1000 通过安装后的全局命令完成全量/增量、删除同步、中文/空格文件名、符号链接、独立缓存恢复、数据比较、GPG 对称加密恢复及外部 rclone 本地后端验收。已安装的 7,658 个文件与链接按原始签名 tar 逐项比对，差异为 0。
- 该固件手动安装仍显示“未知发布者”提示；本次经过用户明确同意完成安装。未进行应用商店上架、真实云端服务、升级/卸载或长期负载验收。
- `0.1.0` 安装失败的详细日志指出 Perl 手册文件名含 `::`，被解包器路径校验拒绝；失败的同版本缓存还保留了旧链接。`0.1.1` 移除可选手册、保留有效链接与版权记录，并使用新版本缓存目录，安装通过。无需修改设备安装器、权限或校验设置。

## 许可证与来源

本仓库自行编写的打包脚本、测试和文档采用 [MIT License](LICENSE)。duplicity 及其自带 librsync、Python、GnuPG 和其他组件保持各自上游许可证，详见 FPK 中 `third-party/`、`licenses/`、`runtime/usr/share/doc/` 以及 Python wheel 的 `.dist-info/licenses/`。

FPK 的 `third-party/upstream.json` 保留完整锁定清单、源代码链接和版本记录。仓库没有修改 duplicity 源码。公开分发二进制包前，需要为实际打包的各组件准备符合其许可证要求的对应源码和构建材料。正式签名附件由 Release 工作流生成，本机 `--nosign` 输出仅用于调试。
