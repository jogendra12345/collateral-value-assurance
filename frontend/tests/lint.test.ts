// FE-005, FE-006 and FE-007: ESLint and Prettier configuration and the rules that
// stop escape hatches, other hosts and secrets. ESLint lints text in memory:
// nothing is written to the tree. Marker strings are built here, so no file
// holds one.
import { join } from "node:path";
import { ESLint } from "eslint";
import * as prettier from "prettier";
import { expect, test } from "vitest";
import { FRONTEND, lintRules, ownFiles, read } from "./files";

const ESLINT = "eslint";
const TS = "@ts-";

test("FE-005 eslint.config.mjs and the Prettier files are the only configuration", () => {
  const files = ownFiles();
  const configs = files.filter((f) =>
    /(^|\/)(\.eslintrc|eslint\.config|\.prettierrc|prettier\.config)/.test(f),
  );
  expect(configs.sort()).toEqual(
    ["eslint.config.mjs", ".prettierrc.json"].sort(),
  );
  expect(files).toContain(".prettierignore");
  // No `prettier` or `eslintConfig` key: package.json has exactly these keys.
  const manifest = JSON.parse(read("package.json")) as Record<string, unknown>;
  expect(Object.keys(manifest).sort()).toEqual(
    [
      "name",
      "version",
      "private",
      "type",
      "engines",
      "scripts",
      "dependencies",
      "devDependencies",
    ].sort(),
  );
});

test("FE-005 the lint and format scripts are exactly the spec's", () => {
  const { scripts } = JSON.parse(read("package.json")) as {
    scripts: Record<string, string>;
  };
  expect(scripts["lint"]).toBe("eslint --max-warnings 0 .");
  expect(scripts["format:check"]).toBe("prettier --check .");
});

test("FE-005 the Prettier files are exactly the spec's", () => {
  expect(read(".prettierrc.json")).toBe("{}\n");
  expect(read(".prettierignore")).toBe(
    ".next/\ncoverage/\nnext-env.d.ts\npackage-lock.json\n",
  );
});

test("FE-005 ESLint ignores none of the frontend's own code files", async () => {
  const eslint = new ESLint({ cwd: FRONTEND });
  const code = ownFiles().filter((f) => /\.(ts|tsx|mjs)$/.test(f));
  expect(code.length).toBeGreaterThan(5);
  const ignored: string[] = [];
  for (const file of code) {
    if (await eslint.isPathIgnored(join(FRONTEND, file))) {
      ignored.push(file);
    }
  }
  expect(ignored).toEqual([]);
});

test("FE-005 Prettier ignores none of the frontend's own files but the lock file", async () => {
  const ignorePath = join(FRONTEND, ".prettierignore");
  const ignored: string[] = [];
  for (const file of ownFiles()) {
    const info = await prettier.getFileInfo(join(FRONTEND, file), {
      ignorePath,
    });
    if (info.ignored) {
      ignored.push(file);
    }
  }
  expect(ignored).toEqual(["package-lock.json"]);
});

test("FE-005 an unused variable and a floating promise are errors", async () => {
  const code =
    "const unused = 1;\nexport async function f(): Promise<void> {}\nexport function g(): void {\n  f();\n}\n";
  const rules = await lintRules(code);
  expect(rules).toContain("@typescript-eslint/no-unused-vars");
  expect(rules).toContain("@typescript-eslint/no-floating-promises");
});

test("FE-006 an inline disable comment does not hide a violation and is reported", async () => {
  const code = `/* ${ESLINT}-disable */\nexport const x: any = 1;\n`;
  const rules = await lintRules(code);
  expect(rules).toContain("@typescript-eslint/no-explicit-any");
  // Reported as a warning; `npm run lint` fails on it through --max-warnings 0.
  expect(rules.some((r) => r.includes(`${ESLINT}-disable`))).toBe(true);
});

test.each(["ignore", "expect-error", "nocheck"])(
  "FE-006 the TypeScript directive %s is an error",
  async (name) => {
    const code = `// ${TS}${name} reason given\nexport const x = 1;\n`;
    expect(await lintRules(code)).toContain(
      "@typescript-eslint/ban-ts-comment",
    );
  },
);

test("FE-006 an explicit any is an error", async () => {
  expect(await lintRules("export const x: any = 1;\n")).toContain(
    "@typescript-eslint/no-explicit-any",
  );
});

test("FE-006 dangerouslySetInnerHTML is an error", async () => {
  const code =
    'export function P(): React.JSX.Element {\n  return <div dangerouslySetInnerHTML={{ __html: "x" }} />;\n}\n';
  expect(await lintRules(code)).toContain("react/no-danger");
});

test.each([
  "next/font/google",
  "next/font/google/target.css",
  "@next/font/google",
  "node:process",
  "process",
])("FE-007 importing %s is an error", async (name) => {
  const code = `import * as m from "${name}";\n\nexport const x = m;\n`;
  expect(await lintRules(code)).toContain("no-restricted-imports");
});

test.each(['process.env["KEY"]', 'globalThis.process.env["KEY"]'])(
  "FE-007 reading %s is an error",
  async (expression) => {
    const code = `export const key = ${expression};\n`;
    expect(await lintRules(code)).toContain("no-restricted-syntax");
  },
);
