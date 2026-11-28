import * as path from "path";

export const EXCLUDED_SEGMENTS = new Set([
  ".git",
  "node_modules",
  "dist",
  "build",
  "out",
  ".venv",
  "venv",
  "__pycache__",
  ".pytest_cache",
]);

export const EXCLUDED_EXTENSIONS = new Set([
  ".pem",
  ".key",
  ".p12",
  ".pfx",
  ".pyc",
  ".exe",
  ".dll",
  ".so",
  ".sqlite",
  ".db",
]);

/**
 * Check whether a workspace-relative path must be excluded from scanning/analysis.
 */
export function isExcludedRelativePath(relPath: string): boolean {
  const normalized = relPath.replace(/\\/g, "/").replace(/^\.\//, "");
  const parts = normalized.split("/").filter(Boolean);
  for (const part of parts) {
    const lower = part.toLowerCase();
    if (EXCLUDED_SEGMENTS.has(lower) || lower.startsWith(".env")) {
      return true;
    }
  }
  const fileName = (parts[parts.length - 1] ?? "").toLowerCase();
  if (
    fileName === ".env" ||
    fileName.startsWith(".env.") ||
    fileName === "secrets.json" ||
    fileName === "credentials.json"
  ) {
    return true;
  }
  for (const ext of EXCLUDED_EXTENSIONS) {
    if (fileName.endsWith(ext)) {
      return true;
    }
  }
  return false;
}

/**
 * Ensure candidatePath stays strictly inside workspaceRoot and passes exclusions.
 */
export function validateWorkspaceRelativeFile(
  workspaceRoot: string,
  candidatePath: string
): string | null {
  const resolvedRoot = path.resolve(workspaceRoot);
  const resolvedFile = path.resolve(candidatePath);
  const rel = path.relative(resolvedRoot, resolvedFile);
  if (!rel || rel.startsWith("..") || path.isAbsolute(rel)) {
    return null;
  }
  const posixRel = rel.split(path.sep).join("/");
  if (isExcludedRelativePath(posixRel)) {
    return null;
  }
  return posixRel;
}
