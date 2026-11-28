# ImpactGuard AI — REST API Reference

Interactive OpenAPI documentation is served automatically by FastAPI at:
- Swagger UI: `http://127.0.0.1:8000/docs`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`

## Core Endpoints
- `GET /api/health` — Backend health, DB connectivity, and LLM configuration status.
- `GET /api/dashboard?project_id=...` — Real database-derived metrics and recent activity.
- `POST /api/projects` — Register a local workspace or VS Code folder.
- `POST /api/projects/connect-github` — Shallow-clone a public `https://github.com/...` repository.
- `POST /api/projects/upload-zip` — Safely extract and register a `.zip` project archive.
- `POST /api/projects/{project_id}/scan` — Run AST + dependency scan and persist snapshot.
- `GET /api/projects/{project_id}/graph` — Return NetworkX dependency graph, cycles, and stats.
- `POST /api/impact/analyze` — Run pre-change impact analysis and return report + subgraph.
- `POST /api/monitoring/events` — Ingest a real runtime error event with stack trace.
- `POST /api/monitoring/events/{event_id}/investigate-repair` — Create isolated repair workspace, propose patch, and verify.
- `POST /api/repairs/{repair_id}/verify` — Re-run verification checks inside isolated workspace.
- `POST /api/repairs/{repair_id}/decision` — Reject repair or approve with explicit human confirmation.
- `GET /api/approvals` & `GET /api/audit` — Retrieve approval and audit records.
