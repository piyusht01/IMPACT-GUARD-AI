import * as vscode from "vscode";
import {
  AnalysisReport,
  ImpactGuardApiClient,
  ProjectInfo,
  ScanSummary,
} from "./apiClient";
import { validateWorkspaceRelativeFile } from "./security";

class InfoTreeItem extends vscode.TreeItem {
  constructor(label: string, description?: string, command?: vscode.Command) {
    super(label, vscode.TreeItemCollapsibleState.None);
    this.description = description;
    this.command = command;
  }
}

class StatusTreeProvider implements vscode.TreeDataProvider<InfoTreeItem> {
  private _onDidChange = new vscode.EventEmitter<void>();
  readonly onDidChangeTreeData = this._onDidChange.event;

  private connected = false;
  private workspaceAuthorized = false;
  private project: ProjectInfo | null = null;
  private latestScan: ScanSummary | null = null;

  update(state: {
    connected?: boolean;
    workspaceAuthorized?: boolean;
    project?: ProjectInfo | null;
    latestScan?: ScanSummary | null;
  }): void {
    if (state.connected !== undefined) this.connected = state.connected;
    if (state.workspaceAuthorized !== undefined)
      this.workspaceAuthorized = state.workspaceAuthorized;
    if (state.project !== undefined) this.project = state.project;
    if (state.latestScan !== undefined) this.latestScan = state.latestScan;
    this._onDidChange.fire();
  }

  getTreeItem(element: InfoTreeItem): vscode.TreeItem {
    return element;
  }

  getChildren(): InfoTreeItem[] {
    const items: InfoTreeItem[] = [
      new InfoTreeItem(
        "Backend Status",
        this.connected ? "Connected" : "Disconnected (Click to connect)",
        { command: "impactguard.connect", title: "Connect to Backend" }
      ),
      new InfoTreeItem(
        "Workspace Access",
        this.workspaceAuthorized ? "Authorized (Excludes .env, .git, secrets)" : "Not Authorized"
      ),
    ];

    if (this.project) {
      items.push(new InfoTreeItem("Project", this.project.name));
    }
    if (this.latestScan) {
      items.push(
        new InfoTreeItem(
          "Latest Scan",
          `v${this.latestScan.version} • ${this.latestScan.components_found} symbols / ${this.latestScan.edges_found} edges`
        )
      );
      items.push(
        new InfoTreeItem(
          "Excluded Files",
          `${this.latestScan.files_excluded} excluded by security policy`
        )
      );
    }
    items.push(
      new InfoTreeItem("Scan Workspace", "Run AST & dependency scan", {
        command: "impactguard.scanWorkspace",
        title: "Scan Workspace",
      })
    );
    items.push(
      new InfoTreeItem("Open Web Dashboard", "Inspect graphs & repairs", {
        command: "impactguard.openDashboard",
        title: "Open Dashboard",
      })
    );
    return items;
  }
}

class FindingsTreeProvider implements vscode.TreeDataProvider<InfoTreeItem> {
  private _onDidChange = new vscode.EventEmitter<void>();
  readonly onDidChangeTreeData = this._onDidChange.event;
  private report: AnalysisReport | null = null;

  setReport(report: AnalysisReport | null): void {
    this.report = report;
    this._onDidChange.fire();
  }

  getTreeItem(element: InfoTreeItem): vscode.TreeItem {
    return element;
  }

  getChildren(): InfoTreeItem[] {
    if (!this.report) {
      return [
        new InfoTreeItem(
          "No impact analysis run yet",
          "Open a source file and run 'Analyse Change Impact'",
          {
            command: "impactguard.analyzeActiveFile",
            title: "Analyse Active File",
          }
        ),
      ];
    }

    const header = new InfoTreeItem(
      `Target: ${this.report.target_file_path}`,
      `${this.report.overall_severity} (${this.report.overall_confidence})`
    );
    const items: InfoTreeItem[] = [header];
    if (this.report.findings.length === 0) {
      items.push(new InfoTreeItem("No downstream dependencies found", "Isolated component"));
      return items;
    }

    for (const f of this.report.findings) {
      items.push(
        new InfoTreeItem(
          `${f.affected_file}:${f.start_line}`,
          `depth ${f.dependency_depth} • ${f.severity} • ${f.confidence}`
        )
      );
    }
    return items;
  }
}

