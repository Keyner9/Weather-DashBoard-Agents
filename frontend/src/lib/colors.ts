export const SERIES_SLOTS = 8;

/** Variable CSS del slot categórico (1 a 8); los valores claro/oscuro viven en styles.css. */
export const seriesColor = (slot: number): string => `var(--series-${slot})`;

/**
 * Asigna un slot de color a cada ciudad seleccionada. Las que ya tenían slot lo conservan
 * (quitar una ciudad no repinta a las demás) y las nuevas toman el primer slot libre.
 */
export function assignSlots(previous: Record<string, number>, selected: string[]): Record<string, number> {
  const next: Record<string, number> = {};
  const used = new Set<number>();
  for (const slug of selected) {
    const slot = previous[slug];
    if (slot !== undefined) {
      next[slug] = slot;
      used.add(slot);
    }
  }
  for (const slug of selected) {
    if (next[slug] !== undefined) continue;
    let slot = 1;
    while (used.has(slot) && slot < SERIES_SLOTS) slot++;
    next[slug] = slot;
    used.add(slot);
  }
  return next;
}
