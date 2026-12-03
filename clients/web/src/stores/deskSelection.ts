/**
 * The contract and hub last chosen on the Opportunities board, for the desk line's "selected
 * contract's net position" (design amendment 4). Presentation only; not persisted.
 */
import { create } from "zustand";

export interface DeskSelection {
  contract: string | null;
  /** The book's net in the chosen contract at each hub, in the hub's unit (th/d, MW). */
  nets: { hub: string; net: number | null; unit: string | null }[];
}

interface DeskSelectionState extends DeskSelection {
  select: (selection: DeskSelection) => void;
}

export const useDeskSelection = create<DeskSelectionState>((set) => ({
  contract: null,
  nets: [],
  select: (selection) => set(selection),
}));
