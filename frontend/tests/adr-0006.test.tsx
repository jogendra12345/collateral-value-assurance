// FE-007: telemetry off, nothing from other hosts, no secrets (ADR-0006, NFR-8).
import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import RootLayout from "../app/layout";
import Home from "../app/page";
import nextConfig from "../next.config";
import { ownFiles, read } from "./files";

interface Manifest {
  scripts: Record<string, string>;
}

test("FE-007 telemetry.env holds exactly NEXT_TELEMETRY_DISABLED=1", () => {
  expect(read("telemetry.env")).toBe("NEXT_TELEMETRY_DISABLED=1\n");
});

test("FE-007 every script that runs Next.js goes through telemetry.env", () => {
  const { scripts } = JSON.parse(read("package.json")) as Manifest;
  const next = "node --env-file=telemetry.env node_modules/next/dist/bin/next ";
  const running = Object.entries(scripts).filter(([, command]) =>
    /\bnext\b/.test(command),
  );
  expect(running.map(([name]) => name).sort()).toEqual([
    "build",
    "dev",
    "start",
    "typecheck",
  ]);
  for (const [name, command] of running) {
    const calls = command
      .split("&&")
      .map((part) => part.trim())
      .filter((part) => /\bnext\b/.test(part));
    for (const call of calls) {
      expect(call.startsWith(next), name).toBe(true);
    }
  }
});

test("FE-007 next.config.ts has no remote images, asset prefix or env", () => {
  const images = Object.keys(nextConfig.images ?? {});
  expect(images).not.toContain("remotePatterns");
  expect(images).not.toContain("domains");
  expect(nextConfig.assetPrefix).toBeUndefined();
  expect(nextConfig.env).toBeUndefined();
});

test("FE-007 the start page loads nothing from another host", () => {
  const html = renderToStaticMarkup(
    <RootLayout>
      <Home />
    </RootLayout>,
  );
  expect(html).toContain("Collateral Value Assurance");
  const urls = [...html.matchAll(/\b(?:src|href)="([^"]*)"/g)].map(
    (m) => m[1] ?? "",
  );
  expect(urls.filter((url) => /^(https?:|\/\/)/i.test(url))).toEqual([]);
});

test("FE-007 the scan finds an external URL in a probe", () => {
  const html =
    '<link href="https://fonts.example/x.css"><script src="//cdn.example/a.js"></script>';
  const urls = [...html.matchAll(/\b(?:src|href)="([^"]*)"/g)].map(
    (m) => m[1] ?? "",
  );
  expect(urls.filter((url) => /^(https?:|\/\/)/i.test(url))).toHaveLength(2);
});

test("FE-007 no .env file in frontend", () => {
  const envFiles = ownFiles().filter(
    (f) => /(^|\/)\.env/.test(f) || f.endsWith(".env"),
  );
  expect(envFiles).toEqual(["telemetry.env"]);
});
