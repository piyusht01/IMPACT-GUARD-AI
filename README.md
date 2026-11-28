# ImpactGuard AI — Before It Breaks

**Understand every change. Predict every risk. Verify every repair.**

Full-stack engineering intelligence, pre-change impact analysis, continuous runtime monitoring, isolated automated repair, verification, and human approval platform.

## Project Structure
- `frontend/` — React + Vite + TypeScript + Tailwind CSS + React Flow + Three.js
- `backend/` — FastAPI + Pydantic + SQLAlchemy + SQLite + NetworkX + Pytest
- `vscode-extension/` — TypeScript VS Code extension with workspace permissions & exclusions
- `shared/api-contracts/` — Canonical TypeScript API contracts
- `demo-project/` — Runnable PulseLedger full-stack demo repository (with Git history & pytest suite)
- `docs/` — Architecture, Security, API, and Judge Demo Guide

## Quick Start (Windows PowerShell)

### 1. Backend
```powershell
cd backend
..\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
Or run `./start-backend.ps1` from the repository root.

### 2. Frontend
```powershell
npm --prefix frontend run dev
```
Or run `./start-frontend.ps1` from the repository root.

### 3. VS Code Extension
```powershell
npm --prefix vscode-extension run compile
npm --prefix vscode-extension test
```
Open `vscode-extension/` in VS Code and press **F5** to launch the Extension Development Host.

## Documentation
- [Architecture](docs/ARCHITECTURE.md)
- [Security Policy](docs/SECURITY.md)
- [API Reference](docs/API.md)
- [Judge Demo Guide](docs/DEMO_GUIDE.md)
- [VS Code Extension README](vscode-extension/README.md)
