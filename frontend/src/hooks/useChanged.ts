import { useEffect, useRef, useState } from "react";

/** Cuenta cuántas veces cambió `value` después del primer render. Sirve de `key` para repetir una animación. */
export function useChanged(value: unknown): number {
  const previous = useRef(value);
  const [count, setCount] = useState(0);
  useEffect(() => {
    if (previous.current !== value) {
      previous.current = value;
      setCount((current) => current + 1);
    }
  }, [value]);
  return count;
}
