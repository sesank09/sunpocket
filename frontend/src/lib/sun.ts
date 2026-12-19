import type { Building, PlanResponse, Segment, Status } from "../api/types";

export interface SunNow {
  azimuth: number;
  elevation: number;
  /** Unit vector towards the sun: site x, site y, up. */
  toward: [number, number, number];
}

export type Point = [number, number];

/** The planner's own sun position for a minute, or null when the sun is down. */
export function sunAt(sun: PlanResponse["sun"], minute: number, northOrientationDeg: number): SunNow | null {
  const index = minute - (sun.minutes[0] ?? 0);
  const azimuth = sun.azimuth[index];
  const elevation = sun.elevation[index];
  if (azimuth === undefined || elevation === undefined || elevation <= 0) return null;
  const a = ((azimuth - northOrientationDeg) * Math.PI) / 180;
  const e = (elevation * Math.PI) / 180;
  return {
    azimuth,
    elevation,
    toward: [Math.cos(e) * Math.sin(a), Math.cos(e) * Math.cos(a), Math.sin(e)],
  };
}

export const statusAt = (segments: Segment[], minute: number): Status =>
  segments.find((s) => minute >= s.start && minute <= s.end)?.status ?? "night";

/** Near sunrise shadows run for kilometres; the drawing only needs the part nearby. */
const MAX_SHADOW_M = 400;

/** Outline of a box's shadow on the level plane at `planeZ`. */
export function shadowOutline(b: Building, height: number, sun: SunNow, planeZ: number): Point[] {
  const rise = height - planeZ;
  if (rise <= 0) return [];
  const [x, y, up] = sun.toward;
  const flat = Math.hypot(x, y);
  const reach = Math.min((rise * flat) / up, MAX_SHADOW_M);
  const dx = flat > 0 ? (-x / flat) * reach : 0;
  const dy = flat > 0 ? (-y / flat) * reach : 0;
  const corners: Point[] = [
    [b.xMin, b.yMin],
    [b.xMax, b.yMin],
    [b.xMax, b.yMax],
    [b.xMin, b.yMax],
  ];
  return convexHull([...corners, ...corners.map(([cx, cy]): Point => [cx + dx, cy + dy])]);
}

function convexHull(points: Point[]): Point[] {
  const sorted = [...points].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const half = (input: Point[]): Point[] => {
    const out: Point[] = [];
    for (const p of input) {
      while (out.length >= 2 && turn(out.at(-2)!, out.at(-1)!, p) <= 0) out.pop();
      out.push(p);
    }
    return out.slice(0, -1);
  };
  return [...half(sorted), ...half(sorted.reverse())];
}

const turn = (a: Point, b: Point, c: Point): number =>
  (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);

/** Whether a convex, counter-clockwise outline contains a point. */
export const contains = (outline: Point[], p: Point): boolean =>
  outline.length > 2 && outline.every((a, i) => turn(a, outline[(i + 1) % outline.length]!, p) >= 0);

const COMPASS = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"];

export const compass = (azimuth: number): string => COMPASS[Math.round(azimuth / 45) % 8]!;
