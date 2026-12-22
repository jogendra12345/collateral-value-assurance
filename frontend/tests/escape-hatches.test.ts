// FE-006: no file in frontend/ holds an escape-hatch marker. The markers are
// built here, so this file holds none.
import { expect, test } from "vitest";
import { ownFiles, read } from "./files";

const MARKERS = [
  ["eslint", "disable"].join("-"),
  "@ts-" + "ignore",
  "@ts-" + "expect-error",
  "@ts-" + "nocheck",
  ["prettier", "ignore"].join("-"),
];

function found(text: string): string[] {
  return MARKERS.filter((marker) => text.includes(marker));
}

test("FE-006 the scan finds each marker in a probe", () => {
  for (const marker of MARKERS) {
    expect(found(`// ${marker}\n`)).toEqual([marker]);
  }
});

test("FE-006 no frontend file holds a marker", () => {
  const files = ownFiles();
  expect(files.length).toBeGreaterThan(5);
  expect(files.flatMap((f) => found(read(f)).map((m) => `${f}: ${m}`))).toEqual(
    [],
  );
});
