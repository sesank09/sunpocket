import type { PlanResponse, Route, Site, Status } from "../api/types";
import type { Point, SunNow } from "../lib/sun";

export interface SceneProps {
  site: Site;
  plan: PlanResponse;
  minute: number;
  sun: SunNow | null;
  route: Route | null;
  chosenSeatId: string | null;
  showShadows: boolean;
}

export const COLORS = {
  sunlitGround: "#f5e3b3",
  plainGround: "#dde5ee",
  night: "#8796b3",
  shade: "#8a9bbd",
  uncertain: "#c3bfb6",
  building: "#f7f9fb",
  ink: "#16233a",
  path: "#ffffff",
  route: "#b4236a",
};

export const SEAT_COLORS: Record<Status, string> = {
  clear: "#f6b12c",
  uncertain: "#c9a96a",
  blocked: "#4a5c7e",
  night: "#16233a",
};

export const groundColor = (sun: SunNow | null, showShadows: boolean): string =>
  sun ? (showShadows ? COLORS.sunlitGround : COLORS.plainGround) : COLORS.night;

/** Shadows are drawn on one level plane, at the height of the lowest seat. */
export const seatPlane = (site: Site): number => Math.min(...site.benches.map((b) => b.seatZ));

export const routePoints = (site: Site, route: Route | null): Point[] =>
  (route?.nodes ?? []).flatMap((id): Point[] => {
    const node = site.nodes.find((n) => n.id === id);
    return node ? [[node.x, node.y]] : [];
  });
