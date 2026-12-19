export type Status = "clear" | "uncertain" | "blocked" | "night";

export interface Building {
  id: string;
  name: string;
  xMin: number;
  xMax: number;
  yMin: number;
  yMax: number;
  heightMin: number;
  heightMax: number;
}

export interface Bench {
  id: string;
  name: string;
  x: number;
  y: number;
  seatZ: number;
  graphNodeId: string;
}

export interface PathNode {
  id: string;
  name: string;
  x: number;
  y: number;
}

export interface PathEdge {
  id: string;
  name: string;
  from: string;
  to: string;
  durationSec: number;
  stepFree: boolean | "unknown";
  open: boolean;
  bidirectional?: boolean;
}

export interface Site {
  id: string;
  name: string;
  timezone: string;
  northOrientationDeg: number;
  modelVersion: string;
  engineVersion: string;
  dataSource: "synthetic" | "measured";
  assumptions: string[];
  bounds: { xMin: number; xMax: number; yMin: number; yMax: number };
  buildings: Building[];
  nodes: PathNode[];
  benches: Bench[];
  edges: PathEdge[];
}

export interface HeightChange {
  id: string;
  heightMin: number;
  heightMax: number;
}

export interface Scenario {
  closedEdges: string[];
  buildingHeights: HeightChange[];
}

export interface PlanRequest {
  siteId: string;
  date: string;
  startNode: string;
  earliestDeparture: string;
  latestFinish: string;
  durationMin: number;
  stepFree: boolean;
}

export interface Route {
  durationSec: number;
  travelMin: number;
  nodes: string[];
  edges: string[];
}

export interface SeatPlan {
  seatId: string;
  departure: string;
  arrival: string;
  finish: string;
  stayMin: number;
  window: { start: string; end: string; minutes: number };
  route: Route;
}

export interface Segment {
  status: Status;
  buildingId: string | null;
  start: number;
  end: number;
}

export interface Baseline {
  seatId: string;
  arrival: string;
  finish: string;
  clearMin: number;
  uncertainMin: number;
  satisfiesDuration: boolean;
  route: Route;
}

export interface PlanResponse {
  status: "plan_found" | "no_feasible_plan";
  recommendation: (SeatPlan & { reasons: string[] }) | null;
  alternatives: SeatPlan[];
  rejected: { seatId: string; code: string; message: string }[];
  baseline: Baseline | null;
  sun: { minutes: number[]; azimuth: number[]; elevation: number[] };
  seats: {
    seatId: string;
    segments: Segment[];
    windows: { start: string; end: string; minutes: number }[];
  }[];
  scenarioApplied: boolean;
  modelVersion: string;
  engineVersion: string;
  cache: "hit" | "miss";
  computeMs: number;
}
