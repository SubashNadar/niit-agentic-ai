import path from "node:path";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

const nodeModules = (subpath: string) =>
  path.resolve(__dirname, "node_modules", subpath);

// Tests live one level up as a sibling (tests/frontend/), mirroring
// tests/backend/, per the repo's plan — not colocated under src/frontend.
// Because those test files sit outside this project's node_modules
// ancestry, Vite's default resolver can't find *subpath* package exports
// (e.g. "react/jsx-dev-runtime", "msw/node") the automatic JSX transform
// and test files reference — plain package-root imports resolve fine via
// Vite's root-relative fallback, but subpath exports need an explicit
// alias to the real installed file.
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: [
      { find: /^@\//, replacement: `${path.resolve(__dirname)}/` },
      {
        find: "react/jsx-dev-runtime",
        replacement: nodeModules("react/jsx-dev-runtime.js"),
      },
      {
        find: "react/jsx-runtime",
        replacement: nodeModules("react/jsx-runtime.js"),
      },
      {
        find: "@testing-library/jest-dom/vitest",
        replacement: nodeModules("@testing-library/jest-dom/dist/vitest.mjs"),
      },
      {
        find: "@testing-library/react",
        replacement: nodeModules(
          "@testing-library/react/dist/@testing-library/react.esm.js",
        ),
      },
      { find: "msw/node", replacement: nodeModules("msw/lib/node/index.mjs") },
      { find: "msw", replacement: nodeModules("msw/lib/core/index.mjs") },
      // specs/004-graphite-workspace-redesign: test files that vi.mock("next/navigation" |
      // "next/link", ...) need the bare specifier itself resolvable from their own
      // (out-of-root) location — vi.mock's hoisted transform imports the original
      // specifier too, not just the factory, even when a full replacement is provided.
      { find: "next/navigation", replacement: nodeModules("next/navigation.js") },
      { find: "next/link", replacement: nodeModules("next/link.js") },
    ],
  },
  server: {
    // Relax the fs allowlist since served files (tests, fixtures) live
    // outside this project's default file-serving boundary.
    fs: {
      strict: false,
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["../../tests/frontend/setup/vitest-setup.ts"],
    include: ["../../tests/frontend/**/*.{test,spec}.{ts,tsx}"],
    coverage: {
      provider: "v8",
      reporter: ["text", "html"],
      include: ["app/**/*.{ts,tsx}", "components/**/*.{ts,tsx}", "lib/**/*.{ts,tsx}"],
      exclude: ["**/*.d.ts"],
    },
  },
});
