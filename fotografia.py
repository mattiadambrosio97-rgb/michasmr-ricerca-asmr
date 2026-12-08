"""Fotografia giornaliera dei contatori pubblici di YouTube per i canali di canali.csv.

Per ogni canale legge le playlist nascoste UULF (lunghi), UUSH (short), UULV (live) e UU (tutti),
poi statistiche e metadati di ogni video. Scrive:
  dati/contatori/AAAA-MM-GG.csv.gz   canale, video, tipo, views, like, commenti (uno al giorno)
  dati/canali/AAAA-MM-GG.csv         iscritti, views e video di ogni canale
  dati/video/<id canale>.csv         metadati, riscritti solo se cambiano
  dati/registro.csv                  una riga per esecuzione

Uso: python fotografia.py [--locale] [--solo ID,ID] [--uscita CARTELLA]
  --locale  usa il token OAuth del PC (prove); altrimenti la chiave in YOUTUBE_API_KEY.
Si ferma da solo quando sono passati 90 giorni dal primo file dei contatori.
"""
import csv, datetime, gzip, io, os, pathlib, sys, time
from zoneinfo import ZoneInfo

sys.stdout.reconfigure(encoding="utf-8")
GIORNI_MAX = 90          # deciso da Mattia l'8/12/2026
ANOMALIE_MAX = 5         # canali saltati prima di fermarsi
QUI = pathlib.Path(__file__).resolve().parent
arg = sys.argv[1:]
uscita = pathlib.Path(arg[arg.index("--uscita") + 1]) if "--uscita" in arg else QUI / "dati"
solo = arg[arg.index("--solo") + 1].split(",") if "--solo" in arg else None
roma = datetime.datetime.now(ZoneInfo("Europe/Rome"))
oggi = roma.date()


def registra(**campi):
    f = uscita / "registro.csv"
    nuovo = not f.exists()
    with open(f, "a", encoding="utf-8", newline="") as h:
        w = csv.writer(h)
        if nuovo:
            w.writerow(["data", "ora", "canali_letti", "canali_saltati", "video", "senza_tipo", "scartati", "unita", "nota"])
        w.writerow([oggi.isoformat(), roma.strftime("%H:%M"), campi.get("letti", 0), campi.get("saltati", 0),
                    campi.get("video", 0), campi.get("senza_tipo", 0), campi.get("scartati", 0),
                    campi.get("unita", 0), campi.get("nota", "")])


uscita.mkdir(parents=True, exist_ok=True)
(uscita / "contatori").mkdir(exist_ok=True)
(uscita / "canali").mkdir(exist_ok=True)
(uscita / "video").mkdir(exist_ok=True)

# Fine del periodo: 90 giorni dal file dei contatori più vecchio
vecchi = sorted(p.name[:10] for p in (uscita / "contatori").glob("*.csv.gz"))
if vecchi:
    passati = (oggi - datetime.date.fromisoformat(vecchi[0])).days
    if passati >= GIORNI_MAX:
        registra(nota=f"periodo finito: {passati} giorni dal {vecchi[0]}, nessuna fotografia")
        print(f"Periodo finito ({passati} giorni dal {vecchi[0]}): nessuna fotografia.")
        sys.exit(0)

if "--locale" in arg:
    sys.path.insert(0, r"C:/Users/matti/.claude/skills/youtube-skill")
    from youtube_skill import get_service
    yt = get_service("mattia")
else:
    chiave = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if not chiave:
        sys.exit("ERRORE: manca YOUTUBE_API_KEY (segreto del repository). Nessuna fotografia.")
    from googleapiclient.discovery import build
    yt = build("youtube", "v3", developerKey=chiave, cache_discovery=False)

unita = 0


def chiama(richiesta):
    """Esegue una richiesta all'API con tre tentativi sugli errori temporanei."""
    global unita
    for prova in range(3):
        try:
            unita += 1
            return richiesta.execute()
        except Exception as e:  # noqa: BLE001
            testo = str(e)
            if "playlistNotFound" in testo or "quotaExceeded" in testo or prova == 2:
                raise
            time.sleep(5 * (prova + 1))


def playlist(pid):
    ids, tok = [], None
    while True:
        try:
            r = chiama(yt.playlistItems().list(part="contentDetails", playlistId=pid, maxResults=50, pageToken=tok))
        except Exception as e:  # noqa: BLE001
            if "playlistNotFound" in str(e):
                return ids
            raise
        ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
        tok = r.get("nextPageToken")
        if not tok:
            return ids


canali = list(csv.DictReader(open(QUI / "canali.csv", encoding="utf-8")))
if solo:
    canali = [c for c in canali if c["id"] in solo]

# Dati dei canali: iscritti, views, numero di video
info = {}
for i in range(0, len(canali), 50):
    r = chiama(yt.channels().list(part="statistics", id=",".join(c["id"] for c in canali[i:i + 50])))
    for it in r.get("items", []):
        info[it["id"]] = it.get("statistics", {})

