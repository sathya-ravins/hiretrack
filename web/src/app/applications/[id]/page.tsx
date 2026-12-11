import Link from "next/link";
import { notFound } from "next/navigation";

import { addStageEvent, deleteApplication } from "@/app/actions";
import { ApiError, api } from "@/lib/api";
import { STAGE_LABELS, nextStages } from "@/lib/stages";
import type { ApplicationDetail } from "@/lib/types";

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

      <form action={deleteApplication.bind(null, application.id)}>
        <button type="submit" className="quiet">
          Delete this application
        </button>
      </form>
    </section>
  );
}
