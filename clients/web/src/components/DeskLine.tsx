/**
 * The desk line under the top bar (design amendment 4), in every area: P&L today (an estimate),
 * the largest mandate use or a breach, and the selected contract's net position. Each figure
 * opens where it is worked on (Book). Read from Today's shared read; never a request of its own
 * beyond it.
 */
import { useDeskToday } from "@/app/hooks/useDeskToday";
import { deskLine, type DeskLineFigure } from "@/app/model/deskLineModel";
import { formatMeasure } from "@/app/time/valueFormat";
import { ValueMark } from "@/components/ui";
import { useDeskSelection } from "@/stores/deskSelection";

type Translate = (key: string, options?: Record<string, unknown>) => string;

function figureText(figure: DeskLineFigure, kind: "money" | "volume" | "pct"): string {
  if (figure.value === null || figure.value === undefined) return "–";
  if (kind === "pct") return `${Math.round(figure.value)}%`;
  return formatMeasure(kind === "money" ? "pnl" : "volume", figure.value, { signed: true, decimals: 0, unit: figure.unit ?? null });
}

export function DeskLine({ t, enabled, onOpenBook }: { t: Translate; enabled: boolean; onOpenBook: (task: "position" | "limits") => void }) {
  const desk = useDeskToday(enabled);
  const selection = useDeskSelection();
  if (!enabled) return null;
  const line = deskLine(desk.today, selection);
  return (
    <div className="desk-line" role="region" aria-label={t("deskline.label")} data-desk-line>
      <button type="button" className="desk-line-item" data-desk-line-item="pnl" onClick={() => onOpenBook("position")}>
        <span className="desk-line-name">{t("deskline.pnl")}</span>
        {line.pnl.length === 0 ? (
          <span className="nx-nosrc">{desk.loading && !desk.today ? t("board.reading") : t("deskline.no_deals")}</span>
        ) : (
          line.pnl.map((figure) => (
            <span key={figure.unit ?? ""} className="desk-line-value num" data-stale={figure.stale ? "true" : undefined}>
              {figureText(figure, "money")}
              <ValueMark kind={figure.stale ? "stale" : "estimate"} />
            </span>
          ))
        )}
      </button>
      <button type="button" className="desk-line-item" data-desk-line-item="mandate" data-breach={line.mandate?.breach ? "true" : undefined} onClick={() => onOpenBook("limits")}>
        <span className="desk-line-name">{line.mandate?.breach ? t("deskline.breach") : t("deskline.mandate")}</span>
        {line.mandate ? (
          <span className="desk-line-value">
            <span className="num">{figureText(line.mandate, "pct")}</span> <span className="nx-quiet">{line.mandate.name}</span>
            {line.mandate.breaches > 1 ? <span className="nx-quiet"> · {t("deskline.breaches", { count: line.mandate.breaches })}</span> : null}
          </span>
        ) : (
          <span className="nx-nosrc">{t("deskline.no_mandate")}</span>
        )}
      </button>
      <button type="button" className="desk-line-item" data-desk-line-item="position" onClick={() => onOpenBook("position")}>
        <span className="desk-line-name">
          {line.position
            ? line.position.selected
              ? t("deskline.position_selected", { contract: line.position.contract })
              : t("deskline.position_front", { contract: line.position.contract })
            : t("deskline.position")}
        </span>
        {line.position && line.position.selected && line.position.hubs.length > 0 ? (
          <span className="desk-line-value num">
            {line.position.hubs.map((item, index) => (
              <span key={item.hub}>
                {index > 0 ? " · " : ""}
                {item.hub} {figureText({ value: item.value, unit: item.unit }, "volume")}
              </span>
            ))}
          </span>
        ) : line.position && line.position.value !== null ? (
          <span className="desk-line-value num" data-stale={line.position.stale ? "true" : undefined}>
            {figureText(line.position, "volume")}
            {line.position.stale ? <ValueMark kind="stale" /> : null}
          </span>
        ) : (
          <span className="nx-nosrc">{t("opp.position.none")}</span>
        )}
      </button>
    </div>
  );
}
