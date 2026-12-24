import type { NextConfig } from "next";

// Addresses that somebody may have saved. Not for ever: a browser would remember them for whatever else runs in this port.
const MOVED = [["/agent", "/cases"], ["/console", "/profile"], ["/how-it-works.html", "/how-it-works"], ["/reviews", "/inbox"], ["/console/:path+", "/:path+"]];

const config: NextConfig = {
  agentRules: false, experimental: { agentUpgrade: false },      // it would write its own AGENTS.md: CLAUDE.md, at the root, is the one of this repository
  poweredByHeader: false,
  devIndicators: false,      // its button covers what is at the bottom left. Errors are shown all the same
  turbopack: { root: import.meta.dirname },
  redirects: async () => MOVED.map(([source, destination]) => ({ source, destination, permanent: false })),
};
export default config;
