# PulseLedger Demo Application (for ImpactGuard AI)

A small real full-stack application demonstrating:
1. **Cross-stack dependency chain**:
   `frontend/src/components/UserDashboard.tsx` -> `frontend/src/api/usersApi.ts` -> `backend/routes/users.py` -> `backend/services/user_service.py` -> `backend/db/user_repository.py`
2. **Pre-Change Breaking Contract Scenario**:
   Renaming `display_name` to `full_name` in `backend/services/user_service.py` or `backend/routes/users.py` (`API_CONTRACT_CHANGE`) propagates through `usersApi.ts` to `UserDashboard.tsx`.
3. **Runtime Error & Verified Repair Scenario**:
   Calling `fetch_user_profile(3)` (a trial user with `order_count = 0`) triggers a real `ZeroDivisionError` in `backend/services/user_service.py:calculate_average_order_value`.
   Triggering `/api/demo/trigger-error` sends a real monitoring event to ImpactGuard AI, which investigates, creates an isolated Git worktree repair, runs `pytest`, and displays the side-by-side diff for human approval.
