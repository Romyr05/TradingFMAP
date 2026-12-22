import { afterEach, beforeEach, expect, test, vi } from "vitest";

beforeEach(() => vi.resetModules());
afterEach(() => vi.unstubAllEnvs());

test("accepts a valid API_URL", async () => {
  vi.stubEnv("API_URL", "http://localhost:8000");
  expect((await import("./env")).env.API_URL).toBe("http://localhost:8000");
});

test("rejects an invalid API_URL", async () => {
  vi.stubEnv("API_URL", "not-a-url");
  await expect(import("./env")).rejects.toThrow("API_URL");
});
