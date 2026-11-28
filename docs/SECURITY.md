# ImpactGuard AI — Security Model

## Workspace & Path Boundaries
- All registered workspace paths are canonicalized (`Path.resolve(strict=True)`) and blocked from OS/system roots (`C:\Windows`, `/etc`, `/usr`, drive roots).
- All patch and file read paths pass `validate_relative_patch_path`, rejecting `..` traversal, absolute paths, and symlink escapes.
- ZIP uploads enforce size limits (25 MB compressed / 50 MB uncompressed) and reject Zip-Slip (`..`, absolute paths).

## Secret & Sensitive File Exclusions
- Excluded by default in both backend scanner and VS Code extension:
  - Directories: `.git`, `node_modules`, `dist`, `build`, `out`, `.venv`, `venv`, `__pycache__`, `.pytest_cache`
  - Files: `.env`, `.env.*`, `secrets.json`, `credentials.json`, `id_rsa`, `id_ed25519`
  - Extensions: `.pem`, `.key`, `.p12`, `.pfx`, `.pyc`, binaries, media, `.sqlite`, `.db`
- Log and stack-trace outputs pass `redact_secrets()` before storage or UI display.
- `IMPACTGUARD_LLM_API_KEY` is read strictly on the backend and stripped from all verification subprocess environments.

## Isolated Repair & Repository Safety
- Original project working trees are never modified during repair preparation or verification.
- Git repositories use detached `git worktree` checkouts; non-Git directories use sanitized isolated copies.
- Verification subprocesses use `shell=False`, allowlisted executables only, bounded timeouts, and stripped secret environment variables.
- Automatic `git push` and automatic merge into `main`/`master`/`production` are blocked by policy.