export function activate(context: vscode.ExtensionContext): void {
  const statusProvider = new StatusTreeProvider();
  const findingsProvider = new FindingsTreeProvider();

  vscode.window.registerTreeDataProvider("impactguard.statusView", statusProvider);
  vscode.window.registerTreeDataProvider("impactguard.findingsView", findingsProvider);

  const statusBar = vscode.window.createStatusBarItem(
    vscode.StatusBarAlignment.Left,
    100
  );
  statusBar.text = "$(shield) ImpactGuard: Disconnected";
  statusBar.command = "impactguard.connect";
  statusBar.show();
  context.subscriptions.push(statusBar);

  let activeProject: ProjectInfo | null = null;
  let workspaceAuthorized = false;

  const getClient = () => {
    const cfg = vscode.workspace.getConfiguration("impactguard");
    const backendUrl = cfg.get<string>("backendUrl") ?? "http://127.0.0.1:8000";
    return new ImpactGuardApiClient(backendUrl);
  };

  const ensureWorkspaceAuthorized = async (): Promise<vscode.WorkspaceFolder | null> => {
    const folder = vscode.workspace.workspaceFolders?.[0];
    if (!folder) {
      vscode.window.showWarningMessage("ImpactGuard AI: Open a workspace folder first.");
      return null;
    }
    if (workspaceAuthorized) {
      return folder;
    }
    const choice = await vscode.window.showInformationMessage(
      `Authorize ImpactGuard AI to register and scan '${folder.name}' via the local backend? ` +
        `Security policy automatically excludes .env*, .git, node_modules, dist, build, .venv, and secret key files.`,
      { modal: true },
      "Authorize Workspace Scan"
    );
    if (choice !== "Authorize Workspace Scan") {
      return null;
    }
    workspaceAuthorized = true;
    statusProvider.update({ workspaceAuthorized: true });
    return folder;
  };

  context.subscriptions.push(
    vscode.commands.registerCommand("impactguard.connect", async () => {
      try {
        const client = getClient();
        const health = await client.checkHealth();
        statusBar.text = `$(shield) ImpactGuard: Connected`;
        statusProvider.update({ connected: true });
        vscode.window.showInformationMessage(
          `Connected to ${health.service} v${health.version} (DB: ${health.database_connected ? "OK" : "Degraded"}).`
        );
      } catch (err) {
        statusBar.text = `$(shield) ImpactGuard: Offline`;
        statusProvider.update({ connected: false });
        vscode.window.showErrorMessage(
          `ImpactGuard backend unreachable: ${err instanceof Error ? err.message : String(err)}`
        );
      }
    }),

    vscode.commands.registerCommand("impactguard.scanWorkspace", async () => {
      const folder = await ensureWorkspaceAuthorized();
      if (!folder) return;

      const client = getClient();
      await vscode.window.withProgress(
        {
          location: vscode.ProgressLocation.Notification,
          title: `ImpactGuard: Scanning ${folder.name}...`,
        },
        async () => {
          try {
            const proj = await client.connectWorkspace(
              folder.name,
              folder.uri.fsPath
            );
            activeProject = proj;
            const scan = await client.scanProject(proj.id);
            statusBar.text = `$(shield) ImpactGuard: ${scan.components_found} symbols`;
            statusProvider.update({
              connected: true,
              workspaceAuthorized: true,
              project: proj,
              latestScan: scan,
            });
            vscode.window.showInformationMessage(
              `Scan v${scan.version} complete: ${scan.files_scanned} files scanned (${scan.files_excluded} excluded), ` +
                `${scan.components_found} components, ${scan.edges_found} dependencies.`
            );
          } catch (err) {
            vscode.window.showErrorMessage(
              `ImpactGuard scan failed: ${err instanceof Error ? err.message : String(err)}`
            );
          }
        }
      );
    }),

    vscode.commands.registerCommand("impactguard.analyzeActiveFile", async () => {
      const folder = await ensureWorkspaceAuthorized();
      if (!folder) return;

      const editor = vscode.window.activeTextEditor;
      if (!editor) {
        vscode.window.showWarningMessage("Open a source file to analyse change impact.");
        return;
      }

      const relPath = validateWorkspaceRelativeFile(
        folder.uri.fsPath,
        editor.document.uri.fsPath
      );
      if (!relPath) {
        vscode.window.showErrorMessage(
          "Active file is outside the authorized workspace or excluded by security policy."
        );
        return;
      }

      const category = await vscode.window.showQuickPick(
        [
          "API_CONTRACT_CHANGE",
          "FUNCTION_SIGNATURE_CHANGE",
          "DATABASE_SCHEMA_CHANGE",
          "COMPONENT_REMOVAL",
          "AUTH_CHANGE",
          "CONFIG_CHANGE",
          "GENERAL_MODIFICATION",
        ],
        { placeHolder: `Select change category for ${relPath}` }
      );
      if (!category) return;

      const description = await vscode.window.showInputBox({
        prompt: `Describe your proposed change to ${relPath}`,
        placeHolder: "e.g., Rename display_name field to full_name in user API response",
      });
      if (!description) return;

      const client = getClient();
      try {
        if (!activeProject) {
          activeProject = await client.connectWorkspace(
            folder.name,
            folder.uri.fsPath
          );
          await client.scanProject(activeProject.id);
        }
        const report = await client.analyzeFileImpact({
          project_id: activeProject.id,
          target_file_path: relPath,
          category,
          description,
        });
        findingsProvider.setReport(report);
        const action = await vscode.window.showInformationMessage(
          `ImpactGuard: ${report.overall_severity} severity (${report.overall_confidence} confidence) — ` +
            `${report.direct_impact_count} direct, ${report.indirect_impact_count} indirect impacts.`,
          "Open Web Dashboard"
        );
        if (action === "Open Web Dashboard") {
          vscode.commands.executeCommand("impactguard.openDashboard");
        }
      } catch (err) {
        vscode.window.showErrorMessage(
          `Change-impact analysis failed: ${err instanceof Error ? err.message : String(err)}`
        );
      }
    }),

    vscode.commands.registerCommand("impactguard.openDashboard", async () => {
      const cfg = vscode.workspace.getConfiguration("impactguard");
      const dashUrl = cfg.get<string>("dashboardUrl") ?? "http://localhost:5173";
      await vscode.env.openExternal(vscode.Uri.parse(`${dashUrl}/dashboard`));
    })
  );
}

export function deactivate(): void {}
