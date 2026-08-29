import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Next.js 16 auto-writes AGENTS.md/CLAUDE.md into this directory on `next
  // dev`; disabled since this project's CLAUDE.md is hand-authored at the
  // repo root and owned outside this frontend scope.
  agentRules: false,
};

export default nextConfig;
