import { defineConfig } from "@playwright/test";

// MEH-25 Playwright regression suite (Dec 31, 2026).
// Default: local console in DEMO_MODE=1 (seeded fake data, throwaway
// in-memory store, no backend token, no DB credentials).
// Live sandbox: PW_BASE_URL=https://support-desk-demo-bobbyasher-personals-projects.vercel.app npm run test:e2e
// NEVER point this at the operator SSO console / real store.
const baseURL = process.env.PW_BASE_URL || "http://localhost:3100";

export default defineConfig({
  testDir: "./e2e",
  workers: 1, // shared throwaway store: serial + reset per test = deterministic
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["github"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL, headless: true, trace: "retain-on-failure",
    // Live runs behind an egress proxy (this VM): honor env proxy.
    ...(process.env.PW_BASE_URL && process.env.https_proxy
      ? { proxy: (() => { const u = new URL(process.env.https_proxy!);
          return { server: `${u.protocol}//${u.host}`,
                   username: decodeURIComponent(u.username),
                   password: decodeURIComponent(u.password) }; })() } : {}),
  },
  webServer: process.env.PW_BASE_URL
    ? undefined
    : {
        command: "npm run build && DEMO_MODE=1 npm run start",
        url: "http://localhost:3100",
        reuseExistingServer: !process.env.CI,
        timeout: 180_000,
      },
});
