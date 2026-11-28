// Deterministic TypeScript Compiler API AST extractor for JS, JSX, TS, and TSX files.
// Reads a JSON payload from stdin: { typescriptPath: string, files: Array<{ relPath: string, content: string }> }
// Outputs JSON array of parsed symbols and references with exact line/column ranges.

import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);

function readStdin() {
  return new Promise((resolve, reject) => {
    let data = "";
    process.stdin.setEncoding("utf8");
    process.stdin.on("data", (chunk) => (data += chunk));
    process.stdin.on("end", () => resolve(data));
    process.stdin.on("error", reject);
  });
}

function getScriptKind(ts, filePath) {
  const ext = path.extname(filePath).toLowerCase();
  if (ext === ".tsx") return ts.ScriptKind.TSX;
  if (ext === ".jsx") return ts.ScriptKind.JSX;
  if (ext === ".ts") return ts.ScriptKind.TS;
  return ts.ScriptKind.JS;
}

function pos(sf, offset) {
  const lc = sf.getLineAndCharacterOfPosition(offset);
  return { line: lc.line + 1, col: lc.character };
}

function extractApiUrlFromCall(ts, callExpr) {
  if (!callExpr.arguments || callExpr.arguments.length === 0) return null;
  const first = callExpr.arguments[0];
  if (ts.isStringLiteral(first) || ts.isNoSubstitutionTemplateLiteral(first)) {
    return first.text;
  }
  if (ts.isTemplateExpression(first)) {
    let reconstructed = first.head.text;
    for (const span of first.templateSpans) {
      reconstructed += "{param}" + span.literal.text;
    }
    return reconstructed;
  }
  return null;
}

function isJsxReturning(ts, node) {
  let found = false;
  function walk(n) {
    if (found) return;
    if (
      ts.isJsxElement(n) ||
      ts.isJsxSelfClosingElement(n) ||
      ts.isJsxFragment(n)
    ) {
      found = true;
      return;
    }
    ts.forEachChild(n, walk);
  }
  walk(node);
  return found;
}

