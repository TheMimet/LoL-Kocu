"""Geçici: ARAM kayıtlarının biçimini görmek ve ölçümler için örnek toplamak. Oyuncu kimliği saklanmaz."""
import gzip, json, os, random, sys, threading, time, urllib.error
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import lolkoc

K = threading.Lock()
SAY, GOR = Counter(), {}
bitis = time.time() + 60 * float(sys.argv[1])
A = os.environ["RIOT_API_KEY"]


def bolge(sunucu, kita):
    def al(yol, yer):
        t = time.time()
        try:
            return lolkoc.istek(yol, A, yer)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            SAY[f"hata {getattr(e, 'code', '')} {yol[:20]}"] += 1
        finally:
            time.sleep(max(0, 1.25 - (time.time() - t)))
    sira = [e["puuid"] for e in (al("/lol/league/v4/masterleagues/by-queue/RANKED_SOLO_5x5", sunucu) or {}).get("entries", [])]
    random.shuffle(sira)
    gorulen, maclar, i = set(), set(), 0
    while time.time() < bitis and i < len(sira):
        p = sira[i]; i += 1
        if p in gorulen:
            continue
        gorulen.add(p)
        for q, adet in ((450, 6), (2400, 6)):
            L = al(f"/lol/match/v5/matches/by-puuid/{p}/ids?queue={q}&startTime={int(time.time()) - 14 * 86400}&count={adet}", kita) or []
            SAY[f"{sunucu} liste {q}"] += len(L)
            for no in L:
                if time.time() > bitis:
                    return
                if no in maclar:
                    continue
                maclar.add(no)
                m = al(f"/lol/match/v5/matches/{no}", kita)
                if not m:
                    continue
                b = m["info"]
                SAY[f"q{b.get('queueId')} harita{b.get('mapId')} {b.get('gameMode')} {b.get('gameType')} {len(b['participants'])} {b.get('endOfGameResult')} rol={b['participants'][0].get('teamPosition')!r}" if b["participants"] else "boş"] += 1
                c = al(f"/lol/match/v5/matches/{no}/timeline", kita)
                if not c or not b["participants"]:
                    continue
                with K:
                    if b["queueId"] not in GOR:
                        GOR[b["queueId"]] = 1
                        print(json.dumps({k: v for k, v in b["participants"][0].items() if not k.lower().endswith(("id", "name", "tagline", "puuid")) or k.startswith("player")})[:9000])
                        print({k: v for k, v in b.items() if k != "participants"})
                        print(Counter((e["type"], e.get("buildingType"), e.get("towerType"), e.get("laneType"), e.get("monsterType")) for f in c["info"]["frames"] for e in f["events"]))
                sira[i:i] = random.sample([x["puuid"] for x in b["participants"]], 2)
                kayit = lolkoc.api_mac(m, c)
                for x, y in zip(kayit["oyuncular"], b["participants"]):
                    for k in ("ad", "etiket", "puuid"):
                        x.pop(k, None)
                    x["ek"] = {k: y.get(k) for k in ("totalDamageTaken", "damageSelfMitigated", "totalHealsOnTeammates", "totalDamageShieldedOnTeammates", "timeCCingOthers", "physicalDamageDealtToChampions", "magicDamageDealtToChampions", "trueDamageDealtToChampions", "damageDealtToBuildings", "goldSpent", "largestKillingSpree", "gameEndedInEarlySurrender", "gameEndedInSurrender", "championId", "perks", *(f"playerAugment{j}" for j in range(1, 7)))}
                kayit |= {"harita": b["mapId"], "mod": b["gameMode"], "yama": b["gameVersion"], "bans": [z["championId"] for t in b["teams"] for z in t["bans"]]}
                with K, gzip.open("aram_ham.jsonl.gz", "at", encoding="utf-8") as f:
                    f.write(json.dumps(kayit, separators=(",", ":")) + "\n")


with ThreadPoolExecutor() as h:
    for x in [h.submit(bolge, *y) for y in (("kr", "asia"), ("na1", "americas"), ("sg2", "sea"))]:
        try:
            x.result()
        except Exception as e:
            print("HATA", type(e).__name__, str(e)[:200])
for k, v in SAY.most_common():
    print(v, k)
