# ImpactGuard AI — Architecture

## Overview
ImpactGuard AI implements two tightly coupled engineering intelligence pipelines in a lightweight local monorepo:

1. **System A — Pre-Change Intelligence**:
   - **Scanner (`backend/app/analyzers/scanner.py`)**: Walks authorized workspace directories with security exclusions (`.env*`, `.git`, `node_modules`, `dist`, `build`, `.venv`, keys/binaries), computes SHA-256 snapshot hashes, and invokes:
     - `python_analyzer.py` (Python built-in `ast` module)
     - `js_ts_analyzer.py` + `ts_ast_parser.mjs` (TypeScript Compiler API AST with deterministic fallback)
   - **Dependency Engine (`backend/app/dependency_engine/graph.py`)**: Uses NetworkX `DiGraph` with convention `A -> B` ("A depends on B"). Traverses reverse predecessors (`graph.predecessors`) with cycle-safe `visited` tracking. Classifies every edge strictly as `CONFIRMED`, `INFERRED`, or `UNKNOWN`.
   - **Change Impact Engine (`backend/app/impact_engine/analyzer.py`)**: Evaluates 8 change categories, computes direct/indirect depth, dependency paths, exact source line ranges, test recommendations, and static-analysis limitations without fabricating probability percentages.

2. **System B — Continuous Bug Intelligence & Verified Repair**:
   - **Monitoring & Bug Detector (`backend/app/bug_detector/detector.py`)**: Ingests real runtime error events (`POST /api/monitoring/events`), parses Python/JS stack traces, maps frames to project-relative files & scanned AST components, and captures source excerpts.
   - **Isolated Repair Engine (`backend/app/repair_engine/workspace.py` & `proposer.py`)**: Creates an isolated `git worktree` (or `ISOLATED_COPY` fallback for non-Git repos) inside `backend/data/repair_workspaces/`, proposes fixes via deterministic AST-validated rules (or optional env-configured LLM), and applies patches exclusively inside the isolated workspace.
   - **Verification Engine (`backend/app/verification/runner.py`)**: Runs allowlisted commands (`pytest`, `npm`, `tsc`) with timeouts and sanitized environments inside the isolated workspace, recording honest `PASSED` / `FAILED` / `PARTIALLY_VERIFIED` / `NOT_RUN` results.
   - **Human Approval (`backend/app/services/approval_service.py`)**: Requires explicit confirmation, blocks direct commits to `main`/`master`/`production`, supports safe local repair-branch commits or rejection (discarding the worktree), and logs every action to `audit_events`.
