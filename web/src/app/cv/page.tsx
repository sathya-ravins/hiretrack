import Link from "next/link";

import { createCvVersion } from "@/app/actions";
import { api } from "@/lib/api";
import { percent } from "@/lib/format";
import type { ReplyRate, ReplyRates } from "@/lib/types";

/** A 0–100% scale with the 95% interval as a bar and the observed rate as a tick. */
function IntervalBar({ rate }: { rate: ReplyRate }) {
  if (rate.rate === null || rate.low === null || rate.high === null) return null;
  const width = 160;
  const x = (value: number) => value * width;
  return (
    <svg
      width={width}
      height={14}
      viewBox={`0 0 ${width} 14`}
      role="img"
      aria-label={`Reply rate ${percent(rate.rate)}, 95% interval ${percent(rate.low)} to ${percent(rate.high)}`}
    >
      <line x1={0} x2={width} y1={7} y2={7} stroke="var(--rule)" strokeWidth={1} />
      <rect
        x={x(rate.low)}
        y={3}
        width={x(rate.high) - x(rate.low)}
        height={8}
        fill="var(--stamp-applied)"
        opacity={0.3}
      />
      <line
        x1={x(rate.rate)}
        x2={x(rate.rate)}
        y1={0}
        y2={14}
        stroke="var(--ink)"
        strokeWidth={2}
      />
    </svg>
  );
}

export default async function CvPage({
  searchParams,
}: {
  searchParams: Promise<{ error?: string }>;
}) {
  const [{ error }, rates] = await Promise.all([
    searchParams,
    api<ReplyRates>("/cv-versions/reply-rates"),
  ]);
  const versions = rates.versions;

  return (
    <section className="ruled">
      <h1>CV versions</h1>
      <p className="lede">
        Reply rate counts a reply within {rates.window_days} days, from applications that have
        either had a reply or waited that long. Rates appear once a version has {rates.min_settled}{" "}
        such applications; with fewer, the interval is too wide to compare.
      </p>

      {versions.length > 0 && (
        <table className="ledger">
          <thead>
            <tr>
              <th scope="col">Version</th>
              <th scope="col">Sent</th>
              <th scope="col">Settled</th>
              <th scope="col">Replied</th>
              <th scope="col">Reply rate (95% interval)</th>
              <th scope="col">
                <span className="visually-hidden">Interval chart</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {versions.map((row, index) => {
              const previous = versions[index - 1];
              return (
                <tr key={row.cv_version.id}>
                  <td>
                    {row.cv_version.label}
                    {previous && (
                      <>
                        {" "}
                        <Link
                          href={`/cv/compare?base=${previous.cv_version.id}&head=${row.cv_version.id}`}
                        >
                          changes since {previous.cv_version.label}
                        </Link>
                      </>
                    )}
                  </td>
                  <td>{row.sent}</td>
                  <td>{row.settled}</td>
                  <td>{row.replied}</td>
                  <td>
                    {row.rate !== null && row.low !== null && row.high !== null
                      ? `${percent(row.rate)} (${percent(row.low)} to ${percent(row.high)})`
                      : `needs ${rates.min_settled - row.settled} more`}
                  </td>
                  <td>
                    <IntervalBar rate={row} />
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}

      <h2>Add a version</h2>
      {error && (
        <p className="notice" role="alert">
          {error}
        </p>
      )}
      <form className="sheet" action={createCvVersion}>
        <label>
          Label
          <input name="label" required maxLength={80} placeholder="v3: shorter summary" />
        </label>
        <label>
          CV text
          <textarea name="body" required maxLength={50000} />
        </label>
        <button type="submit">Save version</button>
      </form>
    </section>
  );
}
