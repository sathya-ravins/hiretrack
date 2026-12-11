export function percent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

export function count(n: number, singular: string, plural = `${singular}s`): string {
  return `${n} ${n === 1 ? singular : plural}`;
}
