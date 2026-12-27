// LoL Koçu aracısı: Riot anahtarı yalnızca burada durur. HERKESE_ACIK "1" değilse davet kodu olmayan giremez,
// yalnızca programın kullandığı Riot adreslerine ve yalnızca okuma isteği geçer.
// Tanıtım sitesi (docs/) aynı adresten yayınlanır; oradaki dosyalar bu koda hiç uğramaz.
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
const hata = (kod, metin, bekle) => Response.json({ hata: metin }, { status: kod, headers: bekle ? { "Retry-After": String(bekle) } : {} });
// Riot'un bütün anahtar için koyduğu sınır dolunca o bölgeye süre bitene kadar istek gitmez: sınırdayken
// göndermeyi sürdürmek anahtarı kapattırabilir. {bölge: ne zaman açılır (ms)}
const DOLU = new Map();

export default {
  async fetch(istek, env) {
    const u = new URL(istek.url), acik = env.HERKESE_ACIK === "1";
    if (istek.method === "GET" && u.pathname === "/durum") return Response.json({ acik }, { headers: { "Cache-Control": "no-store" } });
    const kodlar = (env.DAVET || "").split(",").map((k) => k.trim()).filter(Boolean);
    if (!acik && !kodlar.includes(istek.headers.get("X-Davet"))) return hata(401, "Davet kodun geçerli değil. Kodu kontrol et; değiştiyse Ayarlar'dan yenisini gir.");
    const m = YOL.exec(u.pathname);
    if (istek.method !== "GET" || !m) return hata(400, "Bu istek desteklenmiyor.");
    // Tek bir bilgisayar herkesin payını tüketemesin
    if (env.KISI_SINIRI && !(await env.KISI_SINIRI.limit({ key: istek.headers.get("CF-Connecting-IP") || "" })).success)
      return hata(429, "Çok sık istek geldi. Bir dakika sonra yeniden denenecek.", 60);
    const kalan = Math.ceil(((DOLU.get(m[1]) || 0) - Date.now()) / 1000);
    if (kalan > 0) return hata(429, "Riot sınırı dolu.", kalan);
    const y = await fetch(`https://${m[1]}.api.riotgames.com${m[2]}${m[2].endsWith("/ids") ? u.search : ""}`,
      { headers: { "X-Riot-Token": env.RIOT_API_KEY || "" } });
    if (y.status === 401 || y.status === 403) return hata(502, "Ortak Riot anahtarı şu an çalışmıyor. Programı sana veren kişiye haber ver.");
    const baslik = { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" };
    if (y.status === 429) {
      baslik["Retry-After"] = y.headers.get("Retry-After") || "10";
      if (y.headers.get("X-Rate-Limit-Type") === "application") DOLU.set(m[1], Date.now() + 1000 * baslik["Retry-After"]);
    }
    return new Response(y.body, { status: y.status, headers: baslik });
  },
};
