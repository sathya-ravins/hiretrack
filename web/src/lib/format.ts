export function percent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

export function count(n: number, singular: string, plural = `${singular}s`): string {
  return `${n} ${n === 1 ? singular : plural}`;
}

const POUNDS = new Intl.NumberFormat("en-GB", {
  style: "currency",
  currency: "GBP",
  maximumFractionDigits: 0,
});

export function salaryRange(min: number | null, max: number | null): string | null {
  if (min === null && max === null) return null;
  if (min === null || max === null || min === max) return POUNDS.format((min ?? max)!);
  return `${POUNDS.format(min)} to ${POUNDS.format(max)}`;
}
