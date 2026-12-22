// FE-005, FE-006, FE-007: the only ESLint configuration of the frontend.
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";
import prettier from "eslint-config-prettier";
import tseslint from "typescript-eslint";

const NO_ENV =
  "The frontend holds no secrets or environment values (ADR-0006).";

export default tseslint.config(
  { ignores: [".next/", "next-env.d.ts", "coverage/"] },
  ...nextVitals,
  ...nextTs,
  {
    files: ["**/*.ts", "**/*.tsx"],
    extends: [tseslint.configs.strictTypeChecked],
    languageOptions: {
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
      },
    },
  },
  {
    // FE-006: no way to switch a check off in a file.
    // An inline disable comment is then reported as a warning, which fails
    // `npm run lint` through --max-warnings 0.
    linterOptions: {
      noInlineConfig: true,
    },
    rules: {
      "@typescript-eslint/ban-ts-comment": [
        "error",
        {
          "ts-ignore": true,
          "ts-expect-error": true,
          "ts-nocheck": true,
          "ts-check": false,
        },
      ],
      "@typescript-eslint/no-explicit-any": "error",
      "react/no-danger": "error",
      // FE-007: no fonts downloaded from Google, no environment values.
      "no-restricted-imports": [
        "error",
        {
          paths: [
            { name: "process", message: NO_ENV },
            { name: "node:process", message: NO_ENV },
          ],
          patterns: [
            {
              group: [
                "next/font/google",
                "next/font/google/*",
                "@next/font/google",
                "@next/font/google/*",
              ],
              message:
                "Fonts are served from this app, never from Google (ADR-0006).",
            },
          ],
        },
      ],
      "no-restricted-syntax": [
        "error",
        {
          selector:
            "MemberExpression[object.name='process'][property.name='env']",
          message: NO_ENV,
        },
        {
          selector:
            "MemberExpression[object.property.name='process'][property.name='env']",
          message: NO_ENV,
        },
      ],
    },
  },
  prettier,
);
