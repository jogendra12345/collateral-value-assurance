// FE-004: strict TypeScript.
import ts from "typescript";
import { expect, test } from "vitest";
import { read } from "./files";

const config = ts.parseConfigFileTextToJson(
  "tsconfig.json",
  read("tsconfig.json"),
);
const raw = config.config as {
  compilerOptions: Record<string, unknown>;
  include: string[];
  exclude: string[];
};

test("FE-004 include and exclude are exactly the spec's", () => {
  expect(Object.keys(raw).sort()).toEqual([
    "compilerOptions",
    "exclude",
    "include",
  ]);
  expect(raw.include).toEqual([
    "next-env.d.ts",
    "**/*.ts",
    "**/*.tsx",
    ".next/types/**/*.ts",
    ".next/dev/types/**/*.ts",
  ]);
  expect(raw.exclude).toEqual(["node_modules"]);
});

test("FE-004 compilerOptions are exactly the strict set", () => {
  expect(raw.compilerOptions).toEqual({
    strict: true,
    noUncheckedIndexedAccess: true,
    noImplicitOverride: true,
    noFallthroughCasesInSwitch: true,
    allowJs: false,
    noEmit: true,
    skipLibCheck: true,
    target: "ES2022",
    lib: ["dom", "dom.iterable", "esnext"],
    module: "esnext",
    moduleResolution: "bundler",
    resolveJsonModule: true,
    isolatedModules: true,
    esModuleInterop: true,
    jsx: "react-jsx",
    incremental: true,
    plugins: [{ name: "next" }],
  });
});

/** The diagnostic codes for `code` compiled in memory with the project's options. */
function diagnostics(code: string): number[] {
  const { options } = ts.convertCompilerOptionsFromJson(
    raw.compilerOptions,
    ".",
  );
  const name = "probe.ts";
  const host = ts.createCompilerHost({
    ...options,
    lib: [],
    types: [],
    noLib: true,
  });
  const original = host.getSourceFile.bind(host);
  host.getSourceFile = (file, language) =>
    file === name
      ? ts.createSourceFile(name, code, language)
      : original(file, language);
  const program = ts.createProgram(
    [name],
    { ...options, noLib: true, types: [] },
    host,
  );
  return program.getSemanticDiagnostics().map((d) => d.code);
}

test("FE-004 a parameter without a type is an error", () => {
  // TS7006: parameter implicitly has an 'any' type.
  expect(diagnostics("export function f(x) { return x; }\n")).toContain(7006);
});

test("FE-004 an unchecked index is an error", () => {
  // TS2532: object is possibly undefined (only with noUncheckedIndexedAccess).
  const code =
    'declare const m: { [k: string]: { n: number } };\nexport const v: number = m["a"].n;\n';
  expect(diagnostics(code)).toContain(2532);
});
