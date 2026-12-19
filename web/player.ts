import c from "../experiment.json";
import { probe, decide, newer } from "./model";
export const base = "http://127.0.0.1:8081";
type Row = Record<string, any>;
const now = () => performance.now();
export async function connect(
  v: HTMLVideoElement,
  j: Row,
  draw: (x: Row) => void,
) {
  if (!v.canPlayType('video/webm; codecs="vp8"')) throw Error("VP8");
  const url = URL.createObjectURL(await (await fetch(base + "/video")).blob());
  await new Promise<void>((ok, no) => {
    v.oncanplay = () => ok();
    v.onerror = no;
    v.src = url;
  });
  let s: Row = {},
    theta = 0,
    rtt = 0,
    ready = false,
    blocked = false,
    dead = false,
    auto = 0,
    ws: WebSocket,
    retries = 0,
    generation = 0;
  const events: Row[] = [],
    samples: Row[] = [],
    queue: Row[] = [],
    clocks: Row[] = [],
    timers: number[] = [];
  const position = () => v.currentTime * 1000;
  const target = () =>
    Math.max(
      0,
      Math.min(
        c.videoDurationSec * 1000,
        s.anchorMs + (s.playing ? now() + theta - s.anchorServerMs : 0),
      ),
    );
  const log = (
    action: string,
    reason = "",
    result = "ok",
    error = target() - position(),
  ) => {
    if (j.bench)
      events.push({
        localMs: now(),
        action,
        reason,
        result,
        error,
        rev: s.rev,
        seq: s.seq,
        positionMs: position(),
        rate: v.playbackRate,
        anchorMs: s.anchorMs,
        anchorServerMs: s.anchorServerMs,
        playing: s.playing,
      });
  };
  function seek(x: number, reason: string) {
    const before = position(),
      e = target() - before;
    v.currentTime = x / 1000;
    log("seek", reason, "ok", e);
    if (j.bench) events.at(-1)!.before = before;
    if (reason === "auto") auto++;
  }
  function play() {
    v.play()
      .then(() => {
        blocked = false;
        log("play");
      })
      .catch((e) => {
        blocked = true;
        log("play", "", e.name);
      });
  }
  function correct() {
    if (!ready || v.seeking) return;
    const x = target(),
      rate = decide(s.method, x - position(), s.playing);
    if (v.playbackRate !== (rate || 1)) {
      v.playbackRate = rate || 1;
      log("rate");
    }
    if (!rate) seek(x, "auto");
  }
  function apply(reason: string) {
    v.playbackRate = 1;
    seek(
      reason === "command" && s.method === "A" ? s.anchorMs : target(),
      reason,
    );
    if (s.playing) play();
    else v.pause();
  }
  const listener = (e: Event) => log(e.type);
  const types = ["waiting", "stalled", "seeked", "seeking", "ended", "error"];
  types.forEach((t) => v.addEventListener(t, listener));
  function estimate(rows: Row[], work = false) {
    const good = rows
      .filter((p) => p.rtt >= 0 && (work || p.rtt <= c.maxMeasurementRttMs))
      .sort((a, b) => a.rtt - b.rtt);
    if (good.length < c.minClockProbes) throw Error("clock");
    return good.slice(0, 3).sort((a, b) => a.theta - b.theta)[1].theta;
  }
  async function measure(phase: string) {
    const rows = [];
    for (let i = 0; i < c.calibrationProbes; i++) {
      const t = now(),
        p = await (await fetch(base + "/clock", { cache: "no-store" })).json();
      rows.push({ ...probe(t, p.t1, p.t2, now()), phase, channel: "observer" });
    }
    clocks.push(...rows);
    return estimate(rows);
  }
  let send: (x: Row) => void;
  function open() {
    const gen = ++generation,
      rows: Row[] = [];
    s = {};
    ws = new WebSocket(base.replace("http", "ws") + "/ws");
    function pipe(direction: string, deliver: (x: Row) => void) {
      const list: Row[] = [];
      function pump() {
        if (dead || gen !== generation) return;
        while (list.length) {
          const h = list[0],
            wait = h.enter + j.delay - now();
          if (wait > 0) {
            window.setTimeout(pump, Math.ceil(wait));
            return;
          }
          list.shift();
          const release = now();
          if (j.bench)
            queue.push({
              direction,
              id: queue.length,
              type: h.x.type || "join",
              seq: h.x.seq,
              t0: h.x.t0,
              enter: h.enter,
              release,
              planned: j.delay,
              actual: release - h.enter,
            });
          deliver(h.x);
        }
      }
      return (x: Row) => {
        list.push({ x, enter: now() });
        if (list.length === 1) pump();
      };
    }
    send = pipe("out", (x) => {
      if (ws.readyState === 1) ws.send(JSON.stringify(x));
    });
    const receive = pipe("in", (m) => {
      if (m.type === "clock") {
        rows.push({
          ...probe(m.t0, m.t1, m.t2, now()),
          phase: "before",
          channel: "work",
        });
        if (rows.length === c.calibrationProbes) {
          clocks.push(...rows);
          theta = estimate(rows, true);
          rtt = rows.reduce((a, b) => a + b.rtt, 0) / rows.length;
          ready = true;
          retries = 0;
          apply(gen === 1 ? "init" : "reconnect");
        }
        return;
      }
      if (!newer(m.seq, s.seq || 0)) return;
      s = m;
      log("state", m.cause);
      if (!ready) return;
      if (m.cause === "snapshot") {
        if (m.method === "B") correct();
      } else if (!["members", "reject", "init"].includes(m.cause))
        apply("command");
    });
    ws.onopen = () => {
      send({ v: 1, roomId: j.roomId, name: j.name, secret: j.secret });
      for (let i = 0; i < c.calibrationProbes; i++)
        window.setTimeout(() => {
          if (gen === generation) send({ v: 1, type: "clock", t0: now() });
        }, i * 10);
    };
    ws.onmessage = (e) => receive(JSON.parse(e.data));
    ws.onclose = () => {
      ready = false;
      generation++;
      v.pause();
      log("disconnect");
      if (!dead && !j.bench)
        timers.push(
          window.setTimeout(
            open,
            Math.min(8000, 300 * 2 ** retries++) + Math.random() * 200,
          ),
        );
    };
  }
  open();
  timers.push(
    window.setInterval(() => {
      if (s.method === "C") correct();
    }, c.controlMs),
    window.setInterval(
      () =>
        draw({
          ...s,
          ready,
          blocked,
          auto,
          rtt,
          pos: position(),
          target: target(),
          rate: v.playbackRate,
        }),
      250,
    ),
  );
  let offset = 0;
  return {
    get ready() {
      return ready;
    },
    play,
    command: (type: string, positionMs?: number) =>
      send({
        type,
        positionMs,
        v: 1,
        commandId: crypto.randomUUID(),
        expectedRevision: s.rev,
        roomId: j.roomId,
      }),
    async prepare() {
      offset = await measure("before");
    },
    async record(T: number, last: boolean) {
      const t = T - offset,
        until = (x: number) =>
          new Promise<void>((ok) => {
            function check() {
              const d = t + x - now();
              if (d > 0) window.setTimeout(check, Math.ceil(d));
              else ok();
            }
            check();
          });
      if (last)
        void until(c.disturbance.sec * 1000).then(() =>
          seek(position() + c.disturbance.relativeSeekMs, "disturbance"),
        );
      await until(-100);
      const timer = setInterval(
        () =>
          samples.push({
            localMs: now(),
            positionMs: position(),
            rate: v.playbackRate,
            paused: v.paused,
            seeking: v.seeking,
            readyState: v.readyState,
            visibility: document.visibilityState,
            rev: s.rev,
          }),
        c.samplingMs,
      );
      await until(c.trialSec * 1000);
      clearInterval(timer);
      await measure("after");
      return { events, samples, clocks, queue };
    },
    close() {
      dead = true;
      ws.close();
      timers.forEach(clearInterval);
      types.forEach((t) => v.removeEventListener(t, listener));
      URL.revokeObjectURL(url);
    },
  };
}
