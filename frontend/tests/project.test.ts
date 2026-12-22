// FE-002 and FE-003: Node.js, npm and the dependencies pinned and locked.
import { expect, test } from "vitest";
import { read } from "./files";

interface Lock {
  lockfileVersion: number;
  packages: Record<
    string,
    {
      version?: string;
      integrity?: string;
      resolved?: string;
      link?: boolean;
      dependencies?: Record<string, string>;
      devDependencies?: Record<string, string>;
      engines?: Record<string, string>;
    }
  >;
}
interface Manifest {
  engines: Record<string, string>;
  dependencies: Record<string, string>;
  devDependencies: Record<string, string>;
  scripts: Record<string, string>;
}

const manifest = JSON.parse(read("package.json")) as Manifest;

test("FE-002 Node.js and npm are pinned exactly", () => {
  expect(read(".node-version")).toBe("26.15.0\n");
  expect(manifest.engines).toEqual({ node: "26.15.0", npm: "11.21.3" });
});

test("FE-002 FE-003 npmrc is exactly the five settings", () => {
  expect(read(".npmrc")).toBe(
    "engine-strict=true\nignore-scripts=true\nsave-exact=true\nfund=false\naudit=false\n",
  );
});

test("FE-003 every dependency version is exact", () => {
  // Versions are not listed here, so a Dependabot bump needs no spec change
  // (PLT-012); only Node.js and npm are pinned by hand (FE-002).
  const versions = Object.entries({
    ...manifest.dependencies,
    ...manifest.devDependencies,
  });
  expect(versions.length).toBeGreaterThan(0);
  for (const [name, version] of versions) {
    expect(version, name).toMatch(/^\d+\.\d+\.\d+$/);
  }
});

test("FE-003 the exact-version check rejects a range", () => {
  for (const range of [
    "^16.5.1",
    "~16.5.1",
    ">=16",
    "16.x",
    "latest",
    "16.5",
  ]) {
    expect(range).not.toMatch(/^\d+\.\d+\.\d+$/);
  }
});

test("FE-003 lock file is version 3, matches package.json and is hash-locked", () => {
  const lock = JSON.parse(read("package-lock.json")) as Lock;
  expect(lock.lockfileVersion).toBe(3);
  const root = lock.packages[""];
  expect(root?.dependencies).toEqual(manifest.dependencies);
  expect(root?.devDependencies).toEqual(manifest.devDependencies);
  expect(root?.engines).toEqual(manifest.engines);
  const entries = Object.entries(lock.packages).filter(([path]) => path !== "");
  expect(entries.length).toBeGreaterThan(0);
  for (const [path, entry] of entries) {
    expect(entry.link, path).toBeUndefined();
    expect(entry.integrity, path).toMatch(/^sha512-/);
    expect(entry.resolved, path).toMatch(/^https:\/\/registry\.npmjs\.org\//);
  }
});
