# Duplicity CLI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Build an offline native x86-64 duplicity FPK with optional external rclone.

**Architecture:** Hash-locked Debian runtime packages and a PyPI wheel are extracted into a private runtime. Shell launchers use the bundled ELF loader without exporting library paths. Official fnpack assembles the application; Python verifies the resulting archive.

**Tech Stack:** Python standard library, POSIX shell, Debian 12 amd64 runtime, duplicity 3.2.2 cp311 wheel, fnpack 1.3.4.

**Spec:** `docs/superpowers/specs/2026-12-08-duplicity-cli-design.md`

## Global Constraints

- App `cn.timandes.fnos.duplicity`, version `0.1.0`, x86-64 CLI only.
- rclone is neither bundled nor a mandatory application dependency.
- No host package installation, maintainer-script execution, global PATH editing or daemon.
- Every downloaded payload is SHA-256 checked before extraction.
- No publish, NAS installation, signing key configuration or remote repository creation.

## Review Focus

- Absolute paths, traversal, hard links and symlink ancestors must not escape extraction roots.
- Package hashes must be checked before writing staging files.
- Spaces and system command symlinks must not break launcher paths or arguments.
- External backend commands must not inherit private shared-library search paths.
- FPK verification must reject missing/changed payload and incorrect resource declarations.

### Task 1: Verified offline staging

**Files:** `scripts/build_cli.py`, `tests/test_build_cli.py`, `upstream/runtime-amd64.lock.json`, `packages/cli/`.

**Interfaces:** `stage(lock_path: Path, inputs: Path, destination: Path) -> Path`; `verify_fpk(fpk: Path, stage: Path, signed: bool = False) -> None`.

- [x] Write failing archive/hash/overwrite/FPK tests and run unittest discovery.
- [x] Implement hash validation, safe DEB/tar/wheel extraction, relative runtime symlinks and provenance manifest.
- [x] Add CLI package metadata, lifecycle scripts, command wrappers and generated simple icons.
- [x] Run unit tests and stage actual pinned inputs; preserve upstream notices and corresponding source references.

### Task 2: Native FPK and runtime verification

**Files:** `scripts/smoke_test.py`, `scripts/build_cli.py`, `tests/test_build_cli.py`.

**Interfaces:** `python3 -m scripts.build_cli fetch|stage|pack|verify`; `python3 scripts/smoke_test.py STAGE/app/bin/duplicity`.

- [x] Add failing tests for malformed FPK, symlinked command invocation, argument forwarding and output exit status.
- [x] Implement official fnpack invocation with explicit signing mode, output existence check, full payload hash comparison and SHA-256 sidecar.
- [x] Add Linux smoke tests for version, full/incremental backup, deletion, Unicode names, restore, verify, encryption and optional rclone.
- [x] Build a real local debug FPK and verify its nested app archive.

### Task 3: CI and handoff

**Files:** `.github/workflows/cli-fpk.yml`, `README.md`, `LICENSE`, `.gitignore`.

**Interfaces:** CI consumes the lock and command line interfaces from tasks 1–2.

- [x] Add CI for unit tests, verified downloads, Linux smoke tests, official fnpack build and artifact verification.
- [x] Document installation, optional backends, private runtime, cache/key management, build/signing commands and validation limits.
- [x] Run full available checks and final review; record actual results and remaining environment limitations.

User authorized direct implementation; no additional plan approval is required. This empty directory is the working repository, initialized on `feature/duplicity-cli`; no worktree is needed.
