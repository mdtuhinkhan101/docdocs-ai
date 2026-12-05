import { describe, expect, it } from "vitest";

import { contentSecurityPolicy, securityHeaders } from "@/lib/security";

const get = (name: string, dev = false) => securityHeaders(dev).find((h) => h.key === name)?.value;

describe("security headers", () => {
  it("sets the full set of protective headers", () => {
    for (const name of ["Content-Security-Policy", "X-Content-Type-Options", "X-Frame-Options", "Referrer-Policy", "Permissions-Policy", "Cross-Origin-Opener-Policy", "Strict-Transport-Security"]) expect(get(name)).toBeTruthy();
    expect(get("X-Frame-Options")).toBe("DENY");
    expect(get("X-Content-Type-Options")).toBe("nosniff");
    expect(get("Referrer-Policy")).toBe("no-referrer");
  });
  it("production CSP forbids plugins, framing, foreign connections and eval", () => {
    const csp = contentSecurityPolicy(false);
    expect(csp).toContain("default-src 'self'");
    expect(csp).toContain("object-src 'none'");
    expect(csp).toContain("frame-ancestors 'none'");
    expect(csp).toContain("base-uri 'self'");
    expect(csp).toContain("form-action 'self'");
    expect(csp).toContain("connect-src 'self'");
    expect(csp).not.toContain("unsafe-eval");
    expect(csp).not.toMatch(/https?:\/\//); // no third-party origin is whitelisted anywhere
    expect(csp).toContain("upgrade-insecure-requests");
  });
  it("only the development server may use eval and websockets", () => {
    expect(contentSecurityPolicy(true)).toContain("'unsafe-eval'");
    expect(contentSecurityPolicy(false)).not.toContain("ws:");
  });
  it("next.config applies the headers to every route including the API proxy", async () => {
    const cfg = (await import("../next.config")).default;
    const rules = await cfg.headers!();
    expect(rules[0].source).toBe("/:path*");
    expect(rules[0].headers.map((h) => h.key)).toContain("Content-Security-Policy");
    expect(cfg.poweredByHeader).toBe(false);
  });
});
