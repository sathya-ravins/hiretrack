import "server-only";

import { redirect } from "next/navigation";

import { auth } from "@/auth";

import { mintApiToken } from "./token";

const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly detail: string,
  ) {
    super(`API ${status}: ${detail}`);
  }
}

export async function requireEmail(): Promise<string> {
  const session = await auth();
  const email = session?.user?.email;
  if (!email) redirect("/signin");
  return email;
}

/** Calls the API as the signed-in user. Runs only on the server. */
export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const email = await requireEmail();
  const token = await mintApiToken(email, process.env.API_TOKEN_SECRET ?? "");
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      ...init.headers,
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
    },
    cache: "no-store",
  });
  if (!response.ok) {
    const body = (await response.json().catch(() => ({}))) as { detail?: unknown };
    const detail = typeof body.detail === "string" ? body.detail : response.statusText;
    throw new ApiError(response.status, detail);
  }
  return (response.status === 204 ? undefined : await response.json()) as T;
}
