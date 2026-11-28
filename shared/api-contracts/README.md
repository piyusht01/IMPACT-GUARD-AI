# ImpactGuard AI Shared API Contracts

This directory holds the canonical TypeScript API contract definitions (`contracts.ts`) shared across:
- `backend/` (FastAPI Pydantic schemas in `backend/app/schemas/`)
- `frontend/` (React TypeScript API client in `frontend/src/services/api.ts`)
- `vscode-extension/` (VS Code extension client in `vscode-extension/src/apiClient.ts`)

Any schema change in `backend/app/schemas/` must keep `contracts.ts` and all consumers synchronized.
