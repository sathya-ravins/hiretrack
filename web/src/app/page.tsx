import Link from "next/link";

import { api } from "@/lib/api";
import { count } from "@/lib/format";
import { BOARD_COLUMNS, STAGE_LABELS, daysWaiting, groupByColumn } from "@/lib/stages";
import type { ApplicationSummary } from "@/lib/types";

function todayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

function Card({ application, today }: { application: ApplicationSummary; today: string }) {
  const waiting = daysWaiting(application, today);
  return (
    <li className="card">
      <h3>
        <Link href={`/applications/${application.id}`}>{application.company.name}</Link>
      </h3>
      <p className="meta">{application.role_title}</p>
      <p className="meta">
        <span className="stamp" data-stage={application.stage}>
          {STAGE_LABELS[application.stage]}
        </span>{" "}
        {waiting !== null && <>{count(waiting, "day")} waiting</>}
      </p>
    </li>
  );
}

export default async function BoardPage() {
  const applications = await api<ApplicationSummary[]>("/applications");
  const columns = groupByColumn(applications);
  const today = todayIso();

  return (
    <>
      <h1>Applications</h1>
      {applications.length === 0 ? (
        <p className="lede">
          Nothing tracked yet. <Link href="/applications/new">Add the first application</Link>.
        </p>
      ) : (
        <div className="board">
          {BOARD_COLUMNS.map((column) => {
            const cards = columns.get(column.key) ?? [];
            return (
              <section key={column.key} className="column" aria-labelledby={`col-${column.key}`}>
                <h2 id={`col-${column.key}`}>
                  {column.title} <span className="count">{cards.length}</span>
                </h2>
                <ul className="cards">
                  {cards.map((application) => (
                    <Card key={application.id} application={application} today={today} />
                  ))}
                </ul>
              </section>
            );
          })}
        </div>
      )}
    </>
  );
}