contatori, saltati, senza_tipo_tot, scartati_tot, video_tot = [], [], 0, 0, 0
metadati = {}
for c in canali:
    cid, base = c["id"], c["id"][2:]
    try:
        tipo = {}
        for pref, t in (("UULF", "lungo"), ("UUSH", "short"), ("UULV", "live")):
            for v in playlist(pref + base):
                tipo[v] = t
        tutti = list(dict.fromkeys(playlist("UU" + base)))
        if not tutti:
            raise RuntimeError("nessun video nella playlist UU")
        righe_meta, letti = [], set()
        for i in range(0, len(tutti), 50):
            r = chiama(yt.videos().list(part="statistics,contentDetails,snippet", id=",".join(tutti[i:i + 50])))
            for v in r.get("items", []):
                st, sn = v.get("statistics", {}), v["snippet"]
                t = tipo.get(v["id"], "?")
                letti.add(v["id"])
                contatori.append([cid, v["id"], t, st.get("viewCount", ""), st.get("likeCount", ""), st.get("commentCount", "")])
                righe_meta.append([v["id"], t, sn.get("publishedAt", ""), v["contentDetails"].get("duration", ""),
                                   sn.get("title", ""), " | ".join(sn.get("tags", [])), sn.get("description", "")])
        senza = sum(1 for x in righe_meta if x[1] == "?")
        scartati = len(tutti) - len(letti)   # video privati o tolti fra le due chiamate
        senza_tipo_tot += senza; scartati_tot += scartati; video_tot += len(letti)
        metadati[cid] = sorted(righe_meta)
        n = {t: sum(1 for x in righe_meta if x[1] == t) for t in ("lungo", "short", "live")}
        print(f"{c['nome']}: {len(tutti)} caricamenti = {n['lungo']} lunghi + {n['short']} short + {n['live']} live"
              f" + {senza} senza tipo; scartati {scartati}")
    except Exception as e:  # noqa: BLE001
        if "quotaExceeded" in str(e):
            registra(letti=len(metadati), saltati=len(saltati), unita=unita, nota="quota esaurita: fotografia non scritta")
            sys.exit("ERRORE: quota di YouTube esaurita. Nessuna fotografia scritta.")
        saltati.append(c["nome"])
        print(f"SALTATO {c['nome']} ({cid}): {e}")
        if len(saltati) >= ANOMALIE_MAX:
            registra(letti=len(metadati), saltati=len(saltati), unita=unita,
                     nota="fermata dopo troppi canali saltati: " + "; ".join(saltati))
            sys.exit(f"ERRORE: {len(saltati)} canali saltati, mi fermo senza scrivere la fotografia.")

# Scrittura: prima file temporanei, poi rinomina
def scrivi_gz(percorso, intest, righe):
    tmp = percorso.with_name(percorso.name + ".tmp")
    buf = io.StringIO(); w = csv.writer(buf); w.writerow(intest); w.writerows(righe)
    with gzip.GzipFile(tmp, "wb", mtime=0) as g:
        g.write(buf.getvalue().encode("utf-8"))
    os.replace(tmp, percorso)


scrivi_gz(uscita / "contatori" / f"{oggi.isoformat()}.csv.gz",
          ["canale", "video", "tipo", "views", "like", "commenti"], sorted(contatori))

tmp = uscita / "canali" / f"{oggi.isoformat()}.csv.tmp"
with open(tmp, "w", encoding="utf-8", newline="") as h:
    w = csv.writer(h); w.writerow(["canale", "ora", "iscritti", "views", "video"])
    for c in canali:
        s = info.get(c["id"], {})
        w.writerow([c["id"], roma.strftime("%Y-%m-%dT%H:%M%z"), s.get("subscriberCount", ""), s.get("viewCount", ""), s.get("videoCount", "")])
os.replace(tmp, uscita / "canali" / f"{oggi.isoformat()}.csv")

cambiati = 0
for cid, righe in metadati.items():
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n")
    w.writerow(["video", "tipo", "pubblicato", "durata", "titolo", "tag", "descrizione"]); w.writerows(righe)
    f = uscita / "video" / f"{cid}.csv"
    dati = buf.getvalue().encode("utf-8")
    if not f.exists() or f.read_bytes() != dati:
        tmp = f.with_name(f.name + ".tmp")
        tmp.write_bytes(dati)
        os.replace(tmp, f); cambiati += 1

nota = ("saltati: " + "; ".join(saltati)) if saltati else ""
registra(letti=len(metadati), saltati=len(saltati), video=video_tot, senza_tipo=senza_tipo_tot,
         scartati=scartati_tot, unita=unita, nota=nota)
print(f"Fotografia {oggi}: {len(metadati)} canali, {video_tot} video, {senza_tipo_tot} senza tipo, "
      f"{scartati_tot} scartati, {len(saltati)} canali saltati, {cambiati} file di metadati aggiornati, {unita} unità.")
