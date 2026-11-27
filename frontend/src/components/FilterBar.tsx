import { Segmented, Select } from "antd";
import type { CityInfo } from "../api/types";

export const MAX_CITIES = 5;

export const RANGES = [
  { label: "6 h", value: 6 },
  { label: "24 h", value: 24 },
  { label: "3 días", value: 72 },
  { label: "7 días", value: 168 },
];

interface Props {
  cities: CityInfo[];
  selected: string[];
  onSelected: (slugs: string[]) => void;
  hours: number;
  onHours: (hours: number) => void;
}

/** Una sola fila de filtros sobre las gráficas. */
export function FilterBar({ cities, selected, onSelected, hours, onHours }: Props) {
  return (
    <div className="filter-row">
      <Select
        mode="multiple"
        className="city-select"
        aria-label="Ciudades"
        placeholder="Elige hasta 5 ciudades"
        value={selected}
        onChange={(values: string[]) => values.length > 0 && onSelected(values.slice(0, MAX_CITIES))}
        options={cities.map((city) => ({
          value: city.slug,
          label: city.name,
          disabled: selected.length >= MAX_CITIES && !selected.includes(city.slug),
        }))}
      />
      <Segmented options={RANGES} value={hours} onChange={onHours} aria-label="Rango de tiempo" />
    </div>
  );
}
