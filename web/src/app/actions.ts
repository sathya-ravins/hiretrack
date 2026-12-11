"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { ApiError, api } from "@/lib/api";
import type { ApplicationDetail, Company } from "@/lib/types";

function field(form: FormData, name: string): string {
  return String(form.get(name) ?? "").trim();
}

function optional(form: FormData, name: string): string | null {
  return field(form, name) || null;
}

function backWithError(path: string, error: unknown): never {
  if (!(error instanceof ApiError) || error.status >= 500) throw error;
  redirect(`${path}?error=${encodeURIComponent(error.detail)}`);
}

export async function createApplication(form: FormData): Promise<void> {
  let created: ApplicationDetail;
  try {
    let companyId = field(form, "company_id");
    if (companyId === "new") {
      const company = await api<Company>("/companies", {
        method: "POST",
        body: JSON.stringify({
          name: field(form, "company_name"),
          size: field(form, "company_size"),
        }),
      });
      companyId = company.id;
    }
    created = await api<ApplicationDetail>("/applications", {
      method: "POST",
      body: JSON.stringify({
        company_id: companyId,
        cv_version_id: optional(form, "cv_version_id"),
        role_title: field(form, "role_title"),
        applied_on: field(form, "applied_on"),
        source: optional(form, "source"),
      }),
    });
  } catch (error) {
    backWithError("/applications/new", error);
  }
  revalidatePath("/");
  redirect(`/applications/${created.id}`);
}

export async function addStageEvent(applicationId: string, form: FormData): Promise<void> {
  const path = `/applications/${applicationId}`;
  try {
    await api<ApplicationDetail>(`${path}/events`, {
      method: "POST",
      body: JSON.stringify({
        stage: field(form, "stage"),
        occurred_on: field(form, "occurred_on"),
        note: optional(form, "note"),
      }),
    });
  } catch (error) {
    backWithError(path, error);
  }
  revalidatePath(path);
  revalidatePath("/");
  redirect(path);
}

export async function deleteApplication(applicationId: string): Promise<void> {
  await api<void>(`/applications/${applicationId}`, { method: "DELETE" });
  revalidatePath("/");
  redirect("/");
}

export async function createCvVersion(form: FormData): Promise<void> {
  try {
    await api("/cv-versions", {
      method: "POST",
      body: JSON.stringify({ label: field(form, "label"), body: String(form.get("body") ?? "") }),
    });
  } catch (error) {
    backWithError("/cv", error);
  }
  revalidatePath("/cv");
  redirect("/cv");
}

export async function attachJobPost(applicationId: string, form: FormData): Promise<void> {
  const path = `/applications/${applicationId}`;
  try {
    await api(`${path}/job-post`, {
      method: "PUT",
      body: JSON.stringify({ text: String(form.get("text") ?? "") }),
    });
  } catch (error) {
    backWithError(path, error);
  }
  revalidatePath(path);
  redirect(path);
}
