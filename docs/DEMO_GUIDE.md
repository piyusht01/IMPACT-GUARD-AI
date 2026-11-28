# ImpactGuard AI — Step-by-Step Judge Demonstration Guide

Follow this 5-minute walkthrough to demonstrate the complete **Before It Breaks** lifecycle using the bundled **PulseLedger** demo project (`demo-project/`).

## Prerequisites
1. Backend running on `http://127.0.0.1:8000` (`./start-backend.ps1`)
2. Frontend running on `http://localhost:5173` (`./start-frontend.ps1`)

## Part 1: Pre-Change Intelligence (System A)
1. Open `http://localhost:5173` and click **CONNECT VS CODE** (or navigate to **Connect Project**).
2. Click **Connect & Scan Demo Project** (registers `demo-project/`).
3. Observe scan stats: Python (`backend/...`) and TypeScript/TSX (`frontend/...`) files scanned, `.git` safely excluded.
4. Open **Dependency Map**:
   - Inspect the cross-stack chain: `UserDashboard.tsx` → `usersApi.ts` → `get_users` / `get_user_loyalty` (`routes/users.py`) → `user_service.py` → `user_repository.py`.
   - Note solid blue `CONFIRMED` edges vs dashed amber `INFERRED` API calls.
5. Open **Change Impact**:
   - Select `backend/services/user_service.py`, category `API_CONTRACT_CHANGE`, description: *"Rename display_name to full_name"*.
   - Click **Run Impact** and inspect how ImpactGuard traces through `routes/users.py` → `usersApi.ts` → `UserDashboard.tsx` with exact line numbers, severity vs confidence separation, and recommended pytest checks.

## Part 2: Continuous Monitoring & Verified Repair (System B)
1. Open **Live Monitoring** and copy the shown command with your project's real ID:
   ```powershell
   backend\.venv\Scripts\python.exe demo-project\trigger_runtime_error.py --project-id <PROJECT_ID>
   ```
2. Watch the real `ZeroDivisionError` event appear in **Live Monitoring** (`backend/services/user_service.py:11`).
3. Click **Investigate & Propose Repair**.
4. In **Repair Centre**:
   - **Left Panel**: Real `ZeroDivisionError` stack trace and unguarded division source code.
   - **Right Panel**: Deterministic zero-denominator guard diff created inside an isolated `GIT_WORKTREE` (`backend/data/repair_workspaces/...`).
   - **Bottom Panel**: Real `pytest` verification run (`3 passed`, `0 failed`).
5. Confirm `git -C demo-project status` shows the original repository is completely untouched.
6. Test **Reject Repair** or click **Approve Repair** → confirm target repair branch `impactguard/repair-...` in the confirmation modal, then inspect **Approval Centre** and **Change History** for the audit trail.
