#!/usr/bin/env python3
"""RADAR SHORTS GLOBAL: coleta (YouTube Data API), tendências, score, análise IA, alertas, relatório.
Somente biblioteca padrão. Uso: python radar.py [run|report]"""
import os, re, json, sqlite3, sys, math, statistics, urllib.request, urllib.parse, smtplib, datetime as dt
from collections import defaultdict
from email.message import EmailMessage

KEY = os.getenv("YOUTUBE_API_KEY"); ANT = os.getenv("ANTHROPIC_API_KEY")
MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")
DB = os.getenv("RADAR_DB", "data/radar.db")
MARKETS = os.getenv("MARKETS", "US JP KR IN MX ES GB CA ID DE FR").split()
QUERIES = os.getenv("QUERIES", "#shorts|#shorts animation|#shorts roblox").split("|")
BR_CHECKS = int(os.getenv("BR_CHECKS", "10"))      # 100 unidades de cota cada
# Buscas extras de animação 3D / Blender: giram entre execuções para caber na cota grátis (EXTRA_PER_RUN × 100 unidades por execução)
EXTRA_QUERIES = os.getenv("EXTRA_QUERIES", "3d animation #shorts|blender animation #shorts|#animacion3d|cgi funny #shorts|3d animation story #shorts|did you know 3d animation").split("|")
EXTRA_MARKETS = os.getenv("EXTRA_MARKETS", "US MX ES GB IN").split()
EXTRA_PER_RUN = int(os.getenv("EXTRA_PER_RUN", "4"))
STOP = set("shorts short fyp viral trending trend shortsvideo youtubeshorts youtube video foryou shortsfeed subscribe like new".split())
# Ordem importa no desempate: as mais específicas primeiro.
CATS = [("Animação 3D/Blender", "3d animacao3d animação3d animacion3d animación3d blender b3d blender3d cgi 3danimation"),
        ("Curiosidades/Explicativo", "curiosidades curiosidade curiosity curiosidad didyouknow sabias facts fatos secreto secret segredo howitworks comofunciona jamais explained explicado"),
        ("Animação (geral)", "animação animacao animacion animación cartoon animated animation skit esquete"),
        ("Gaming/Roblox", "roblox minecraft gaming gameplay fortnite game"), ("Infantil/Familiar", "kids baby bebe cartoon family"),
        ("Humor", "funny meme comedy prank humor comedia engraçado engracado")]
M3D = re.compile(r"\b3d\b|anima[cç][aã]o ?3d|animaci[oó]n ?3d|blender|\bcgi\b|\bb3d\b|3d ?animat|\brender\b", re.I)
SCHEMA = """
CREATE TABLE IF NOT EXISTS videos(id TEXT PRIMARY KEY,countries TEXT,channel_id TEXT,title TEXT,published TEXT,duration INT,tags TEXT,first_seen TEXT);
CREATE TABLE IF NOT EXISTS snaps(vid TEXT,ts TEXT,views INT,likes INT,comments INT);
CREATE TABLE IF NOT EXISTS channels(id TEXT PRIMARY KEY,title TEXT,subs INT,ts TEXT);
CREATE TABLE IF NOT EXISTS trends(key TEXT PRIMARY KEY,first_seen TEXT,last_seen TEXT,data TEXT,analysis TEXT,analysis_ts TEXT);
CREATE TABLE IF NOT EXISTS hist(key TEXT,ts TEXT,score REAL,vph REAL,views INT,videos INT,br INT);
CREATE TABLE IF NOT EXISTS alerts(ts TEXT,kind TEXT,key TEXT,msg TEXT,sent INT DEFAULT 0);"""
MIGRATIONS = ["ALTER TABLE videos ADD COLUMN descr TEXT"]

