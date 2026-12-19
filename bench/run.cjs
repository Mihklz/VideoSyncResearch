const { chromium } = require("../web/node_modules/playwright"),
  fs = require("fs"),
  assert = require("assert"),
  cp = require("child_process"),
  c = require("../experiment.json");
const api = "http://127.0.0.1:8081",
  url = "http://127.0.0.1:3000",
  mode = process.argv[2];
const args = [
  "--disable-background-timer-throttling",
  "--disable-renderer-backgrounding",
  "--disable-backgrounding-occluded-windows",
];
async function main() {
  const browser = await chromium.launch({ channel: "chrome", args });
  try {
    console.log(browser.version(), args);
    let errors = [];
    async function page(i) {
      const p = await browser.newPage({
        viewport: i
          ? { width: 390, height: 844 }
          : { width: 1440, height: 900 },
      });
      p.on("pageerror", (e) => errors.push(e.message));
      await p.goto(url);
      await p.waitForFunction(() => window.join !== undefined);
      return p;
    }
    const ready = (p) => p.waitForFunction(() => window.player?.ready);
    if (mode === "smoke") {
      let a = await page(0),
        b = await page(1);
      await a.getByText("Создать комнату").click();
      await ready(a);
      await a.context().grantPermissions(["clipboard-read", "clipboard-write"]);
      await a.getByText("Скопировать ссылку").click();
      const link = await a.evaluate(() => navigator.clipboard.readText());
      await b.goto(link);
      await b.getByText("Войти", { exact: true }).click();
      await ready(b);
      await a.getByText("▶ Пуск").click();
      await b.waitForFunction(
        () => document.querySelector("video").currentTime > 1,
      );
      await b.evaluate(() => window.player.command("pause"));
      await b.waitForTimeout(500);
      assert(await b.evaluate(() => !document.querySelector("video").paused));
      await b.reload();
      await ready(b);
      await b.waitForFunction(
        () => document.querySelector("video").currentTime > 1,
      );
      for (const [i, p] of [a, b].entries()) {
        await p.screenshot({
          path: "artifacts/screenshots/" + i + ".png",
          fullPage: true,
        });
        console.log(await p.locator("h1").innerText());
      }
      await a.getByText("Ⅱ Пауза").click();
      await b.waitForFunction(() => document.querySelector("video").paused);
      await a.locator("input").click({ position: { x: 3, y: 18 } });
      await b.waitForFunction(
        () => document.querySelector("video").currentTime < 0.1,
      );
      assert.deepEqual(errors, []);
      console.log("smoke OK");
      return;
    }
    const [header, ...rows] = fs
      .readFileSync("plan.csv", "utf8")
      .trim()
      .split(/\r?\n/);
    let plan = rows.map((r) =>
      Object.fromEntries(r.split(",").map((v, i) => [header.split(",")[i], v])),
    );
    if (mode === "pilot")
      plan = [0, 500].flatMap((maxOneWayMs) =>
        c.methods.map((method) => ({
          clients: 2,
          method,
          maxOneWayMs,
          runId: "pilot-" + maxOneWayMs + method,
        })),
      );
    for (const row of plan) {
      if (mode === "core" && row.series !== "core") break;
      for (let attempt = 1; attempt <= 2; attempt++) {
        let dir =
          "artifacts/" +
          (mode === "pilot" ? "pilot" : "raw") +
          "/" +
          row.runId +
          "/" +
          attempt;
        if (fs.existsSync(dir + "/status.json")) {
          if (require("../" + dir + "/status.json").valid) break;
          continue;
        }
        fs.mkdirSync(dir, { recursive: true });
        errors = [];
        const n = +row.clients,
          pages = [],
          manifest = {
            revision:
              mode === "pilot"
                ? null
                : require("../artifacts/environment.json").revision,
            ...row,
            attempt,
            errors,
            utc: new Date(),
            browser: browser.version(),
            args,
            load: require("os").loadavg(),
          };
        console.log(manifest.utc, row.runId, attempt);
        try {
          const { secret, roomId } = await (
            await fetch(api + "/room?bench=1&method=" + row.method, {
              method: "POST",
            })
          ).json();
          for (let i = 0; i < n; i++) {
            let p = await page(0);
            pages.push(p);
            await p.evaluate((j) => window.join(j), {
              bench: true,
              roomId,
              name: "Клиент " + i,
              delay: (+row.maxOneWayMs * i) / (n - 1),
            });
          }
          await Promise.all(pages.map(ready));
          await Promise.all(
            pages.map((p) => p.evaluate(() => window.player.prepare())),
          );
          manifest.T = await (
            await fetch(api + "/start", {
              method: "POST",
              body: new URLSearchParams({ room: roomId, secret }),
            })
          ).json();
          await Promise.all(
            pages.map(async (p, i) => {
              const data = await p.evaluate(
                ([T, last]) => window.player.record(T, last),
                [manifest.T, i === n - 1],
              );
              fs.writeFileSync(dir + "/" + i + ".json", JSON.stringify(data));
            }),
          );
        } catch (e) {
          errors.push(e.message.split("\n")[0]);
        } finally {
          await Promise.all(pages.map((p) => p.close()));
          fs.writeFileSync(dir + "/manifest.json", JSON.stringify(manifest));
        }
        cp.execFileSync("python3", ["analysis/process.py", dir], {
          stdio: "inherit",
        });
        if (require("../" + dir + "/status.json").valid) break;
      }
    }
  } finally {
    await browser.close();
  }
}
main().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
