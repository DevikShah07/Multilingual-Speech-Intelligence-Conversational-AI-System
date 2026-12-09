import { create } from "zustand";
import { persist } from "zustand/middleware";

// The recording the user is working on, shared between pages.
export const useSelection = create<{ recordingId: string | null; select: (id: string | null) => void }>()(
  persist((set) => ({ recordingId: null, select: (recordingId) => set({ recordingId }) }), { name: "msi-selection" }),
);
