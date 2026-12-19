import { Edges, Line, OrbitControls } from "@react-three/drei";
import { Canvas } from "@react-three/fiber";
import { useEffect, useMemo } from "react";
import { CanvasTexture, SRGBColorSpace, Shape, ShapeGeometry } from "three";
import { shadowOutline, statusAt, type Point } from "../lib/sun";
import { COLORS, SEAT_COLORS, groundColor, routePoints, seatPlane, type SceneProps } from "./common";

/** Heights of the flat layers, in metres, so they stack without flickering. */
const LAYER = { uncertain: 0.05, shade: 0.1, path: 0.15, route: 0.25 };

/** Share of the view's height taken by a label, roughly. */
const LABEL_SIZE = 0.04;

type Position = [number, number, number];

/** Site x, y, up becomes three.js x, up, -z. */
const place = (x: number, y: number, up: number): Position => [x, up, -y];

function FlatShape({ outline, color, up }: { outline: Point[]; color: string; up: number }) {
  const geometry = useMemo(() => {
    const shape = new Shape();
    outline.forEach(([x, y], i) => (i ? shape.lineTo(x, y) : shape.moveTo(x, y)));
    return new ShapeGeometry(shape);
  }, [outline]);
  useEffect(() => () => geometry.dispose(), [geometry]);
  return (
    <mesh geometry={geometry} rotation-x={-Math.PI / 2} position-y={up}>
      <meshBasicMaterial color={color} />
    </mesh>
  );
}

/** A name drawn to a texture, so it always faces the viewer and stays one size on screen. */
function Label({ text, strong, up }: { text: string; strong: boolean; up: number }) {
  const { texture, shape } = useMemo(() => {
    const font = `${strong ? 700 : 500} 44px "Atkinson Hyperlegible Next Variable", sans-serif`;
    const canvas = document.createElement("canvas");
    const pen = canvas.getContext("2d")!;
    pen.font = font;
    canvas.width = Math.ceil(pen.measureText(text).width) + 40;
    canvas.height = 68;
    // Resizing a canvas clears its settings, so the font is set again.
    pen.font = font;
    pen.fillStyle = strong ? COLORS.route : "#ffffff";
    pen.beginPath();
    pen.roundRect(0, 0, canvas.width, canvas.height, 14);
    pen.fill();
    pen.fillStyle = strong ? "#ffffff" : COLORS.ink;
    pen.textAlign = "center";
    pen.textBaseline = "middle";
    pen.fillText(text, canvas.width / 2, canvas.height / 2 + 2);
    const drawn = new CanvasTexture(canvas);
    drawn.colorSpace = SRGBColorSpace;
    return { texture: drawn, shape: canvas.width / canvas.height };
  }, [text, strong]);
  useEffect(() => () => texture.dispose(), [texture]);
  return (
    <sprite position-y={up} scale={[LABEL_SIZE * shape, LABEL_SIZE, 1]} renderOrder={10}>
      <spriteMaterial map={texture} sizeAttenuation={false} depthTest={false} transparent />
    </sprite>
  );
}

export default function CourtyardScene(props: SceneProps) {
  const { site, plan, minute, sun, route, chosenSeatId, showShadows } = props;
  const { xMin, xMax, yMin, yMax } = site.bounds;
  const centre = place((xMin + xMax) / 2, (yMin + yMax) / 2, 0);
  const span = Math.max(xMax - xMin, yMax - yMin);
  const plane = seatPlane(site);
  const nodes = new Map(site.nodes.map((n) => [n.id, n]));
  const walk = routePoints(site, route).map(([x, y]) => place(x, y, LAYER.route));
  const [towardX, towardY, towardUp] = sun?.toward ?? [0, 0, 1];

  return (
    <Canvas
      // Draw only when something changes, and show the palette without tone mapping.
      frameloop="demand"
      flat
      dpr={[1, 2]}
      camera={{
        position: [centre[0] + span * 0.35, span * 1.05, centre[2] + span * 1.05],
        fov: 42,
        near: 1,
        far: 2000,
      }}
    >
      <color attach="background" args={[sun ? "#d5e0ec" : "#2a3854"]} />
      <ambientLight intensity={sun ? 1.9 : 0.8} />
      {/* The light aims at the origin, so its position is simply the direction of the sun. */}
      <directionalLight
        position={place(towardX * 200, towardY * 200, towardUp * 200)}
        intensity={sun ? 1.6 : 0}
        color="#ffe2a6"
      />
      <mesh rotation-x={-Math.PI / 2} position={centre}>
        <planeGeometry args={[1600, 1600]} />
        <meshBasicMaterial color={groundColor(sun, showShadows)} />
      </mesh>

      {sun &&
        showShadows &&
        (["uncertain", "shade"] as const).flatMap((kind) =>
          site.buildings.map((b) => {
            const height = kind === "shade" ? b.heightMin : b.heightMax;
            const outline = shadowOutline(b, height, sun, plane);
            return outline.length ? (
              <FlatShape key={`${kind}-${b.id}`} outline={outline} color={COLORS[kind]} up={LAYER[kind]} />
            ) : null;
          }),
        )}

      {site.edges.map((e) => {
        const a = nodes.get(e.from)!;
        const b = nodes.get(e.to)!;
        return (
          <Line
            key={`${e.id}-${e.open}`}
            points={[place(a.x, a.y, LAYER.path), place(b.x, b.y, LAYER.path)]}
            color={e.open ? COLORS.path : COLORS.ink}
            lineWidth={e.open ? 4 : 2}
            dashed={!e.open || e.stepFree !== true}
            dashSize={1}
            gapSize={0.8}
          />
        );
      })}
      {walk.length > 1 && <Line points={walk} color={COLORS.route} lineWidth={6} />}

      {site.buildings.map((b) => {
        const width = b.xMax - b.xMin;
        const depth = b.yMax - b.yMin;
        const x = (b.xMin + b.xMax) / 2;
        const y = (b.yMin + b.yMax) / 2;
        return (
          <group key={b.id}>
            <mesh position={place(x, y, b.heightMin / 2)}>
              <boxGeometry args={[width, b.heightMin, depth]} />
              <meshLambertMaterial color={COLORS.building} />
            </mesh>
            <mesh position={place(x, y, b.heightMax / 2)}>
              <boxGeometry args={[width, b.heightMax, depth]} />
              <meshBasicMaterial transparent opacity={0} depthWrite={false} />
              <Edges color={COLORS.ink} />
            </mesh>
          </group>
        );
      })}

      {site.benches.map((b) => {
        const segments = plan.seats.find((s) => s.seatId === b.id)?.segments ?? [];
        return (
          <group key={b.id} position={place(b.x, b.y, 0)}>
            <mesh position-y={b.seatZ / 2}>
              <boxGeometry args={[2.4, b.seatZ, 1.2]} />
              <meshBasicMaterial color={SEAT_COLORS[statusAt(segments, minute)]} />
            </mesh>
            <Label text={b.name} strong={b.id === chosenSeatId} up={3.6} />
          </group>
        );
      })}
      {/* No wheel zoom: it would trap people who are scrolling the page. */}
      <OrbitControls
        target={centre}
        maxPolarAngle={Math.PI / 2.1}
        enablePan={false}
        enableZoom={false}
        enableDamping={false}
      />
    </Canvas>
  );
}
