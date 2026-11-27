import { useMemo, useRef } from "react";
import { assignSlots } from "../lib/colors";

/** Slot de color por ciudad, estable mientras la ciudad siga seleccionada. */
export function useCityColors(selected: string[]): Record<string, number> {
  const assigned = useRef<Record<string, number>>({});
  return useMemo(() => {
    assigned.current = assignSlots(assigned.current, selected);
    return assigned.current;
  }, [selected]);
}
