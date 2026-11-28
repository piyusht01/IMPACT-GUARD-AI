# ImpactGuard AI — VS Code Extension

Connects your VS Code workspace directly to the local ImpactGuard AI backend for AST scanning and pre-change impact analysis.

## Security Guarantees
- Requests explicit modal authorization before registering or scanning a workspace.
- Automatically excludes `.env*`, `.git`, `node_modules`, `dist`, `build`, `.venv`, `.pem`, `.key`, and secret manifests.
- Never reads outside the opened workspace folder.
- Never executes terminal commands automatically.

## Development & Installation Instructions
1. Install dependencies and compile TypeScript:
   ```bash
   cd vscode-extension
   npm install
   npm run compile
   npm test
   ```
2. Open `vscode-extension` in VS Code and press **F5** to launch the **Extension Development Host**.
3. In the Extension Development Host, open the target project (e.g. `demo-project/`), click the **ImpactGuard AI** shield icon in the Activity Bar, and run **ImpactGuard: Connect to Local Backend** followed by **ImpactGuard: Scan Authorized Workspace**.
