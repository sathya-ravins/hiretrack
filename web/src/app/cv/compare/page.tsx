import Link from "next/link";
import { notFound } from "next/navigation";

import { ApiError, api } from "@/lib/api";
import { count } from "@/lib/format";
import type { CvComparison } from "@/lib/types";

export default async function ComparePage({
  searchParams,
}: {
  searchParams: Promise<{ base?: string; head?: string }>;
}) {
  const { base, head } = await searchParams;
  if (!base || !head) notFound();
  let comparison: CvComparison;
  try {
    comparison = await api<CvComparison>(
      `/cv-versions/compare?${new URLSearchParams({ base, head })}`,
    );
  } catch (error) {
    if (error instanceof ApiError && (error.status === 404 || error.status === 422)) notFound();
    throw error;
  }

  return (
    <section>
      <p>
        <Link href="/cv">← CV versions</Link>
      </p>
      <h1>
        {comparison.base.label} → {comparison.head.label}
      </h1>
      <p className="lede">
        {count(comparison.words_added, "word")} added, {comparison.words_removed} removed.
        Struck-through text was in {comparison.base.label}; underlined text is new in{" "}
        {comparison.head.label}.
      </p>
      <div className="diff">
        {comparison.segments.map((segment, index) =>
          segment.op === "equal" ? (
            <span key={index}>{segment.text}</span>
          ) : segment.op === "delete" ? (
            <del key={index}>{segment.text}</del>
          ) : (
            <ins key={index}>{segment.text}</ins>
          ),
        )}
      </div>
    </section>
  );
}
