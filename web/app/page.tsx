"use client";
import { useEffect, useRef, useState } from "react";
import { connect, base } from "../player";
export default function Page() {
  const [name, N] = useState(""),
    [room, R] = useState(""),
    [method, M] = useState("C"),
    [j, J] = useState<any>(),
    [x, X] = useState<any>({}),
    [msg, S] = useState("");
  const video = useRef<HTMLVideoElement>(null),
    p = useRef<Awaited<ReturnType<typeof connect>> | null>(null);
  useEffect(() => {
    const roomId = new URLSearchParams(location.search).get("room");
    if (roomId) {
      R(roomId);
      const n = sessionStorage.getItem(roomId);
      if (n) J({ roomId, name: n, delay: 0 });
    }
    (window as any).join = J;
  }, []);
  useEffect(() => {
    if (!j) return;
    let stop = false;
    connect(video.current!, j, X)
      .then((a) => {
        if (stop) return a.close();
        p.current = a;
        (window as any).player = a;
      })
      .catch(() => S("Не удалось загрузить видео"));
    return () => {
      stop = true;
      p.current?.close();
    };
  }, [j]);
  async function enter(create: boolean) {
    const who = name.trim() || (create ? "Ведущий" : "Гость");
    const data = create
      ? await (
          await fetch(base + "/room?method=" + method, { method: "POST" })
        ).json()
      : { roomId: room };
    if (!create) {
      sessionStorage.setItem(room, who);
      history.replaceState(null, "", "?room=" + room);
    }
    J({ ...data, name: who, delay: 0 });
  }
  const fmt = (a: number) =>
    Number.isFinite(a) ? a.toFixed(1) + " мс" : "нет измерений";
  return (
    <main>
      <header>
        <strong>▸▸ Синхрон</strong>
        <span>НИР–2　 /　МИСИС</span>
      </header>
      {!j ? (
        <article>
          <small>ЛАБОРАТОРИЯ ВИДЕО</small>
          <h1>Совместный просмотр</h1>
          <label>
            Ваше имя
            <input
              maxLength={24}
              value={name}
              onChange={(e) => N(e.target.value)}
              placeholder="Участник"
            />
          </label>
          <label>
            Метод синхронизации
            <select value={method} onChange={(e) => M(e.target.value)}>
              <option>A</option>
              <option>B</option>
              <option>C</option>
            </select>
          </label>
          <button onClick={() => enter(true)}>Создать комнату</button>
          <hr />
          <label>
            Код комнаты
            <input value={room} onChange={(e) => R(e.target.value.trim())} />
          </label>
          <button disabled={!room} onClick={() => enter(false)}>
            Войти
          </button>
        </article>
      ) : (
        <>
          <h1>
            Комната {j.roomId.slice(0, 6)}{" "}
            <small>{x.ready ? "● В сети" : "Подключение…"}</small>
          </h1>
          <section>
            <div>
              <video ref={video} muted playsInline />
              {x.blocked && (
                <button onClick={() => p.current?.play()}>
                  Разрешить воспроизведение
                </button>
              )}
              {j.secret && (
                <fieldset disabled={!x.ready}>
                  <button onClick={() => p.current?.command("play")}>
                    ▶ Пуск
                  </button>{" "}
                  <button onClick={() => p.current?.command("pause")}>
                    Ⅱ Пауза
                  </button>
                  <input
                    aria-label="Позиция"
                    type="range"
                    min={0}
                    max={60000}
                    value={x.pos || 0}
                    onChange={(e) =>
                      p.current?.command("seek", +e.target.value)
                    }
                  />
                </fieldset>
              )}
              <h3>Участники · {x.members?.length}</h3>
              {x.members?.map((n: string, i: number) => (
                <span key={i}>{n}　</span>
              ))}
              <p>
                <button
                  onClick={() =>
                    navigator.clipboard
                      .writeText(location.origin + "/?room=" + j.roomId)
                      .then(() => S("Ссылка скопирована"))
                  }
                >
                  Скопировать ссылку
                </button>
              </p>
              {msg}
            </div>
            <aside>
              <small>ДИАГНОСТИКА　/　{x.method}</small>
              <h2>{j.secret ? "Ведущий" : "Гость"}</h2>
              {Object.entries({
                Позиция: fmt(x.pos),
                Эталон: fmt(x.target),
                "Ошибка (+ отставание)": fmt(x.target - x.pos),
                RTT: fmt(x.rtt),
                Скорость: x.rate?.toFixed(3),
                Автоперемотки: x.auto,
                Ревизия: x.rev,
                "Размах группы": "нет измерений",
              }).map(([k, v]) => (
                <div key={k}>
                  {k}
                  <b>{x.ready ? v : "нет измерений"}</b>
                </div>
              ))}
            </aside>
          </section>
        </>
      )}
    </main>
  );
}
