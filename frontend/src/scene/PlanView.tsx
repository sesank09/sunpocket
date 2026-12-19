import { useMemo } from "react";
import { shadowOutline, statusAt, type Point } from "../lib/sun";
import { COLORS, SEAT_COLORS, groundColor, routePoints, seatPlane, type SceneProps } from "./common";

const MARGIN = 4;

const svgPoints = (points: Point[]) => points.map(([x, y]) => `${x},${-y}`).join(" ");

/** Overhead drawing. Site +y is up the page, so y is flipped for SVG. */
export function PlanView({ site, plan, minute, sun, route, chosenSeatId, showShadows }: SceneProps) {
  const frame = useMemo(() => {
    const boxes = [site.bounds, ...site.buildings];
    const xMin = Math.min(...boxes.map((b) => b.xMin)) - MARGIN;
    const xMax = Math.max(...boxes.map((b) => b.xMax)) + MARGIN;
    const yMin = Math.min(...boxes.map((b) => b.yMin)) - MARGIN;
    const yMax = Math.max(...boxes.map((b) => b.yMax)) + MARGIN;
    return { x: xMin, y: -yMax, width: xMax - xMin, height: yMax - yMin };
  }, [site]);

  const nodes = new Map(site.nodes.map((n) => [n.id, n]));
  const plane = seatPlane(site);
  const walk = routePoints(site, route);
  const start = walk[0];

  return (
    <svg
      className="plan-view"
      viewBox={`${frame.x} ${frame.y} ${frame.width} ${frame.height}`}
      role="img"
      aria-label={`Overhead plan of ${site.name}. The seat list below gives the same information in words.`}
    >
      <defs>
        <pattern id="unsure" width="2" height="2" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <rect width="2" height="2" fill={COLORS.sunlitGround} />
          <rect width="0.9" height="2" fill={COLORS.shade} />
        </pattern>
      </defs>
      {/* Wider than the view box, so the ground fills the frame at any shape. */}
      <rect
        x={frame.x - 500}
        y={frame.y - 500}
        width={frame.width + 1000}
        height={frame.height + 1000}
        fill={groundColor(sun, showShadows)}
      />
      {sun &&
        showShadows &&
        (["heightMax", "heightMin"] as const).map((height) => (
          <g key={height} fill={height === "heightMax" ? "url(#unsure)" : COLORS.shade}>
            {site.buildings.map((b) => (
              <polygon key={b.id} points={svgPoints(shadowOutline(b, b[height], sun, plane))} />
            ))}
          </g>
        ))}

      {site.edges.map((e) => {
        const a = nodes.get(e.from)!;
        const b = nodes.get(e.to)!;
        const kind = !e.open ? "closed" : e.stepFree === true ? "free" : "limited";
        return (
          <g key={e.id} className={`edge edge-${kind}`}>
            <line x1={a.x} y1={-a.y} x2={b.x} y2={-b.y} />
            {kind === "closed" && (
              <text x={(a.x + b.x) / 2} y={-(a.y + b.y) / 2}>
                ×
              </text>
            )}
          </g>
        );
      })}

      <polyline className="route" points={svgPoints(walk)} />
      {start && <circle className="route-start" cx={start[0]} cy={-start[1]} r="1.3" />}

      {site.buildings.map((b) => (
        <g key={b.id}>
          <rect
            className="building"
            x={b.xMin}
            y={-b.yMax}
            width={b.xMax - b.xMin}
            height={b.yMax - b.yMin}
          />
          {/* A name wider than its building goes underneath it. */}
          <text
            className="building-name"
            x={(b.xMin + b.xMax) / 2}
            y={b.xMax - b.xMin < b.name.length ? -b.yMin + 1.9 : -(b.yMin + b.yMax) / 2}
          >
            {b.name}
          </text>
        </g>
      ))}

      {site.benches.map((b) => {
        const segments = plan.seats.find((s) => s.seatId === b.id)?.segments ?? [];
        const chosen = b.id === chosenSeatId;
        return (
          <g key={b.id}>
            {chosen && <circle className="seat-ring" cx={b.x} cy={-b.y} r="2.6" />}
            <circle className="seat" cx={b.x} cy={-b.y} r="1.5" fill={SEAT_COLORS[statusAt(segments, minute)]} />
            <text className={chosen ? "seat-name chosen" : "seat-name"} x={b.x} y={-b.y - 4.2}>
              {b.name}
            </text>
          </g>
        );
      })}

      {site.northOrientationDeg === 0 && (
        <text className="north" x={frame.x + 3.5} y={frame.y + 5}>
          N ↑
        </text>
      )}
    </svg>
  );
}
