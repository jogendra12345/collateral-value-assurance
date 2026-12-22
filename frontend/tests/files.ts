// Helpers shared by the FE tests: the frontend's own files and the ESLint runner.
import { readdirSync, readFileSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { ESLint } from "eslint";

export const FRONTEND = join(import.meta.dirname, "..");
// Installed or generated, and git-ignored (FE-001).
const SKIPPED = new Set(["node_modules", ".next", "coverage", "next-env.d.ts"]);

/** Every file in frontend/ outside node_modules/, .next/ and coverage/, and not
 * generated (next-env.d.ts, *.tsbuildinfo), with "/". */
export function ownFiles(dir: string = FRONTEND): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    if (SKIPPED.has(entry.name) || entry.name.endsWith(".tsbuildinfo")) {
      return [];
    }
    const path = join(dir, entry.name);
    return entry.isDirectory()
      ? ownFiles(path)
      : [relative(FRONTEND, path).split(sep).join("/")];
  });
}

export function read(path: string): string {
  return readFileSync(join(FRONTEND, path), "utf-8");
}

/** The start page; probes are linted as if they were its text. */
const PROBE = "app/page.tsx";

/** The rule ids ESLint reports for `code` given as the start page's text. The
 * text stays in memory: nothing is written to the tree. */
export async function lintRules(
  code: string,
  path: string = PROBE,
): Promise<string[]> {
  const eslint = new ESLint({ cwd: FRONTEND });
  const [result] = await eslint.lintText(code, {
    filePath: join(FRONTEND, path),
  });
  if (result === undefined) {
    throw new Error("ESLint returned no result");
  }
  return result.messages.map((message) => message.ruleId ?? message.message);
}
