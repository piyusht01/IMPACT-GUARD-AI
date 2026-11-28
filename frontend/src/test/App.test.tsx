import React from "react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import App from "../app/App";

function mockFetchRouter(handlers: Record<string, unknown>) {
  globalThis.fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    for (const [pattern, body] of Object.entries(handlers)) {
      if (url.includes(pattern)) {
        if (body instanceof Error) {
          throw body;
        }
        return new Response(JSON.stringify(body), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
    }
    return new Response(JSON.stringify({ detail: "Not found" }), { status: 404 });
  }) as unknown as typeof fetch;
}

describe("ImpactGuard AI Frontend", () => {
  beforeEach(() => {
    window.history.pushState({}, "", "/");
  });

  it("renders landing page with hero, CTAs, and two core systems", async () => {
    mockFetchRouter({
      "/api/health": { status: "ok", service: "ImpactGuard AI", version: "1.0.0", database_connected: true, llm_configured: false, llm_provider: null, timestamp: new Date().toISOString() },
      "/api/projects": [],
    });

    render(<App />);
    expect(screen.getByText("Understand Every Change Before It Breaks.")).toBeInTheDocument();
    expect(screen.getByText("CONNECT VS CODE")).toBeInTheDocument();
    expect(screen.getByText("CONNECT GITHUB")).toBeInTheDocument();
    expect(screen.getByText("IMPORT PROJECT ZIP")).toBeInTheDocument();
    expect(screen.getByText("Predict risks before changes.")).toBeInTheDocument();
    expect(screen.getByText("Investigate and verify repairs after errors.")).toBeInTheDocument();
  });

  it("displays honest empty dashboard state when no projects exist", async () => {
    window.history.pushState({}, "", "/dashboard");
    mockFetchRouter({
      "/api/health": { status: "ok", service: "ImpactGuard AI", version: "1.0.0", database_connected: true, llm_configured: false, llm_provider: null, timestamp: new Date().toISOString() },
      "/api/projects": [],
      "/api/dashboard": {
        project_count: 0,
        active_project: null,
        components_analysed: 0,
        analyses_completed: 0,
        high_risk_dependencies: 0,
        open_runtime_issues: 0,
        repairs_awaiting_approval: 0,
        verified_repairs: 0,
        recent_activity: [],
      },
    });

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText("No project connected yet")).toBeInTheDocument();
    });
    expect(screen.getByText("Good morning")).toBeInTheDocument();
  });

  it("renders real project metrics and repair review confirmation flow", async () => {
    window.history.pushState({}, "", "/repairs/rep-1");
    const mockProject = {
      id: "proj-1",
      name: "PulseLedger Demo",
      description: null,
      source_type: "LOCAL_PATH",
      root_path: "C:/demo",
      repo_url: null,
      is_git_repo: true,
      default_branch: "master",
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
      last_scan_id: "scan-1",
      last_scan_status: "COMPLETED",
      last_scan_at: new Date().toISOString(),
      component_count: 14,
      edge_count: 12,
    };
    mockFetchRouter({
      "/api/health": { status: "ok", service: "ImpactGuard AI", version: "1.0.0", database_connected: true, llm_configured: false, llm_provider: null, timestamp: new Date().toISOString() },
      "/api/projects": [mockProject],
      "/api/monitoring/events": [
        {
          id: "ev-1",
          project_id: "proj-1",
          source: "pulseledger",
          environment: "demo",
          error_type: "ZeroDivisionError",
          message: "float division by zero",
          stack_trace: "File user_service.py, line 11",
          file_path: "backend/services/user_service.py",
          line_number: 11,
          context_json: {},
          status: "REPAIR_PROPOSED",
          probable_cause: "Division by zero",
          matched_component_id: null,
          occurred_at: new Date().toISOString(),
        },
      ],
      "/api/repairs": [
        {
          id: "rep-1",
          project_id: "proj-1",
          monitoring_event_id: "ev-1",
          status: "VERIFIED",
          generation_method: "DETERMINISTIC_RULE_ENGINE",
          workspace_strategy: "GIT_WORKTREE",
          workspace_path: "C:/tmp/wt",
          base_commit_or_snapshot: "abc1234",
          probable_cause: "Unguarded division by order_count",
          explanation: "Added zero guard",
          affected_file: "backend/services/user_service.py",
          affected_line: 11,
          original_code_context: "return round(total_spent / order_count, 2)",
          safety_warnings: [],
          patches: [
            {
              id: "p-1",
              file_path: "backend/services/user_service.py",
              original_snippet: "return round(total_spent / order_count, 2)",
              proposed_snippet: "if order_count == 0:\n    return 0.0",
              unified_diff: "+ if order_count == 0:\n+     return 0.0",
            },
          ],
          latest_verification: {
            id: "v-1",
            repair_id: "rep-1",
            status: "PASSED",
            commands_run: ["python -m pytest -q"],
            tests_passed: 3,
            tests_failed: 0,
            tests_not_run: 0,
            build_status: "NOT_RUN",
            typecheck_status: "NOT_RUN",
            logs: "3 passed in 0.08s",
            unresolved_issues: [],
            started_at: new Date().toISOString(),
            completed_at: new Date().toISOString(),
          },
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        },
      ],
    });

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText("Original Runtime Error & Source")).toBeInTheDocument();
    });
    expect(screen.getByText("Passed: 3")).toBeInTheDocument();

    fireEvent.click(screen.getByText("Approve Repair"));
    expect(screen.getByText("Confirm Human Repair Approval")).toBeInTheDocument();
  });

  it("shows clear error banner when backend API is unreachable", async () => {
    window.history.pushState({}, "", "/dashboard");
    mockFetchRouter({
      "/api/health": new Error("Network failure"),
      "/api/projects": new Error("Network failure"),
      "/api/dashboard": new Error("Network failure"),
    });

    render(<App />);
    await waitFor(() => {
      expect(screen.getAllByText(/Backend unreachable/i).length).toBeGreaterThan(0);
    });
  });
});
