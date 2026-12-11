import { createApplication } from "@/app/actions";
import { api } from "@/lib/api";
import type { Company, CvVersionSummary } from "@/lib/types";

export default async function NewApplicationPage({
  searchParams,
}: {
  searchParams: Promise<{ error?: string }>;
}) {
  const [{ error }, companies, cvVersions] = await Promise.all([
    searchParams,
    api<Company[]>("/companies"),
    api<CvVersionSummary[]>("/cv-versions"),
  ]);
  const today = new Date().toISOString().slice(0, 10);

  return (
    <section className="ruled">
      <h1>New application</h1>
      {error && (
        <p className="notice" role="alert">
          {error}
        </p>
      )}
      <form className="sheet" action={createApplication}>
        <fieldset>
          <legend>Company</legend>
          <label>
            Company
            <select name="company_id" defaultValue={companies.length ? companies[0]?.id : "new"}>
              {companies.map((company) => (
                <option key={company.id} value={company.id}>
                  {company.name}
                </option>
              ))}
              <option value="new">A new company…</option>
            </select>
          </label>
          <label>
            New company name <span className="meta">(only if “A new company” is chosen)</span>
            <input name="company_name" maxLength={200} />
          </label>
          <label>
            Size
            <select name="company_size" defaultValue="small">
              <option value="startup">Startup (under 50)</option>
              <option value="small">Small (50 to 249)</option>
              <option value="medium">Medium (250 to 999)</option>
              <option value="large">Large (1,000 or more)</option>
            </select>
          </label>
        </fieldset>
        <label>
          Role
          <input name="role_title" required maxLength={200} />
        </label>
        <label>
          Applied on
          <input name="applied_on" type="date" required defaultValue={today} max={today} />
        </label>
        <label>
          CV version sent
          <select name="cv_version_id" defaultValue="">
            <option value="">Not recorded</option>
            {cvVersions.map((version) => (
              <option key={version.id} value={version.id}>
                {version.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Where you found it
          <input name="source" maxLength={120} placeholder="LinkedIn, referral, company site" />
        </label>
        <button type="submit">Save application</button>
      </form>
    </section>
  );
}