async function main() {
  const raw = await readStdin();
  const payload = JSON.parse(raw);
  const ts = require(payload.typescriptPath);

  const results = [];

  for (const file of payload.files) {
    const relPath = file.relPath.replace(/\\/g, "/");
    const modName = relPath.replace(/\.(tsx?|jsx?)$/i, "");
    const sf = ts.createSourceFile(
      relPath,
      file.content,
      ts.ScriptTarget.Latest,
      true,
      getScriptKind(ts, relPath)
    );

    const endPos = pos(sf, file.content.length);
    const symbols = [
      {
        name: path.posix.basename(relPath),
        qualified_name: modName,
        component_type: "MODULE",
        language: relPath.endsWith(".tsx")
          ? "tsx"
          : relPath.endsWith(".ts")
          ? "typescript"
          : relPath.endsWith(".jsx")
          ? "jsx"
          : "javascript",
        file_path: relPath,
        start_line: 1,
        end_line: Math.max(1, endPos.line),
        start_col: 0,
        end_col: endPos.col,
        signature: null,
        metadata: {},
        evidence_source: `ts_ast:${relPath}:1`,
        confidence: "CONFIRMED",
      },
    ];
    const references = [];

    function scanCalls(node, ownerQname) {
      function walk(n) {
        if (ts.isCallExpression(n)) {
          const exprText = n.expression.getText(sf);
          const line = pos(sf, n.getStart(sf)).line;
          if (
            exprText === "fetch" ||
            exprText.startsWith("axios.") ||
            exprText.includes("api.") ||
            exprText.endsWith("Fetch")
          ) {
            const url = extractApiUrlFromCall(ts, n);
            if (url && (url.startsWith("/") || url.includes("/api"))) {
              references.push({
                source_qualified_name: ownerQname,
                target_hint: url,
                relationship_type: "CALLS_API",
                evidence_source: `${relPath}:${line}`,
                confidence: url.includes("{param}") ? "INFERRED" : "CONFIRMED",
                line_number: line,
              });
            }
          } else {
            references.push({
              source_qualified_name: ownerQname,
              target_hint: exprText,
              relationship_type: "CALLS",
              evidence_source: `${relPath}:${line}`,
              confidence: "INFERRED",
              line_number: line,
            });
          }
        }
        ts.forEachChild(n, walk);
      }
      walk(node);
    }

    for (const stmt of sf.statements) {
      if (ts.isImportDeclaration(stmt) && ts.isStringLiteral(stmt.moduleSpecifier)) {
        const line = pos(sf, stmt.getStart(sf)).line;
        references.push({
          source_qualified_name: modName,
          target_hint: stmt.moduleSpecifier.text,
          relationship_type: "IMPORTS",
          evidence_source: `${relPath}:${line}`,
          confidence: "CONFIRMED",
          line_number: line,
        });
      } else if (ts.isFunctionDeclaration(stmt) && stmt.name) {
        const fnName = stmt.name.text;
        const start = pos(sf, stmt.getStart(sf));
        const end = pos(sf, stmt.getEnd());
        const qname = `${modName}.${fnName}`;
        const compType = isJsxReturning(ts, stmt) ? "REACT_COMPONENT" : "FUNCTION";
        symbols.push({
          name: fnName,
          qualified_name: qname,
          component_type: compType,
          language: symbols[0].language,
          file_path: relPath,
          start_line: start.line,
          end_line: end.line,
          start_col: start.col,
          end_col: end.col,
          signature: `function ${fnName}(${stmt.parameters.map((p) => p.name.getText(sf)).join(", ")})`,
          metadata: {},
          evidence_source: `ts_ast:${relPath}:${start.line}`,
          confidence: "CONFIRMED",
        });
        scanCalls(stmt, qname);
      } else if (ts.isClassDeclaration(stmt) && stmt.name) {
        const clsName = stmt.name.text;
        const start = pos(sf, stmt.getStart(sf));
        const end = pos(sf, stmt.getEnd());
        const qname = `${modName}.${clsName}`;
        symbols.push({
          name: clsName,
          qualified_name: qname,
          component_type: "CLASS",
          language: symbols[0].language,
          file_path: relPath,
          start_line: start.line,
          end_line: end.line,
          start_col: start.col,
          end_col: end.col,
          signature: `class ${clsName}`,
          metadata: {},
          evidence_source: `ts_ast:${relPath}:${start.line}`,
          confidence: "CONFIRMED",
        });
        scanCalls(stmt, qname);
      } else if (ts.isVariableStatement(stmt)) {
        for (const decl of stmt.declarationList.declarations) {
          if (!ts.isIdentifier(decl.name) || !decl.initializer) continue;
          const varName = decl.name.text;
          if (
            ts.isArrowFunction(decl.initializer) ||
            ts.isFunctionExpression(decl.initializer)
          ) {
            const start = pos(sf, stmt.getStart(sf));
            const end = pos(sf, stmt.getEnd());
            const qname = `${modName}.${varName}`;
            const compType = isJsxReturning(ts, decl.initializer)
              ? "REACT_COMPONENT"
              : "FUNCTION";
            symbols.push({
              name: varName,
              qualified_name: qname,
              component_type: compType,
              language: symbols[0].language,
              file_path: relPath,
              start_line: start.line,
              end_line: end.line,
              start_col: start.col,
              end_col: end.col,
              signature: `const ${varName} = (${decl.initializer.parameters.map((p) => p.name.getText(sf)).join(", ")}) => ...`,
              metadata: {},
              evidence_source: `ts_ast:${relPath}:${start.line}`,
              confidence: "CONFIRMED",
            });
            scanCalls(decl.initializer, qname);
          }
        }
      }
    }

    results.push({ file_path: relPath, language: symbols[0].language, symbols, references });
  }

  process.stdout.write(JSON.stringify(results));
}

main().catch((err) => {
  process.stderr.write(String(err));
  process.exit(1);
});
