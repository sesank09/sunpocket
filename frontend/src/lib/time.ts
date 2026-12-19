import type { PlanRequest, PlanResponse } from "../api/types";

export const toMinutes = (clock: string): number =>
  Number(clock.slice(0, 2)) * 60 + Number(clock.slice(3, 5));

export const toClock = (minute: number): string =>
  `${String(Math.floor(minute / 60)).padStart(2, "0")}:${String(minute % 60).padStart(2, "0")}`;

export interface TimeSpan {
  start: number;
  end: number;
}

/** Whole hours covering daylight and the requested visit, so every chart shares one axis. */
export function dayAxis(sun: PlanResponse["sun"], request: PlanRequest): TimeSpan {
  const earliest = toMinutes(request.earliestDeparture);
  const latest = toMinutes(request.latestFinish);
  const start = Math.min(sun.minutes[0] ?? earliest, earliest);
  const end = Math.max(sun.minutes.at(-1) ?? latest, latest);
  return { start: Math.floor(start / 60) * 60, end: Math.min(1440, Math.ceil(end / 60) * 60) };
}

export const percent = (minute: number, axis: TimeSpan): number =>
  ((minute - axis.start) / (axis.end - axis.start)) * 100;