now = lambda: dt.datetime.now(dt.timezone.utc)
iso = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")
ago = lambda **k: iso(now() - dt.timedelta(**k))
parse = lambda s: dt.datetime.strptime(s[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc)

def api(ep, **p):
    p["key"] = KEY
    with urllib.request.urlopen(f"https://www.googleapis.com/youtube/v3/{ep}?" + urllib.parse.urlencode(p), timeout=30) as r:
        return json.load(r)

def dur(s):
    h, m, x = [int(v or 0) for v in re.fullmatch(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s).groups()]
    return h * 3600 + m * 60 + x

def chunks(l, n=50): return [l[i:i + n] for i in range(0, len(l), n)]

# ---------------- coleta ----------------
def collect(db):
    found = defaultdict(set)
    combos = [(c, q) for c in MARKETS for q in QUERIES]
    extra = [(c, q) for q in EXTRA_QUERIES for c in EXTRA_MARKETS]
    if extra and EXTRA_PER_RUN > 0:
        start = (int(now().timestamp()) // 43200 * EXTRA_PER_RUN) % len(extra)   # muda a cada 12h
        combos += [extra[(start + i) % len(extra)] for i in range(min(EXTRA_PER_RUN, len(extra)))]
    for c, q in combos:
        try:
            r = api("search", part="id", q=q, type="video", videoDuration="short", order="viewCount",
                    publishedAfter=ago(days=7), regionCode=c, maxResults=50)
        except Exception as e: print("AVISO", c, q, e); continue
        for it in r.get("items", []): found[it["id"]["videoId"]].add(c)
    old = [r[0] for r in db.execute("SELECT id FROM videos WHERE published>?", (ago(days=14),))]
    t, chs = iso(now()), set()
    for grp in chunks(list(set(found) | set(old))):
        for v in api("videos", part="snippet,statistics,contentDetails", id=",".join(grp)).get("items", []):
            s, st = v["snippet"], v.get("statistics", {})
            if dur(v["contentDetails"]["duration"]) > 180: continue
            ex = db.execute("SELECT countries FROM videos WHERE id=?", (v["id"],)).fetchone()
            cs = set(found.get(v["id"], [])) | set((ex[0] if ex else "").split(",")) - {""}
            db.execute("""INSERT INTO videos(id,countries,channel_id,title,published,duration,tags,first_seen,descr) VALUES(?,?,?,?,?,?,?,?,?)
                       ON CONFLICT(id) DO UPDATE SET countries=excluded.countries,descr=excluded.descr""",
                       (v["id"], ",".join(sorted(cs)), s["channelId"], s["title"], s["publishedAt"], dur(v["contentDetails"]["duration"]),
                        json.dumps(s.get("tags", [])[:15]), t, (s.get("description") or "")[:400]))
            g = lambda k: int(st[k]) if k in st else None
            db.execute("INSERT INTO snaps VALUES(?,?,?,?,?)", (v["id"], t, g("viewCount"), g("likeCount"), g("commentCount")))
            chs.add(s["channelId"])
    for grp in chunks(list(chs)):
        for c in api("channels", part="snippet,statistics", id=",".join(grp)).get("items", []):
            st = c["statistics"]
            db.execute("REPLACE INTO channels VALUES(?,?,?,?)", (c["id"], c["snippet"]["title"],
                       None if st.get("hiddenSubscriberCount") else int(st.get("subscriberCount", 0)), t))
    db.commit()

# ---------------- tendências ----------------
def terms(title, tags, common):
    t = {x.lower() for x in re.findall(r"#(\w{3,})", title)} | {x.lower().replace(" ", "") for x in json.loads(tags or "[]") if 3 <= len(x) <= 30}
    w = re.findall(r"\w{3,}", re.sub(r"#\w+", "", title.lower()))
    t |= {a + " " + b for a, b in zip(w, w[1:]) if a not in common and b not in common}
    return {x for x in t if x not in STOP}

def vtext(x): return " ".join([x["title"], " ".join(json.loads(x["tags"] or "[]")), x.get("descr") or ""]).lower()

def category(k, vids=()):
    """Vota pelo termo (peso 3) e pelo texto dos vídeos do grupo (título, tags, descrição)."""
    votes = {}
    for n, ws in CATS:
        ws = ws.split(); v = 3 * any(w in k for w in ws)
        v += sum(1 for x in vids if any(w in vtext(x).replace("#", "").replace(" ", "") or w in vtext(x) for w in ws))
        votes[n] = v
    best = max(CATS, key=lambda c: votes[c[0]])[0]
    return best if votes[best] >= 3 or (vids and votes[best] >= .3 * len(vids)) else "Entretenimento/Outros"

def build(db):
    rows = db.execute("""SELECT v.id,v.countries,v.channel_id,v.title,v.published,v.tags,v.descr,s.views,c.subs,c.title ch FROM videos v
      JOIN snaps s ON s.vid=v.id AND s.ts=(SELECT MAX(ts) FROM snaps WHERE vid=v.id) LEFT JOIN channels c ON c.id=v.channel_id
      WHERE v.published>? AND s.views IS NOT NULL""", (ago(days=14),)).fetchall()
    df = defaultdict(int)
    for r in rows:
        for w in set(re.findall(r"\w{3,}", r["title"].lower())): df[w] += 1
    common = {w for w, n in df.items() if n > max(5, .08 * len(rows))}
    idx = defaultdict(list)
    for r in rows:
        age = max(1, (now() - parse(r["published"])).total_seconds() / 3600)
        d = dict(r); d["vph"] = r["views"] / age; d["age"] = age
        d["url"] = "https://www.youtube.com/shorts/" + r["id"]; d["ch_url"] = "https://www.youtube.com/channel/" + r["channel_id"]
        for k in terms(r["title"], r["tags"], common): idx[k].append(d)
        if d["subs"] is not None and d["subs"] < 20000 and d["views"] >= 100000 and age <= 72:
            alert(db, "canal_pequeno", r["id"], f"Canal pequeno ({d['subs']} inscritos) com {d['views']:,} views em {age:.0f}h: {d['title']} {d['url']}")
    cand = sorted([(k, v) for k, v in idx.items() if len(v) >= 3 and len({x['channel_id'] for x in v}) >= 2],
                  key=lambda kv: (-len({x['channel_id'] for x in kv[1]}), -len(kv[1])))
    out, taken = [], []
    for k, v in cand:
        s = {x["id"] for x in v}
        if any(len(s & o) / len(s | o) > .6 for o in taken): continue
        taken.append(s); chn = defaultdict(int)
        for x in v: chn[x["channel_id"]] += 1
        top = sorted(v, key=lambda x: -x["views"])
        n3d = sum(1 for x in v if M3D.search(vtext(x)))
        cat = "Animação 3D/Blender" if n3d / len(v) >= .5 else category(k, v)
        out.append(dict(key=k, name=k, category=cat, anim3d=round(n3d / len(v), 2), blender=any("blender" in vtext(x) for x in v), countries=sorted({c for x in v for c in x["countries"].split(",") if c}),
            videos=len(v), channels=len(chn), views=sum(x["views"] for x in v), vph=round(statistics.median(x["vph"] for x in v), 1),
            max_views=top[0]["views"], small=sum(1 for x in v if x["subs"] is not None and x["subs"] < 50000 and x["views"] >= 100000),
            rep=sum(1 for n in chn.values() if n >= 2) / len(chn),
            top=[{k2: x[k2] for k2 in ("title", "ch", "url", "ch_url", "views", "published", "subs")} for x in top[:5]]))
        if len(out) >= 60: break
    return out

def brazil(term):
    if not term.isascii(): return None
    r = api("search", part="id", q=term, type="video", videoDuration="short", regionCode="BR", relevanceLanguage="pt",
            publishedAfter=ago(days=90), maxResults=50)
    ids = [i["id"]["videoId"] for i in r.get("items", [])]
    items = api("videos", part="snippet,statistics", id=",".join(ids)).get("items", []) if ids else []
    ws = term.lower().replace("#", "").split()
    m = [v for v in items if all(w in (v["snippet"]["title"] + " " + " ".join(v["snippet"].get("tags", [])) + v["snippet"]["description"]).lower() for w in ws)]
    return dict(videos=len(m), channels=len({v["snippet"]["channelId"] for v in m}), ts=iso(now()),
                views=sum(int(v["statistics"].get("viewCount", 0)) for v in m),
                sample=[{"title": v["snippet"]["title"], "url": "https://www.youtube.com/watch?v=" + v["id"]} for v in m[:3]])

# ---------------- score ----------------
def score(t, days):
    P, b = {}, t["brazil"]
    P["crescimento_internacional"] = (25, 25 * min(1, math.log10(1 + t["vph"]) / 4))
    P["baixa_concorrencia_br"] = (25, 25 * max(0, 1 - b["channels"] / 15)) if b else None
    P["potencial_viralizacao"] = (20, 20 * min(1, .5 * min(1, t["small"] / 3) + .5 * min(1, math.log10(1 + t["max_views"]) / 7)))
    ad = (t.get("analysis") or {}).get("adaptabilidade")
    P["facilidade_adaptacao"] = (15, 15 * max(0, min(1, float(ad)))) if ad is not None else None
    P["serie_de_videos"] = (10, 10 * min(1, t["rep"] / .5))
    P["longevidade"] = (5, 5 * min(1, days / 7)) if days >= 2 else None
    got = [v for v in P.values() if v]; mx = sum(a for a, _ in got)
    return round(100 * sum(x for _, x in got) / mx), mx, {k: (None if v is None else [v[0], round(v[1], 1)]) for k, v in P.items()}

def level(sc, b, an):
    if an and (an.get("descartar") or an.get("tendencia_real") is False): return 5
    if b is None: return None
    n = b["channels"]
    if sc >= 70 and n <= 3: return 1
    if sc >= 55 and n <= 8: return 2
    return 4 if n >= 15 or sc < 35 else 3
LEVELS = {1: "Muito alta", 2: "Alta", 3: "Média", 4: "Baixa", 5: "Descartada", None: "Não verificável"}

# ---------------- IA ----------------
def analyze(t):
    vids = "\n".join(f"- {x['title']} | {x['ch']} | {x['views']:,} views | {x['published'][:10]} | {x['url']}" for x in t["top"])
    p = f"""Termo detectado: "{t['name']}" em {', '.join(t['countries'])} ({t['videos']} vídeos, {t['channels']} canais). Vídeos reais:\n{vids}
Concorrência BR medida: {json.dumps(t['brazil'], ensure_ascii=False)}
Baseie-se SOMENTE nesses dados; marque inferências com "(inferência)". Não copie vídeos: proponha conteúdo original.
Responda só JSON com chaves: tendencia_real(bool; false se o termo não for formato/conceito coerente), descartar(bool), explicacao, por_que_funciona,
publico, diferencial, roteiro, edicao, adaptacao_brasil, ideias(5 strings), titulos_pt(5), ganchos_3s(5), ctas(3), dificuldade, potencial_serie, adaptabilidade(0 a 1),
formato_visual (ex.: "animação 3D", "live action", "gameplay", "2D"), producao_blender (se der para fazer em animação 3D no Blender: personagens/assets,
cenário, câmera, animações-chave, duração e tempo estimado de produção; senão string vazia).
Este grupo tem {round(100 * t.get('anim3d', 0))}% dos vídeos marcados como animação 3D/CGI."""
    body = json.dumps({"model": MODEL, "max_tokens": 2500, "messages": [{"role": "user", "content": p}]}).encode()
    rq = urllib.request.Request("https://api.anthropic.com/v1/messages", body,
        {"x-api-key": ANT, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    txt = json.load(urllib.request.urlopen(rq, timeout=120))["content"][0]["text"]
    return json.loads(re.search(r"\{.*\}", txt, re.S).group())

# ---------------- alertas ----------------
def alert(db, kind, key, msg):
    if not db.execute("SELECT 1 FROM alerts WHERE kind=? AND key=? AND ts>?", (kind, key, ago(days=7))).fetchone():
        db.execute("INSERT INTO alerts(ts,kind,key,msg) VALUES(?,?,?,?)", (iso(now()), kind, key, msg))

def notify(db):
    for ts, kind, key, msg in db.execute("SELECT ts,kind,key,msg FROM alerts WHERE sent=0").fetchall():
        ok = False; text = f"[Radar Shorts] {kind}: {msg}"
        if os.getenv("TELEGRAM_BOT_TOKEN"):
            urllib.request.urlopen(f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN']}/sendMessage",
                urllib.parse.urlencode({"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": text}).encode(), timeout=20); ok = True
        if os.getenv("SMTP_HOST") and os.getenv("ALERT_EMAIL"):
            m = EmailMessage(); m["Subject"] = f"Radar Shorts: {kind}"; m["From"] = os.environ["SMTP_USER"]; m["To"] = os.environ["ALERT_EMAIL"]; m.set_content(text)
            with smtplib.SMTP_SSL(os.environ["SMTP_HOST"], 465) as s: s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASS"]); s.send_message(m)
            ok = True
        if ok: db.execute("UPDATE alerts SET sent=1 WHERE ts=? AND kind=? AND key=?", (ts, kind, key))

# ---------------- pipeline ----------------
def run(db):
    collect(db); trends = build(db); t0 = iso(now())
    prev = {r["key"]: r for r in db.execute("SELECT * FROM trends")}
    trends.sort(key=lambda t: -t["vph"] * t["channels"])
    for i, t in enumerate(trends):
        p = prev.get(t["key"]); pd = json.loads(p["data"]) if p else {}
        old_br = pd.get("brazil"); fresh = old_br and old_br.get("ts", "") > ago(days=3)
        if fresh or i >= BR_CHECKS or not t["name"].isascii(): t["brazil"] = old_br if fresh else None
        else:
            try: t["brazil"] = brazil(t["name"])
            except Exception as e: print("AVISO BR", t["name"], e); t["brazil"] = old_br
        t["first_seen"] = p["first_seen"] if p else t0
        t["analysis"] = json.loads(p["analysis"]) if p and p["analysis"] else None
        days = db.execute("SELECT COUNT(DISTINCT substr(ts,1,10)) FROM hist WHERE key=?", (t["key"],)).fetchone()[0]
        t["score"], t["confidence"], t["parts"] = score(t, days)
        if ANT and t["score"] >= 45 and (not t["analysis"] or p["analysis_ts"] < ago(days=7)) and i < 12:
            try:
                t["analysis"] = analyze(t); t["score"], t["confidence"], t["parts"] = score(t, days)
                prev_ts = t0
            except Exception as e: print("AVISO IA", t["name"], e); prev_ts = p["analysis_ts"] if p else None
        else: prev_ts = p["analysis_ts"] if p else None
        t["level"] = level(t["score"], t["brazil"], t["analysis"])
        h = db.execute("SELECT vph,br FROM hist WHERE key=? ORDER BY ts DESC LIMIT 1", (t["key"],)).fetchone()
        t["status"] = ("novo" if not p or t["first_seen"] > ago(days=2) else "crescendo" if h and t["vph"] >= h[0] * 1.2
                       else "perdendo força" if h and t["vph"] <= h[0] * .6 else "estável")
        brn = t["brazil"]["channels"] if t["brazil"] else None
        if not p and t["vph"] >= 500: alert(db, "tendencia_nova", t["key"], f"'{t['name']}' começou a crescer ({t['vph']:.0f} views/h, {t['channels']} canais).")
        if t["level"] in (1, 2): alert(db, "alto_potencial_br", t["key"], f"'{t['name']}' score {t['score']} e concorrência BR {LEVELS[t['level']]}.")
        if len(t["countries"]) >= 3 and not p: alert(db, "multi_pais", t["key"], f"'{t['name']}' aparece em {', '.join(t['countries'])}.")
        if h and brn is not None and h[1] is not None and 0 < brn and brn > h[1] and brn <= 5:
            alert(db, "chegando_ao_brasil", t["key"], f"'{t['name']}' começou a aparecer no Brasil ({h[1]} → {brn} canais).")
        db.execute("REPLACE INTO trends VALUES(?,?,?,?,?,?)", (t["key"], t["first_seen"], t0, json.dumps(t, ensure_ascii=False),
                   json.dumps(t["analysis"], ensure_ascii=False) if t["analysis"] else None, prev_ts))
        db.execute("INSERT INTO hist VALUES(?,?,?,?,?,?,?)", (t["key"], t0, t["score"], t["vph"], t["views"], t["videos"], brn))
    db.commit(); notify(db); export(db)
    if now().weekday() == 0: report(db)
    db.commit()

def export(db):
    ts = []
    for r in db.execute("SELECT * FROM trends"):
        t = json.loads(r["data"]); t["last_seen"] = r["last_seen"]
        if r["last_seen"] < ago(days=3): t["status"] = "perdendo força"
        t["hist"] = [dict(x) for x in db.execute("SELECT ts,score,vph,br FROM hist WHERE key=? ORDER BY ts", (r["key"],))]
        t["level_name"] = LEVELS[t["level"]]; ts.append(t)
    ts.sort(key=lambda t: (-t["score"], -t["confidence"]))
    al = [dict(r) for r in db.execute("SELECT ts,kind,key,msg FROM alerts ORDER BY ts DESC LIMIT 100")]
    cc = defaultdict(int)
    for t in ts:
        for c in t["countries"]: cc[c] += 1
    ov = dict(total=len(ts), novas=sum(t["status"] == "novo" for t in ts), crescendo=sum(t["status"] == "crescendo" for t in ts),
              perdendo=sum(t["status"] == "perdendo força" for t in ts), melhores=sum(t["level"] in (1, 2) for t in ts),
              anim3d=sum(t.get("anim3d", 0) >= .3 for t in ts), paises=dict(cc))
    json.dump(dict(generated=iso(now()), overview=ov, trends=ts, alerts=al), open("docs/data.json", "w"), ensure_ascii=False)

def report(db):
    wk = ago(days=7); L = [f"# Relatório semanal Radar Shorts, {now():%Y-%m-%d}\n"]
    for title, q in [("Novas tendências", "SELECT data FROM trends WHERE first_seen>?"), ("Perdendo força (não vistas há 3+ dias)", "SELECT data FROM trends WHERE last_seen<? AND last_seen>?")]:
        args = (wk,) if "first_seen" in q else (ago(days=3), wk)
        L.append(f"## {title}")
        for (d,) in db.execute(q + " LIMIT 15", args):
            t = json.loads(d); L.append(f"- **{t['name']}** ({', '.join(t['countries'])}) score {t['score']}, {t['top'][0]['url']}")
    L.append("\n## Maiores scores"); 
    for (d,) in db.execute("SELECT data FROM trends ORDER BY json_extract(data,'$.score') DESC LIMIT 10"):
        t = json.loads(d); L.append(f"- **{t['name']}** score {t['score']} (confiança {t['confidence']}%), BR: {LEVELS[t['level']]}")
    L.append(f"\n## Alertas da semana: {db.execute('SELECT COUNT(*) FROM alerts WHERE ts>?', (wk,)).fetchone()[0]}")
    open(f"docs/reports/{now():%Y-%m-%d}.md", "w").write("\n".join(L))

if __name__ == "__main__":
    os.makedirs(os.path.dirname(DB) or ".", exist_ok=True); db = sqlite3.connect(DB); db.row_factory = sqlite3.Row; db.executescript(SCHEMA)
    for m in MIGRATIONS:
        try: db.execute(m)
        except sqlite3.OperationalError: pass
    if sys.argv[1:] == ["report"]: report(db)
    else:
        if not KEY: sys.exit("Defina YOUTUBE_API_KEY")
        run(db)
