import Link from "next/link";
import { notFound } from "next/navigation";

import { addStageEvent, attachJobPost, deleteApplication } from "@/app/actions";
import { ApiError, api } from "@/lib/api";
import { percent, salaryRange } from "@/lib/format";
import { STAGE_LABELS, nextStages } from "@/lib/stages";
import type { ApplicationDetail, SimilarApplication, StoredJobPost } from "@/lib/types";

const REMOTE_LABELS = {
  remote: "Remote",
  hybrid: "Hybrid",
  onsite: "On site",
  unknown: "Not stated",
};

function JobPost({ post }: { post: StoredJobPost }) {
  const { parsed } = post;
  const salary = salaryRange(parsed.salary_min_gbp, parsed.salary_max_gbp);
  return (
    <>
      <table className="ledger">
        <tbody>
          <tr>
            <th scope="row">Title in the post</th>
            <td>{parsed.role_title ?? "Not found"}</td>
          </tr>
          <tr>
            <th scope="row">Location</th>
            <td>{parsed.location ?? "Not found"}</td>
          </tr>
          <tr>
            <th scope="row">Working pattern</th>
            <td>{REMOTE_LABELS[parsed.remote]}</td>
          </tr>
          <tr>
            <th scope="row">Salary</th>
            <td>{salary ?? "Not stated"}</td>
          </tr>
          <tr>
            <th scope="row">Skills</th>
            <td>{parsed.skills.length ? parsed.skills.join(", ") : "None recognised"}</td>
          </tr>
        </tbody>
      </table>
      <p className="meta">
        Read by the {post.parser} parser
        {post.fallback_reason && ` after the model failed (${post.fallback_reason})`}.
      </p>
    </>
  );
}

async function load(id: string): Promise<ApplicationDetail> {
  try {
    return await api<ApplicationDetail>(`/applications/${id}`);
  } catch (error) {
    // 422 covers an id that is not a UUID at all.
    if (error instanceof ApiError && (error.status === 404 || error.status === 422)) notFound();
    throw error;
  }
}

export default async function ApplicationPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ error?: string }>;
}) {
  const [{ id }, { error }] = await Promise.all([params, searchParams]);
  const application = await load(id);
  const similar = application.job_post
    ? await api<SimilarApplication[]>(`/applications/${id}/similar`)
    : [];
  const choices = nextStages(application.stage);
  const today = new Date().toISOString().slice(0, 10);

  return (
    <section className="ruled">
      <p>
        <Link href="/">← Board</Link>
      </p>
      <h1>
        {application.company.name}: {application.role_title}
      </h1>
      <p>
        <span className="stamp" data-stage={application.stage}>
          {STAGE_LABELS[application.stage]}
        </span>
      </p>

      <h2>History</h2>
      <ol className="timeline">
        {application.events.map((event) => (
          <li key={event.id}>
            <time dateTime={event.occurred_on}>{event.occurred_on}</time>
            <span>{STAGE_LABELS[event.stage]}</span>
            <span>{event.note}</span>
          </li>
        ))}
      </ol>

      {error && (
        <p className="notice" role="alert">
          {error}
        </p>
      )}
      {choices.length > 0 && (
        <form className="sheet" action={addStageEvent.bind(null, application.id)}>
          <h2>Record what happened</h2>
          <label>
            Stage
            <select name="stage" defaultValue={choices[0]}>
              {choices.map((stage) => (
                <option key={stage} value={stage}>
                  {STAGE_LABELS[stage]}
                </option>
              ))}
            </select>
          </label>
          <label>
            On
            <input
              name="occurred_on"
              type="date"
              required
              defaultValue={today}
              min={application.stage_on}
              max={today}
            />
          </label>
          <label>
            Note
            <input name="note" maxLength={2000} />
          </label>
          <button type="submit">Add to history</button>
        </form>
      )}

      <h2>Job post</h2>
      {application.job_post && <JobPost post={application.job_post} />}
      {similar.length > 0 && (
        <>
          <h3>Applications with similar posts</h3>
          <table className="ledger">
            <thead>
              <tr>
                <th scope="col">Company</th>
                <th scope="col">Role</th>
                <th scope="col">CV sent</th>
                <th scope="col">Similarity</th>
              </tr>
            </thead>
            <tbody>
              {similar.map((other) => (
                <tr key={other.id}>
                  <td>
                    <Link href={`/applications/${other.id}`}>{other.company}</Link>
                  </td>
                  <td>{other.role_title}</td>
                  <td>{other.cv_label ?? "Not recorded"}</td>
                  <td>{percent(other.similarity)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
      <form className="sheet" action={attachJobPost.bind(null, application.id)}>
        <label>
          {application.job_post ? "Replace the job post" : "Paste the job post"}
          <textarea
            name="text"
            required
            minLength={20}
            maxLength={50000}
            defaultValue={application.job_post?.text}
          />
        </label>
        <button type="submit">Read job post</button>
      </form>

      <form action={deleteApplication.bind(null, application.id)}>
        <button type="submit" className="quiet">
          Delete this application
        </button>
      </form>
    </section>
  );
}
