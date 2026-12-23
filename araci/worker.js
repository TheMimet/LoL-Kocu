// LoL Koçu aracısı: Riot anahtarı yalnızca burada durur. Davet kodu olmayan giremez,
// yalnızca programın kullandığı Riot adreslerine ve yalnızca okuma isteği geçer.
const BOLGE = "europe|americas|asia|sea|euw1|eun1|tr1|ru|me1|na1|br1|la1|la2|kr|jp1|oc1|ph2|sg2|th2|tw2|vn2";
const P = "[\\w-]{20,100}";
const YOL = new RegExp(`^/(${BOLGE})(/(?:` + [
  "riot/account/v1/accounts/by-riot-id/[^/]{1,200}/[^/]{1,60}",
  `riot/account/v1/region/by-game/lol/by-puuid/${P}`,
  `lol/match/v5/matches/by-puuid/${P}/ids`,
  "lol/match/v5/matches/[A-Z0-9]{2,5}_\\d{1,15}(?:/timeline)?",
  `lol/league/v4/entries/by-puuid/${P}`,
  `lol/summoner/v4/summoners/by-puuid/${P}`,
  `lol/champion-mastery/v4/champion-masteries/by-puuid/${P}/by-champion/\\d{1,6}`,
  `lol/spectator/v5/active-games/by-summoner/${P}`,
].join("|") + "))$");
const hata = (kod, metin) => Response.json({ hata: metin }, { status: kod });

export default {
  async fetch(istek, env) {
    const kodlar = (env.DAVET || "").split(",").map((k) => k.trim()).filter(Boolean);
    if (!kodlar.includes(istek.headers.get("X-Davet"))) return hata(401, "Davet kodun geçerli değil. Kodu kontrol et; değiştiyse Ayarlar'dan yenisini gir.");
    const u = new URL(istek.url), m = YOL.exec(u.pathname);
    if (istek.method !== "GET" || !m) return hata(400, "Bu istek desteklenmiyor.");
    const y = await fetch(`https://${m[1]}.api.riotgames.com${m[2]}${m[2].endsWith("/ids") ? u.search : ""}`,
      { headers: { "X-Riot-Token": env.RIOT_API_KEY || "" } });
    if (y.status === 401 || y.status === 403) return hata(502, "Ortak Riot anahtarı şu an çalışmıyor. Programı sana veren kişiye haber ver.");
    const baslik = { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" };
    if (y.status === 429) baslik["Retry-After"] = y.headers.get("Retry-After") || "10";
    return new Response(y.body, { status: y.status, headers: baslik });
  },
};
