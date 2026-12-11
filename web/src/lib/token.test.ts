import { decodeJwt, decodeProtectedHeader, jwtVerify } from "jose";
import { describe, expect, it } from "vitest";

import { API_AUDIENCE, mintApiToken } from "./token";

const SECRET = "test-only-secret-that-is-long-enough-for-hs256";

describe("mintApiToken", () => {
  it("signs the email for the API audience with a one-minute lifetime", async () => {
    const token = await mintApiToken("alice@example.com", SECRET, new Date("2026-12-11T09:00:00Z"));
    const claims = decodeJwt(token);
    expect(decodeProtectedHeader(token).alg).toBe("HS256");
    expect(claims.email).toBe("alice@example.com");
    expect(claims.aud).toBe(API_AUDIENCE);
    expect((claims.exp ?? 0) - (claims.iat ?? 0)).toBe(60);
  });

  it("verifies with the shared secret", async () => {
    const token = await mintApiToken("alice@example.com", SECRET);
    const { payload } = await jwtVerify(token, new TextEncoder().encode(SECRET), {
      audience: API_AUDIENCE,
    });
    expect(payload.email).toBe("alice@example.com");
  });

  it("refuses to sign without a secret", async () => {
    await expect(mintApiToken("alice@example.com", "")).rejects.toThrow("API_TOKEN_SECRET");
  });
});
