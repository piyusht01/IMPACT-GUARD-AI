import test from "node:test";
import assert from "node:assert/strict";
import * as path from "node:path";
import {
  isExcludedRelativePath,
  validateWorkspaceRelativeFile,
} from "../src/security";

test("excludes .env, secrets, node_modules, and .git paths", () => {
  assert.equal(isExcludedRelativePath(".env"), true);
  assert.equal(isExcludedRelativePath(".env.production"), true);
  assert.equal(isExcludedRelativePath("backend/.env"), true);
  assert.equal(isExcludedRelativePath("node_modules/react/index.js"), true);
  assert.equal(isExcludedRelativePath(".git/config"), true);
  assert.equal(isExcludedRelativePath("certs/private.pem"), true);
  assert.equal(isExcludedRelativePath("src/services/user_service.py"), false);
});

test("rejects files outside workspace root and allows valid workspace source files", () => {
  const root = path.resolve("/tmp/sample-project");
  const valid = path.join(root, "src", "app.ts");
  const outside = path.resolve("/tmp/other-secret/key.ts");
  const envInside = path.join(root, ".env");

  assert.equal(validateWorkspaceRelativeFile(root, valid), "src/app.ts");
  assert.equal(validateWorkspaceRelativeFile(root, outside), null);
  assert.equal(validateWorkspaceRelativeFile(root, envInside), null);
});
