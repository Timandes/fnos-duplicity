# GitHub CI and NAS acceptance

User explicitly requested repository creation, push, CI following fnos-pbs-client-cli, and testing on the designated NAS. Continue directly; the earlier packaging design remains in force.

- [x] Create public `Timandes/fnos-duplicity`, matching the reference repository visibility.
- [x] Create `fpk-release` environment, restricted to `main`; signing secret values cannot be exported from the reference repository.
- [x] Add a separate signed-artifact workflow: fixed official fnpack, verified upstream inputs, tests before signing, short-lived signing files, withheld raw logs, payload verification, SHA-256, 30-day artifact and download summary.
- [x] Push source and workflows to `main`, monitor actual CI, fix failures and repeat only affected checks. Run 48295885279 passed; initial 256 MiB tmpfs was insufficient for default volumes and corrected to 1 GiB.
- [x] Check target firmware/identity with fnOS CLI and inspect existing commands.
- [x] Transfer actual FPK to a private temporary directory and run native non-root full/incremental/encrypted/rclone backup and restore checks.
- [ ] Use the normal application center for installation/link lifecycle tests if the existing authorized interface permits. Do not use Docker-group access to bypass lack of installation privileges.
- [x] Document actual results and remaining user-dependent signing/install steps; retain the private device name/address only in LLMKB, not public repository docs. Signing run 48295885273 reached the explicit missing-secret guard after passing runtime validation; browser login and normal installation permission remain user-dependent.

No changes to existing backup tasks, repositories, permissions or system package configuration. No signing key contents in code, logs or chat. rclone stays external and optional.

## Installation compatibility follow-up

- Native fnpack signing succeeded after the user corrected Base64 inputs. User explicitly accepted the observed Duplicity warning. First normal installation failed before application creation.
- Fixed three dangling Debian-generated links and added regression coverage; both native CI jobs passed, but the next actual installer returned `解压app.tgz失败`. The same archive extracts successfully with GNU tar on the same device.
- Materialize all private runtime symlinks into equivalent regular files/directories, preserving file content and permissions; reject external targets and recursive directories. Fifteen tests and independent complete-tree comparison pass. Next native installation is the acceptance gate, not assumed complete.
