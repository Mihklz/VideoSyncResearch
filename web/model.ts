import c from "../experiment.json";
export function decide(method: string, e: number, playing: boolean) {
  const a = Math.abs(e);
  if (method === "A" || a <= c.deadbandMs) return 1;
  if (!playing || method === "B" || a > c.hardSeekMs) return 0;
  return (
    1 +
    Math.min(
      c.maxRateDelta,
      Math.max(-c.maxRateDelta, (c.gainPerSec * e) / 1000),
    )
  );
}
export const probe = (t0: number, t1: number, t2: number, t3: number) => ({
  t0,
  t1,
  t2,
  t3,
  rtt: t3 - t0 - (t2 - t1),
  theta: (t1 - t0 + (t2 - t3)) / 2,
});
export const newer = (seq: number, last: number) => seq > last;
