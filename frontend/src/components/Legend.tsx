import { seriesColor } from "../lib/colors";

interface Item {
  slug: string;
  name: string;
}

interface Props {
  items: Item[];
  slots: Record<string, number>;
}

/** Leyenda con llave de línea del color de cada ciudad. Con una sola serie no se muestra: el título la nombra. */
export function Legend({ items, slots }: Props) {
  if (items.length < 2) return null;
  return (
    <ul className="legend" style={{ listStyle: "none", padding: 0 }} aria-label="Ciudades">
      {items.map((item) => (
        <li key={item.slug} className="legend-item">
          <span className="key-line" style={{ background: seriesColor(slots[item.slug]) }} aria-hidden="true" />
          {item.name}
        </li>
      ))}
    </ul>
  );
}
