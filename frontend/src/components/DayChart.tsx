import type { PlanRequest, PlanResponse, SeatPlan, Site, Status } from "../api/types";
import { statusAt } from "../lib/sun";
import { percent, toClock, toMinutes, type TimeSpan } from "../lib/time";

interface Props {
  site: Site;
  plan: PlanResponse;
  request: PlanRequest;
  axis: TimeSpan;
  minute: number;
  selectedId: string | null;
  onMinute: (minute: number) => void;
  onSelect: (seatId: string) => void;
}

const STATUS_WORD: Record<Status, string> = {
  clear: "clear sun",
  uncertain: "uncertain",
  blocked: "in shade",
  night: "sun is down",
};

/** One time axis shared by the slider and every seat, so one line crosses them all. */
export function DayChart({ site, plan, request, axis, minute, selectedId, onMinute, onSelect }: Props) {
  const fits = [plan.recommendation, ...plan.alternatives].filter((p): p is SeatPlan => p !== null);
  const rows = [
    ...fits.map((fit) => ({ seatId: fit.seatId, fit, note: "" })),
    ...plan.rejected.map((r) => ({ seatId: r.seatId, fit: null, note: r.message })),
  ];
  const span = (from: number, to: number) => {
    const left = percent(from, axis);
    return { left: `${left}%`, width: `${percent(to, axis) - left}%` };
  };
  const step = axis.end - axis.start > 14 * 60 ? 240 : 120;
  const ticks: number[] = [];
  for (let t = Math.ceil(axis.start / step) * step; t <= axis.end; t += step) ticks.push(t);

  return (
    <section className="day" aria-labelledby="day-title">
      <h2 id="day-title">Every seat through the day</h2>
      <div className="row axis-row">
        <label htmlFor="time" className="row-name">
          Time <output htmlFor="time">{toClock(minute)}</output>
        </label>
        <div className="track slider-track">
          <i className="visit" style={span(toMinutes(request.earliestDeparture), toMinutes(request.latestFinish))} />
          <input
            id="time"
            type="range"
            min={axis.start}
            max={axis.end}
            step={1}
            value={minute}
            aria-valuetext={toClock(minute)}
            onChange={(e) => onMinute(Math.min(Number(e.target.value), 1439))}
          />
          <div className="ticks" aria-hidden="true">
            {ticks.map((t) => (
              <span key={t} style={{ left: `${percent(t, axis)}%` }}>
                {toClock(t)}
              </span>
            ))}
          </div>
        </div>
      </div>

      <ul className="seats">
        {rows.map(({ seatId, fit, note }) => {
          const seat = plan.seats.find((s) => s.seatId === seatId);
          const name = site.benches.find((b) => b.id === seatId)?.name ?? seatId;
          if (!seat) return null;
          const best = seatId === plan.recommendation?.seatId;
          const windows = seat.windows.map((w) => `${w.start} to ${w.end}`).join(", ");
          return (
            <li key={seatId} className={best ? "row best" : "row"}>
              <div className="row-name">
                {fit ? (
                  <button type="button" aria-pressed={selectedId === seatId} onClick={() => onSelect(seatId)}>
                    {name}
                  </button>
                ) : (
                  <strong>{name}</strong>
                )}
                <span className="seat-now">{STATUS_WORD[statusAt(seat.segments, minute)]}</span>
                <span className="visually-hidden">
                  {windows ? `Clear sun ${windows}.` : "No clear sun on this day."}
                </span>
              </div>
              <div className="track" aria-hidden="true">
                {seat.segments
                  .filter((s) => s.status !== "night" && s.end >= axis.start && s.start < axis.end)
                  .map((s) => (
                    <i
                      key={s.start}
                      className={`spell ${s.status}`}
                      style={span(Math.max(s.start, axis.start), Math.min(s.end + 1, axis.end))}
                    />
                  ))}
                {fit && <i className="stay" style={span(toMinutes(fit.arrival), toMinutes(fit.finish))} />}
                <i className="now" style={{ left: `${percent(minute, axis)}%` }} />
              </div>
              <p className="row-note">
                {fit
                  ? `${best ? "Best fit" : "Also fits"}: ${fit.arrival} to ${fit.finish}, ${fit.route.travelMin} min walk.`
                  : note}
              </p>
            </li>
          );
        })}
      </ul>
      <ul className="legend" aria-label="Key">
        <li>
          <i className="spell clear" /> Clear sun
        </li>
        <li>
          <i className="spell uncertain" /> Depends on exact building height
        </li>
        <li>
          <i className="spell blocked" /> Shade
        </li>
        <li>
          <i className="stay" /> Planned stay
        </li>
      </ul>
    </section>
  );
}
