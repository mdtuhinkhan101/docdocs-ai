import type { NextConfig } from "next";

import { securityHeaders } from "./src/lib/security";

const config: NextConfig = {
  poweredByHeader: false,
  reactStrictMode: true,
  // The Docker image builds a self-contained server (NEXT_OUTPUT=standalone); plain `npm start` keeps working without it.
  ...(process.env.NEXT_OUTPUT === "standalone" ? { output: "standalone" as const } : {}),
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders(process.env.NODE_ENV !== "production") }];
  },
};

export default config;
