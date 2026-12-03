/**
 * The contract last chosen on the Opportunities board (its board key: "M1", "Q1-27"), for the
 * desk line's "selected contract's net position" (design amendment 4). The choice only: the desk
 * line reads the nets live from the position ladder, so a choice made before the ladder answered
 * shows them once it does (review item 8). Presentation only; not persisted; cleared when the
 * signed-in person changes.
 */
import { create } from "zustand";

interface DeskSelectionState {
  contractKey: string | null;
  select: (contractKey: string | null) => void;
  reset: () => void;
}

export const useDeskSelection = create<DeskSelectionState>((set) => ({
  contractKey: null,
  select: (contractKey) => set({ contractKey }),
  reset: () => set({ contractKey: null }),
}));
