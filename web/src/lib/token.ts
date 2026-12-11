import { SignJWT } from "jose";

export const API_AUDIENCE = "hiretrack-api";
// The API refuses anything with a longer lifetime than five minutes.
const LIFETIME_SECONDS = 60;

/** A short-lived token that tells the API which user this server is acting for. */
export async function mintApiToken(
  email: string,
  secret: string,
  now = new Date(),
): Promise<string> {
  if (!secret) throw new Error("API_TOKEN_SECRET is not set");
  const issuedAt = Math.floor(now.getTime() / 1000);
  return new SignJWT({ email })
    .setProtectedHeader({ alg: "HS256" })
    .setAudience(API_AUDIENCE)
    .setIssuedAt(issuedAt)
    .setExpirationTime(issuedAt + LIFETIME_SECONDS)
    .sign(new TextEncoder().encode(secret));
}
