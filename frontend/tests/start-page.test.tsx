// FE-001: the start page.
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import Home from "../app/page";
import RootLayout, { metadata } from "../app/layout";
import { read } from "./files";

afterEach(cleanup);

test("FE-001 start page shows only the heading", () => {
  const { container } = render(<Home />);
  const headings = screen.getAllByRole("heading");
  expect(headings).toHaveLength(1);
  expect(headings[0]?.textContent).toBe("Collateral Value Assurance");
  expect(container.textContent).toBe("Collateral Value Assurance");
});

test("FE-001 root layout sets the page title and the language", () => {
  expect(metadata.title).toBe("Collateral Value Assurance");
  const html = renderToStaticMarkup(
    <RootLayout>
      <Home />
    </RootLayout>,
  );
  expect(html).toMatch(/^<html lang="en">/);
});

test("FE-001 FE-004 the npm scripts are exactly the spec's", () => {
  const next = "node --env-file=telemetry.env node_modules/next/dist/bin/next";
  const { scripts } = JSON.parse(read("package.json")) as {
    scripts: Record<string, string>;
  };
  expect(scripts).toEqual({
    dev: `${next} dev`,
    build: `${next} build`,
    start: `${next} start`,
    lint: "eslint --max-warnings 0 .",
    "format:check": "prettier --check .",
    typecheck: `${next} typegen && tsc --noEmit`,
    test: "vitest run",
  });
});
