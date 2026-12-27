import { useCallback, useEffect, useState } from 'react';

export function useElapsedSeconds(startedAtMs: number): number {
  const compute = useCallback(
    () => Math.max(0, Math.floor((Date.now() - startedAtMs) / 1000)),
    [startedAtMs],
  );
  const [seconds, setSeconds] = useState(compute);

  useEffect(() => {
    let frame = 0;
    let last = compute();
    setSeconds(last);
    const tick = () => {
      const next = compute();
      if (next !== last) {
        last = next;
        setSeconds(next);
      }
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [compute]);

  return seconds;
}
