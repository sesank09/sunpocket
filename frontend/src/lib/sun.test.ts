import { describe, expect, it } from "vitest";
import siteJson from "../../../data/demo-courtyard.json";
import planJson from "../../../data/sample-plan-response.json";
import type { Building, PlanRequest, PlanResponse, Site } from "../api/types";
import { compass, contains, shadowOutline, statusAt, sunAt } from "./sun";
import { dayAxis, percent, toClock, toMinutes } from "./time";

const site = siteJson as unknown as Site;
const plan = planJson as unknown as PlanResponse;

describe("drawn shadows", () => {
  it("agree with the planner for every seat, every minute of the day", () => {
    let checked = 0;
    for (const seat of plan.seats) {
      const bench = site.benches.find((b) => b.id === seat.seatId)!;
      for (const minute of plan.sun.minutes) {
        const sun = sunAt(plan.sun, minute, site.northOrientationDeg)!;
        const covered = (key: "heightMin" | "heightMax") =>
          site.buildings.some((b) =>
            contains(shadowOutline(b, b[key], sun, bench.seatZ), [bench.x, bench.y]),
          );
        const drawn = covered("heightMin") ? "blocked" : covered("heightMax") ? "uncertain" : "clear";
        expect(drawn, `${seat.seatId} at ${toClock(minute)}`).toBe(statusAt(seat.segments, minute));
        checked++;
      }
    }
    expect(checked).toBeGreaterThan(3000);
  });

  it("have the analytic length for a 10 m box at 30 degrees", () => {
    const box = { xMin: 0, xMax: 1, yMin: 0, yMax: 1 } as Building;
    const toward: [number, number, number] = [0, -Math.cos(Math.PI / 6), Math.sin(Math.PI / 6)];
    const outline = shadowOutline(box, 10, { azimuth: 180, elevation: 30, toward }, 0);
    expect(Math.max(...outline.map((p) => p[1])) - 1).toBeCloseTo(17.32, 2);
  });

  it("vanish when the box is below the drawing plane", () => {
    const sun = sunAt(plan.sun, 600, 0)!;
    expect(shadowOutline(site.buildings[0]!, 0.5, sun, 0.8)).toEqual([]);
  });
});

describe("sun and time helpers", () => {
  it("report no sun outside daylight", () => {
    expect(sunAt(plan.sun, 0, 0)).toBeNull();
    expect(sunAt(plan.sun, 1439, 0)).toBeNull();
    expect(sunAt({ minutes: [], azimuth: [], elevation: [] }, 600, 0)).toBeNull();
  });

  it("round trip clock times", () => {
    expect(toMinutes("09:05")).toBe(545);
    expect(toClock(545)).toBe("09:05");
  });

  it("build one axis that covers daylight and the visit", () => {
    const visit = { earliestDeparture: "05:30", latestFinish: "11:00" } as PlanRequest;
    const axis = dayAxis(plan.sun, visit);
    expect(axis).toEqual({ start: 300, end: 1080 });
    expect(percent(690, axis)).toBe(50);
  });

  it("name compass directions, wrapping at north", () => {
    expect([compass(0), compass(132), compass(350)]).toEqual(["north", "south-east", "north"]);
  });
});
