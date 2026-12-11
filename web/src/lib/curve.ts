import type { CurvePoint } from "./types";

type Scale = (value: number) => number;

/**
 * SVG path for a Kaplan-Meier step curve. The estimate is flat between reply days
 * and drops at each one, so it is drawn as horizontal-then-vertical steps, never as
 * straight lines between points.
 */
export function stepPath(
  points: CurvePoint[],
  pick: (p: CurvePoint) => number,
  x: Scale,
  y: Scale,
  lastDay: number,
): string {
  if (points.length === 0) return "";
  const [first, ...rest] = points;
  let path = `M${x(first!.day)},${y(pick(first!))}`;
  let previous = first!;
  for (const point of rest) {
    path += ` H${x(point.day)} V${y(pick(point))}`;
    previous = point;
  }
  return `${path} H${x(Math.max(lastDay, previous.day))}`;
}

/**
 * Closed SVG path for the confidence band: the upper bound stepped left to right,
 * then the lower bound stepped back right to left. Going backwards the steps turn
 * vertical-then-horizontal so each flat run keeps the value it has going forwards.
 */
export function bandPath(points: CurvePoint[], x: Scale, y: Scale, lastDay: number): string {
  if (points.length === 0) return "";
  const upper = stepPath(points, (p) => p.high, x, y, lastDay);
  const last = points[points.length - 1]!;
  let lower = ` L${x(Math.max(lastDay, last.day))},${y(last.low)} H${x(last.day)}`;
  for (let i = points.length - 1; i > 0; i -= 1) {
    const earlier = points[i - 1]!;
    lower += ` V${y(earlier.low)} H${x(earlier.day)}`;
  }
  return `${upper}${lower} Z`;
}
