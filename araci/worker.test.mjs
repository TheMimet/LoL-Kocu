import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const worker = (await import("data:text/javascript;base64," + readFileSync(new URL("./worker.js", import.meta.url)).toString("base64"))).default;
const env = { DAVET: "kod-bir, kod-iki", RIOT_API_KEY: "GIZLI" }, id = "a".repeat(78);
let giden;
const iste = async (yol, { davet = "kod-iki", method = "GET", cevap = new Response("[1]") } = {}) => {
  giden = null;
  globalThis.fetch = async (u, o) => ((giden = [u, o.headers["X-Riot-Token"]]), cevap);
  return worker.fetch(new Request("https://x.dev" + yol, { method, headers: { "X-Davet": davet } }), env);
};
test("programın kullandığı adresler anahtarla geçer", async () => {
  for (const y of ["/europe/riot/account/v1/accounts/by-riot-id/Ad%20Soyad/TR1", `/europe/riot/account/v1/region/by-game/lol/by-puuid/${id}`,
    "/europe/lol/match/v5/matches/EUW1_123/timeline", "/europe/lol/match/v5/matches/EUW1_123", `/tr1/lol/league/v4/entries/by-puuid/${id}`,
    `/tr1/lol/summoner/v4/summoners/by-puuid/${id}`, `/tr1/lol/spectator/v5/active-games/by-summoner/${id}`,
    `/tr1/lol/champion-mastery/v4/champion-masteries/by-puuid/${id}/by-champion/54`]) {
    const r = await iste(y);
    assert.equal(r.status, 200, y);
    assert.deepEqual(giden, [`https://${y.split("/")[1]}.api.riotgames.com/${y.split("/").slice(2).join("/")}`, "GIZLI"]);
    assert.equal(await r.text(), "[1]");
  }
  await iste(`/europe/lol/match/v5/matches/by-puuid/${id}/ids?count=20`);
  assert.match(giden[0], /ids\?count=20$/);
});
test("kodsuz, yabancı adresli ve yazan istekler Riot'a gitmez", async () => {
  for (const [y, o, kod] of [["/europe/lol/match/v5/matches/EUW1_1", { davet: "yanlis" }, 401], ["/europe/lol/match/v5/matches/EUW1_1", { davet: "" }, 401],
    ["/europe/lol/status/v4/platform-data", {}, 400], ["/evil.com/lol/match/v5/matches/EUW1_1", {}, 400],
    ["/europe/lol/match/v5/matches/EUW1_1", { method: "POST" }, 400]]) {
    assert.equal((await iste(y, o)).status, kod, y);
    assert.equal(giden, null);
  }
  const r = await worker.fetch(new Request("https://x.dev/europe/lol/match/v5/matches/EUW1_1", { headers: { "X-Davet": "" } }), {});
  assert.equal(r.status, 401);
});
test("Riot hataları: anahtar sorunu gizlenir, bekleme süresi iletilir", async () => {
  const y = "/europe/lol/match/v5/matches/EUW1_1";
  let r = await iste(y, { cevap: new Response("GIZLI", { status: 403 }) });
  assert.equal(r.status, 502);
  assert.doesNotMatch(await r.text(), /GIZLI/);
  r = await iste(y, { cevap: new Response("", { status: 429, headers: { "Retry-After": "37" } }) });
  assert.deepEqual([r.status, r.headers.get("Retry-After")], [429, "37"]);
  assert.equal((await iste(y, { cevap: new Response("", { status: 404 }) })).status, 404);
});
