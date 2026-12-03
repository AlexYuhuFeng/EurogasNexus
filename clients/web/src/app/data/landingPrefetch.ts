/**
 * Right after sign-in, read the landing screens of the three areas into the read cache, so the
 * first press of 1, 2 or 3 finds an answer on screen instead of "reading…" (stage 2: the first
 * read after a server start took seconds). Unlike the warm-up (warmUp.ts), which only asks the
 * server to compute and drops the answer, these answers are kept: each key and fetcher is the one
 * its screen reads, so the screen renders the kept answer at once and refreshes it when it is
 * older than the screen's fresh window, keeping it on screen (with its age) while it does.
 *
 * Only reads the identity's permissions allow are asked for; the server still authorises each.
 * A failed read is skipped: a head start, never a dependency.
 */
import { api, type CapacityBookingDTO, type OperationsTimelineDTO } from "@/api/client";
import { loadRead, readKey } from "@/app/data/readCache";
import { gasDayOf } from "@/app/model/traderBoardModel";

/** Operations reads eight gas days (2560 shows them all; narrower screens page through them). */
export const OPERATIONS_TIMELINE_DAYS = 8;
/** Operations' timeline and the capacity held are fresh for a minute. */
export const OPERATIONS_FRESH_MS = 60_000;

export const operationsTimelineKey = (): string => readKey("/desk/operations/timeline", { days: OPERATIONS_TIMELINE_DAYS });
export const capacityBookingsKey = (): string => readKey("/capacity/bookings");

export const readOperationsTimeline = (signal: AbortSignal): Promise<OperationsTimelineDTO> =>
  api.operationsTimeline(OPERATIONS_TIMELINE_DAYS, { signal }).then((response) => response.data);
export const readCapacityBookings = (signal: AbortSignal): Promise<{ rows: CapacityBookingDTO[] }> =>
  api.capacityBookings(undefined, { signal }).then((response) => response.data);

export interface LandingRead {
  readonly area: "opportunities" | "operations" | "book";
  readonly key: string;
  readonly permission: string;
  readonly fetch: (signal: AbortSignal) => Promise<unknown>;
  readonly freshMs?: number;
}

/** The book reads of each area's landing screen, in the order the areas sit (1, 2, 3). */
export function landingReads(nowMs: number): LandingRead[] {
  return [
    // Opportunities' board (OpportunitiesScreen.tsx): the list, the position and the day's P&L.
    { area: "opportunities", key: readKey("/opportunities"), permission: "portfolio.read", fetch: (signal) => api.opportunities({ signal }).then((r) => r.data) },
    { area: "opportunities", key: readKey("/portfolio/position-ladder", { months: 15 }), permission: "portfolio.read", fetch: (signal) => api.positionLadder(15, { signal }).then((r) => r.data) },
    { area: "opportunities", key: readKey("/desk/deals/pnl", { day: gasDayOf(nowMs) }), permission: "portfolio.read", fetch: (signal) => api.dealPnl(gasDayOf(nowMs), { signal }).then((r) => r.data) },
    // Operations' timeline (OperationsScreen.tsx) and the capacity held against it.
    { area: "operations", key: operationsTimelineKey(), permission: "portfolio.read", fetch: readOperationsTimeline, freshMs: OPERATIONS_FRESH_MS },
    { area: "operations", key: capacityBookingsKey(), permission: "portfolio.read", fetch: readCapacityBookings, freshMs: OPERATIONS_FRESH_MS },
    // Book's position page (MarketPositioningWorkspace.tsx): the books it names.
    { area: "book", key: "/portfolio/books", permission: "portfolio.read", fetch: () => api.tradingBooks() },
  ];
}

/** The landing reads an identity may make (no permission list: an older server, all of them). */
export function landingReadsFor(permissions: readonly string[] | null | undefined, nowMs: number): LandingRead[] {
  const reads = landingReads(nowMs);
  if (!Array.isArray(permissions)) return reads;
  const held = new Set(permissions);
  return reads.filter((read) => held.has(read.permission));
}

/** Start every landing read the identity may make; each lands in the read cache. */
export function prefetchLandings(permissions: readonly string[] | null | undefined, nowMs = Date.now()): number {
  const reads = landingReadsFor(permissions, nowMs);
  for (const read of reads) {
    void loadRead(read.key, read.fetch, read.freshMs ? { freshMs: read.freshMs } : {}).catch(() => undefined);
  }
  return reads.length;
}
