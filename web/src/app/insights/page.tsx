import { api } from "@/lib/api";
import { bandPath, stepPath } from "@/lib/curve";
import { count, percent } from "@/lib/format";
import { STAGE_LABELS } from "@/lib/stages";
import type { GhostingCurve, GhostingReport } from "@/lib/types";

const GROUP_LABELS: Record<string, string> = {
  all: "All companies",
  startup: "Startups (under 50)",
  small: "Small (50 to 249)",
  medium: "Medium (250 to 999)",
  large: "Large (1,000 or more)",
};

const WIDTH = 560;
const HEIGHT = 240;
const PAD = { left: 48, right: 16, top: 12, bottom: 36 };

function Chart({ curve, waited }: { curve: GhostingCurve; waited: number | null }) {
  const points = curve.points ?? [];
  const lastDay = Math.max(...points.map((p) => p.day), waited ?? 0, 1);
  const x = (day: number) => PAD.left + (day / lastDay) * (WIDTH - PAD.left - PAD.right);
  const y = (share: number) => PAD.top + (1 - share) * (HEIGHT - PAD.top - PAD.bottom);
  const ticks = [0, 0.25, 0.5, 0.75, 1];
  const dayTicks = [0, Math.round(lastDay / 2), lastDay];

  return (
    <svg
      viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
      width="100%"
      style={{ maxWidth: WIDTH }}
      role="img"
      aria-label={`Share still waiting for a reply by days since the stage began. Median wait: ${curve.median_days === null ? "not reached" : count(curve.median_days, "day")}.`}
    >
      {ticks.map((t) => (
        <g key={t}>
          <line x1={PAD.left} x2={WIDTH - PAD.right} y1={y(t)} y2={y(t)} stroke="var(--rule)" />
          <text x={PAD.left - 6} y={y(t) + 4} textAnchor="end" fontSize={12} fill="var(--ink-soft)">
            {percent(t)}
          </text>
        </g>
      ))}
      {dayTicks.map((d) => (
        <text
          key={d}
          x={x(d)}
          y={HEIGHT - 16}
          textAnchor="middle"
          fontSize={12}
          fill="var(--ink-soft)"
        >
          {d}
        </text>
      ))}
      <text
        x={WIDTH - PAD.right}
        y={HEIGHT - 2}
        textAnchor="end"
        fontSize={12}
        fill="var(--ink-soft)"
      >
        days waiting
      </text>
      <path d={bandPath(points, x, y, lastDay)} fill="var(--stamp-applied)" opacity={0.15} />
      <path
        d={stepPath(points, (p) => p.still_waiting, x, y, lastDay)}
        fill="none"
        stroke="var(--ink)"
        strokeWidth={2}
      />
      {waited !== null && waited <= lastDay && (
        <g>
          <line
            x1={x(waited)}
            x2={x(waited)}
            y1={PAD.top}
            y2={HEIGHT - PAD.bottom}
            stroke="var(--stamp-rejected)"
            strokeDasharray="4 3"
          />
          <text x={x(waited) + 4} y={PAD.top + 12} fontSize={12} fill="var(--stamp-rejected)">
            you: day {waited}
          </text>
        </g>
      )}
    </svg>
  );
}

function Summary({ curve }: { curve: GhostingCurve }) {
  const forecast = curve.forecast;
  return (
    <>
      <p className="meta">
        {count(curve.applications, "application")}, {count(curve.replies, "reply", "replies")}.
        {curve.median_days !== null
          ? ` Half had a reply within ${count(curve.median_days, "day")}.`
          : " Fewer than half have had a reply, so there is no median yet."}
      </p>
      {forecast &&
        (forecast.reply_chance !== null ? (
          <p>
            After {count(forecast.waited_days, "day")} with no reply, the chance of one in the next{" "}
            {forecast.horizon_days} days is <strong>{percent(forecast.reply_chance)}</strong>.
          </p>
        ) : (
          <p>
            No forecast for day {forecast.waited_days}: the history does not yet reach{" "}
            {forecast.waited_days + forecast.horizon_days} days.
          </p>
        ))}
    </>
  );
}

export default async function InsightsPage({
  searchParams,
}: {
  searchParams: Promise<{ stage?: string; waited?: string }>;
}) {
  const { stage = "applied", waited } = await searchParams;
  const waitedDays = waited && /^\d{1,3}$/.test(waited) ? Number(waited) : null;
  const query = new URLSearchParams({ stage });
  if (waitedDays !== null) query.set("waited_days", String(waitedDays));
  const report = await api<GhostingReport>(`/insights/ghosting?${query}`);

  return (
    <section>
      <h1>When do they go quiet?</h1>
      <p className="lede">
        Each curve is the share of your applications still waiting for a reply after a given number
        of days, with its 95% interval. Applications still open count for as long as they have
        waited and no further, so they do not drag the estimate down. Curves need{" "}
        {report.min_applications} applications and {report.min_replies} replies.
      </p>
      <form className="sheet" method="get">
        <label>
          Waiting since
          <select name="stage" defaultValue={report.stage}>
            {(["applied", "screening", "interview"] as const).map((s) => (
              <option key={s} value={s}>
                {STAGE_LABELS[s]}
              </option>
            ))}
          </select>
        </label>
        <label>
          Days you have waited so far
          <input name="waited" type="number" min={0} max={365} defaultValue={waitedDays ?? ""} />
        </label>
        <button type="submit">Show</button>
      </form>
      {report.curves.map((curve) => (
        <article key={curve.group} className="curve">
          <h2>{GROUP_LABELS[curve.group] ?? curve.group}</h2>
          {curve.points ? (
            <>
              <Chart curve={curve} waited={waitedDays} />
              <Summary curve={curve} />
            </>
          ) : (
            <p className="meta">Not enough history yet: {curve.reason}.</p>
          )}
        </article>
      ))}
    </section>
  );
}
