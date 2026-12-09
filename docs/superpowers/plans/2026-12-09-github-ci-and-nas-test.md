# GitHub CI and NAS acceptance

User explicitly requested repository creation, push, CI following fnos-pbs-client-cli, and testing on the designated NAS. Continue directly; the earlier packaging design remains in force.

- [x] Create public `Timandes/fnos-duplicity`, matching the reference repository visibility.
- [x] Create `fpk-release` environment, restricted to `main`; signing secret values cannot be exported from the reference repository.
- [ ] Add a separate signed-artifact workflow: fixed official fnpack, verified upstream inputs, tests before signing, short-lived signing files, withheld raw logs, payload verification, SHA-256, 30-day artifact and download summary.
- [ ] Push source and workflows to `main`, monitor actual CI, fix failures and repeat only affected checks.
- [ ] Check target firmware/identity with fnOS CLI and inspect existing commands.
- [ ] Transfer actual FPK to a private temporary directory and run native non-root full/incremental/encrypted/rclone backup and restore checks.
- [ ] Use the normal application center for installation/link lifecycle tests if the existing authorized interface permits. Do not use Docker-group access to bypass lack of installation privileges.
- [ ] Document actual results and remaining user-dependent signing/install steps; retain the private device name/address only in LLMKB, not public repository docs.

No changes to existing backup tasks, repositories, permissions or system package configuration. No signing key contents in code, logs or chat. rclone stays external and optional.
