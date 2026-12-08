"""Genera docs/index.html e docs/dati.json dai dati di fotografia.py.

Uso: python genera_pagina.py [--dati CARTELLA] [--docs CARTELLA]
Due colonne di views per canale e formato:
  - tutto il canale nel periodo: differenza video per video fra la fotografia di 30 giorni prima
    (o la prima successiva) e l'ultima;
  - video usciti negli ultimi 30 giorni: somma delle views attuali dei video pubblicati in quei giorni.
"""
import csv, datetime, glob, gzip, html, json, os, pathlib, statistics, sys
from zoneinfo import ZoneInfo

sys.stdout.reconfigure(encoding="utf-8")
csv.field_size_limit(10_000_000)
QUI = pathlib.Path(__file__).resolve().parent
arg = sys.argv[1:]
DATI = pathlib.Path(arg[arg.index("--dati") + 1]) if "--dati" in arg else QUI / "dati"
DOCS = pathlib.Path(arg[arg.index("--docs") + 1]) if "--docs" in arg else QUI / "docs"
ROMA = ZoneInfo("Europe/Rome")
FORMATI = ("lungo", "short", "live")
MERCATI = ["Italia", "LATAM", "Spagna", "USA", "Regno Unito", "Germania"]

T = {
    "it": {
        "titolo": "Canali ASMR: views e formati, aggiornati ogni giorno",
        "intro": "{n} canali in sei mercati, con i numeri pubblici di YouTube. Ultima lettura: {quando}.",
        "senza_periodo": "Le views di tutto il canale si contano dall’{inizio}: dalla prossima lettura compare il primo giorno, dopo 30 giorni il mese intero.",
        "con_periodo": "Le views di tutto il canale coprono gli ultimi {g} giorni{resto}.",
        "mese_dal": ": il mese intero arriva il {data}",
        "mercati": {"Italia": "Italia", "LATAM": "LATAM", "Spagna": "Spagna", "USA": "USA", "Regno Unito": "Regno Unito", "Germania": "Germania"},
        "altri": "Altri canali",
        "formati": {"lungo": "Lunghi", "short": "Short", "live": "Live"},
        "col_canale": "Canale",
        "col_iscritti": "Iscritti",
        "col_fuori": "Fuori scala (12 mesi)",
        "volte": "il più forte ×{x}",
        "pochi": "pochi video",
        "col_periodo": "Tutto il canale, ultimi {g} giorni",
        "col_periodo1": "Tutto il canale, ultimo giorno",
        "con_periodo1": "Le views di tutto il canale coprono l’ultimo giorno{resto}.",
        "col_usciti": "Video usciti negli ultimi 30 giorni",
        "video": "{n} video",
        "meta": "{isc} iscritti · {tot} video: {lu} lunghi, {sh} short, {li} live",
        "approfondito": " · analisi approfondita in arrivo",
        "fuori_scala": "Video lunghi fuori scala negli ultimi 12 mesi: {n}. Il più forte: <a href=\"{url}\">«{titolo}»</a>, {x} volte la mediana del canale.",
        "fuori_scala_zero": "Nessun video lungo fuori scala negli ultimi 12 mesi.",
        "guadagni": "Guadagni stimati: in arrivo.",
        "lingua": "Lingua",
        "nav": "Mercati",
        "come_titolo": "Come leggere i numeri",
        "come": [
            "<strong>Tutto il canale:</strong> le views prese da tutti i video del canale, vecchi e nuovi, nel periodo indicato. Ogni giorno leggiamo le views di ogni video e facciamo la differenza video per video.",
            "<strong>Video usciti negli ultimi 30 giorni:</strong> la somma delle views attuali dei video pubblicati negli ultimi 30 giorni. È esatta da subito, ma non conta le views dei video più vecchi, che per molti canali sono la maggior parte.",
            "<strong>Lunghi, short e live:</strong> il formato di ogni video lo indica YouTube stesso, non la durata.",
            "<strong>Fuori scala:</strong> quanti video lunghi degli ultimi 12 mesi hanno almeno tre volte le views della mediana dei lunghi del canale, esclusi quelli usciti da meno di 30 giorni. «×13,8» vuol dire che il più forte ha 13,8 volte quelle views; il link apre il video.",
            "<strong>Guadagni:</strong> saranno stime fatte con le views pubbliche e con l’RPM medio di ogni mercato, non ricavi dichiarati dai creator.",
            "Dal 15 dicembre 2026 si aggiungono le views dal 9 novembre all’8 dicembre, ricostruite con i totali di Social Blade e con la quota dei formati misurata qui.",
        ],
        "piede": "Dati pubblici di YouTube letti ogni giorno. Pagina preparata per MichASMR.",
        "mesi": ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"],
        "quando": "{g} {m} {a}, ore {ora}",
        "data": "{g} {m}",
    },
    "es": {
        "titolo": "Canales de ASMR: vistas y formatos, actualizados cada día",
        "intro": "{n} canales en seis mercados, con los números públicos de YouTube. Última lectura: {quando}.",
        "senza_periodo": "Las vistas de todo el canal se cuentan desde el {inizio}: con la próxima lectura aparece el primer día y, después de 30 días, el mes completo.",
        "con_periodo": "Las vistas de todo el canal cubren los últimos {g} días{resto}.",
        "mese_dal": ": el mes completo llega el {data}",
        "mercati": {"Italia": "Italia", "LATAM": "LATAM", "Spagna": "España", "USA": "EE. UU.", "Regno Unito": "Reino Unido", "Germania": "Alemania"},
        "altri": "Otros canales",
        "formati": {"lungo": "Largos", "short": "Shorts", "live": "Directos"},
        "col_canale": "Canal",
        "col_iscritti": "Suscriptores",
        "col_fuori": "Fuera de lo común (12 meses)",
        "volte": "el más fuerte ×{x}",
        "pochi": "pocos videos",
        "col_periodo": "Todo el canal, últimos {g} días",
        "col_periodo1": "Todo el canal, último día",
        "con_periodo1": "Las vistas de todo el canal cubren el último día{resto}.",
        "col_usciti": "Videos publicados en los últimos 30 días",
        "video": "{n} videos",
        "video1": "{n} video",
        "meta": "{isc} suscriptores · {tot} videos: {lu} largos, {sh} shorts, {li} directos",
        "approfondito": " · análisis a fondo en camino",
        "fuori_scala": "Videos largos fuera de lo común en los últimos 12 meses: {n}. El más fuerte: <a href=\"{url}\">«{titolo}»</a>, {x} veces la mediana del canal.",
        "fuori_scala_zero": "Ningún video largo fuera de lo común en los últimos 12 meses.",
        "guadagni": "Ingresos estimados: en camino.",
        "lingua": "Idioma",
        "nav": "Mercados",
        "come_titolo": "Cómo leer los números",
        "come": [
            "<strong>Todo el canal:</strong> las vistas de todos los videos del canal, antiguos y nuevos, en el periodo indicado. Cada día leemos las vistas de cada video y calculamos la diferencia video por video.",
            "<strong>Videos publicados en los últimos 30 días:</strong> la suma de las vistas actuales de los videos publicados en los últimos 30 días. Es exacta desde el primer día, pero no cuenta las vistas de los videos más antiguos, que en muchos canales son la mayoría.",
            "<strong>Largos, shorts y directos:</strong> el formato de cada video lo indica el propio YouTube, no la duración.",
            "<strong>Fuera de lo común:</strong> cuántos videos largos de los últimos 12 meses tienen al menos el triple de vistas que la mediana de los largos del canal, sin contar los que tienen menos de 30 días. «×13,8» significa que el más fuerte tiene 13,8 veces esas vistas; el enlace abre el video.",
            "<strong>Ingresos:</strong> serán estimaciones hechas con las vistas públicas y con el RPM medio de cada mercado, no ingresos declarados por los creadores.",
            "A partir del 15 de diciembre de 2026 se añaden las vistas del 9 de noviembre al 8 de diciembre, reconstruidas con los totales de Social Blade y con la proporción de formatos medida aquí.",
        ],
        "piede": "Datos públicos de YouTube leídos cada día. Página preparada para MichASMR.",
        "mesi": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
        "quando": "{g} de {m} de {a}, {ora}",
        "data": "{g} de {m}",
    },
}


def num(x):
    return f"{int(x):,}".replace(",", ".")


def leggi_gz(p):
    with gzip.open(p, "rt", encoding="utf-8") as h:
        return list(csv.DictReader(h))


def data_roma(s):
    if not s:
        return None
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(ROMA).date()


canali = list(csv.DictReader(open(QUI / "canali.csv", encoding="utf-8")))
file_cont = sorted(glob.glob(str(DATI / "contatori" / "*.csv.gz")))
if not file_cont:
    sys.exit("ERRORE: nessun file dei contatori in " + str(DATI / "contatori"))
date_cont = {datetime.date.fromisoformat(os.path.basename(f)[:10]): f for f in file_cont}
ultima = max(date_cont)
inizio = min(date_cont)
cont_ult = leggi_gz(date_cont[ultima])
# Fotografia di partenza: quella di 30 giorni prima o la prima successiva (Scelte tecniche 3)
candidati = [d for d in date_cont if ultima - datetime.timedelta(days=30) <= d < ultima]
base = min(candidati) if candidati else None
giorni = (ultima - base).days if base else None
cont_base = {}
if base:
    for r in leggi_gz(date_cont[base]):
        cont_base.setdefault(r["canale"], {})[r["video"]] = int(r["views"] or 0)

info = {}
file_can = sorted(glob.glob(str(DATI / "canali" / "*.csv")))
if file_can:
    for r in csv.DictReader(open(file_can[-1], encoding="utf-8")):
        info[r["canale"]] = r
ora_lettura = next((r["ora"] for r in info.values() if r.get("ora")), "")

per_canale = {}
for r in cont_ult:
    per_canale.setdefault(r["canale"], []).append(r)

risultati, anomalie = [], []
dal30 = ultima - datetime.timedelta(days=30)
for c in canali:
    cid = c["id"]
    righe = per_canale.get(cid, [])
    meta = {}
    fm = DATI / "video" / f"{cid}.csv"
    if fm.exists():
        for m in csv.DictReader(open(fm, encoding="utf-8")):
            meta[m["video"]] = m
    if not righe:
        anomalie.append(c["nome"])
    conta = {f: sum(1 for r in righe if r["tipo"] == f) for f in FORMATI}
    usciti = {f: [0, 0] for f in FORMATI}
    for r in righe:
        d = data_roma(meta.get(r["video"], {}).get("pubblicato", ""))
        if d and d >= dal30 and r["tipo"] in usciti:
            usciti[r["tipo"]][0] += int(r["views"] or 0)
            usciti[r["tipo"]][1] += 1
    periodo = None
    if base and cid in cont_base:
        vecchi = cont_base[cid]
        periodo = {f: 0 for f in FORMATI}
        for r in righe:
            if r["tipo"] not in periodo:
                continue
            ora = int(r["views"] or 0)
            periodo[r["tipo"]] += max(0, ora - vecchi[r["video"]]) if r["video"] in vecchi else ora
    # Fuori scala fra i lunghi degli ultimi 12 mesi con almeno 30 giorni (Scelte tecniche 7)
    lunghi = []
    for r in righe:
        if r["tipo"] != "lungo":
            continue
        d = data_roma(meta.get(r["video"], {}).get("pubblicato", ""))
        if d and ultima - datetime.timedelta(days=365) <= d <= dal30:
            lunghi.append((int(r["views"] or 0), r["video"], meta[r["video"]]["titolo"]))
    fuori = None
    if len(lunghi) >= 5:
        med = statistics.median(v for v, _, _ in lunghi)
        sopra = sorted([x for x in lunghi if med and x[0] >= 3 * med], reverse=True)
        fuori = {"mediana": med, "n": len(sopra),
                 "top": ({"video": sopra[0][1], "titolo": sopra[0][2], "volte": round(sopra[0][0] / med, 1)} if sopra else None)}
    inf = info.get(cid, {})
    risultati.append({**c, "iscritti": inf.get("iscritti", ""), "video_formato": conta,
                      "periodo": periodo, "usciti_30": {f: {"views": v[0], "video": v[1]} for f, v in usciti.items()},
                      "fuori_scala": fuori})

ricostruzione = {}
for f in sorted(glob.glob(str(DATI / "ricostruzione-*.csv"))):
    for r in csv.DictReader(open(f, encoding="utf-8")):
        ricostruzione[r.get("canale", "")] = r


def chiave(x):
    if x["periodo"]:
        return -x["periodo"]["lungo"]
    return -int(x["iscritti"] or 0)


def quando(lang):
    t = T[lang]
    if not ora_lettura:
        return f"{ultima.day} {t['mesi'][ultima.month - 1]} {ultima.year}"
    dt = datetime.datetime.strptime(ora_lettura, "%Y-%m-%dT%H:%M%z")
    return t["quando"].format(g=dt.day, m=t["mesi"][dt.month - 1], a=dt.year, ora=dt.strftime("%H:%M"))


def data_breve(lang, d):
    t = T[lang]
    return t["data"].format(g=d.day, m=t["mesi"][d.month - 1])


def cella_usciti(u, lang):
    t = T[lang]
    if u["video"] == 0:
        return "<td class=\"vuoto\">0</td>"
    etichetta = t.get("video1", t["video"]) if u["video"] == 1 else t["video"]
    return f"<td>{num(u['views'])}<span class=\"n\">{etichetta.format(n=u['video'])}</span></td>"


def riga(x, lang, mich=False):
    t = T[lang]
    e = html.escape
    vf = x["video_formato"]
    r = (f"<tr{' class=\"mich\"' if mich else ''}><th scope=\"row\" class=\"nome\">"
         f"<a href=\"https://www.youtube.com/channel/{x['id']}\">{e(x['nome'])}</a></th>"
         f"<td>{num(x['iscritti']) if x['iscritti'] else 'n.d.'}</td>")
    if giorni is not None:
        for f in FORMATI:
            if x["periodo"] is None:
                r += "<td class=\"vuoto\">n.d.</td>"
            elif vf[f] == 0:
                r += "<td class=\"vuoto\">0</td>"
            else:
                r += f"<td>{num(x['periodo'][f])}</td>"
    for f in FORMATI:
        r += cella_usciti(x["usciti_30"][f], lang)
    fs = x["fuori_scala"]
    if fs is None:
        r += f"<td class=\"vuoto\">{t['pochi']}</td>"
    elif fs["n"] and fs["top"]:
        volte = f"{fs['top']['volte']:.1f}".replace(".", ",")
        r += (f"<td>{fs['n']}<span class=\"n\"><a href=\"https://www.youtube.com/watch?v={fs['top']['video']}\" "
              f"title=\"{e(fs['top']['titolo'])}\">{t['volte'].format(x=volte)}</a></span></td>")
    else:
        r += "<td>0</td>"
    return r + "</tr>"


def tabella(lang, titolo_id, didascalia, righe_mich, princ, ris):
    t = T[lang]
    colonne = 2 + (3 if giorni is not None else 0) + 3 + 1
    sotto = "".join(f"<th scope=\"col\">{t['formati'][f]}</th>" for f in FORMATI)
    testa = (f"<tr><th scope=\"col\" rowspan=\"2\" class=\"nome\">{t['col_canale']}</th>"
             f"<th scope=\"col\" rowspan=\"2\">{t['col_iscritti']}</th>")
    if giorni is not None:
        testa += f"<th scope=\"colgroup\" colspan=\"3\" class=\"gruppo-col\">{(t['col_periodo1'] if giorni == 1 else t['col_periodo']).format(g=giorni)}</th>"
    testa += (f"<th scope=\"colgroup\" colspan=\"3\" class=\"gruppo-col\">{t['col_usciti']}</th>"
              f"<th scope=\"col\" rowspan=\"2\">{t['col_fuori']}</th></tr>")
    testa += "<tr>" + (sotto if giorni is not None else "") + sotto + "</tr>"
    corpo = "".join(riga(x, lang, True) for x in righe_mich) + "".join(riga(x, lang) for x in princ)
    if ris:
        corpo += (f"<tr class=\"separa\"><th colspan=\"{colonne}\" scope=\"colgroup\"><span>{t['altri']}</span></th></tr>"
                  + "".join(riga(x, lang) for x in ris))
    return (f"<div class=\"tabella\" tabindex=\"0\" role=\"region\" aria-labelledby=\"{titolo_id}\"><table>"
            f"<caption class=\"nascosto\">{didascalia}</caption>"
            f"<thead>{testa}</thead><tbody>{corpo}</tbody></table></div>")


def blocco(lang):
    t = T[lang]
    if giorni is None:
        stato = t["senza_periodo"].format(inizio=data_breve(lang, inizio))
    else:
        resto = t["mese_dal"].format(data=data_breve(lang, inizio + datetime.timedelta(days=30))) if giorni < 30 else ""
        stato = (t["con_periodo1"] if giorni == 1 else t["con_periodo"]).format(g=giorni, resto=resto)
    nav = "".join(f"<a href=\"#{lang}-{m.lower().replace(' ', '-')}\">{t['mercati'][m]}</a>" for m in MERCATI)
    out = [f"<div class=\"lingua\" lang=\"{lang}\"{' hidden' if lang == 'es' else ''}>",
           f"<header><h1>{t['titolo']}</h1><p>{t['intro'].format(n=len(canali), quando=quando(lang))} {stato}</p>",
           f"<nav aria-label=\"{t['nav']}\" class=\"mercati\">{nav}</nav></header><main>"]
    for m in MERCATI:
        sid = f"{lang}-{m.lower().replace(' ', '-')}"
        mich = [x for x in risultati if x["mercato"] == m and x["gruppo"] == "mich"]
        princ = sorted([x for x in risultati if x["mercato"] == m and x["gruppo"] == "principale"], key=chiave)
        ris = sorted([x for x in risultati if x["mercato"] == m and x["gruppo"] == "riserva"], key=chiave)
        out.append(f"<section id=\"{sid}\"><h2 id=\"{sid}-t\">{t['mercati'][m]}</h2>"
                   + tabella(lang, f"{sid}-t", t['mercati'][m], mich, princ, ris) + "</section>")
    out.append(f"<section id=\"{lang}-come\" class=\"prosa\"><h2>{t['come_titolo']}</h2>" + "".join(f"<p>{p}</p>" for p in t["come"]) + "</section>")
    out.append(f"</main><footer><p>{t['piede']}</p></footer></div>")
    return "".join(out)


CSS = """
:root{--testo:#1c1a1f;--tenue:#5d5862;--bordo:#e4dee6;--accento:#7a2d5d;--fondo:#fff;--tinta:#f6edf3;--sopra:#faf7fa;
--s1:4px;--s2:8px;--s3:12px;--s4:16px;--s5:24px;--s6:32px;--s7:48px;--s8:64px}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;scroll-behavior:smooth}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
body{margin:0;background:var(--fondo);color:var(--testo);font-family:ui-sans-serif,system-ui,"Segoe UI",sans-serif;font-size:1rem;line-height:1.6}
.pagina{width:calc(100% - 32px);margin:0 auto;padding:var(--s6) 0 var(--s8)}
header p,.prosa p,footer p{max-width:75ch}
h1{font-size:1.375rem;line-height:1.2;font-weight:700;margin:var(--s4) 0 var(--s4);max-width:40ch}
h2{font-size:1.25rem;line-height:1.2;font-weight:700;margin:var(--s7) 0 var(--s3)}
p{margin:0 0 var(--s3)}
a{color:var(--accento);text-underline-offset:2px}
.nascosto{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.barra{display:flex;flex-wrap:wrap;align-items:center;gap:var(--s2)}
.lingue button{min-height:48px;padding:var(--s3) var(--s5);border-radius:999px;border:1px solid var(--bordo);background:#fff;color:var(--testo);font:inherit;font-weight:600;cursor:pointer}
.lingue button[aria-pressed="true"]{background:var(--accento);border-color:var(--accento);color:#fff}
.lingue button:focus-visible,.mercati a:focus-visible,a:focus-visible,.tabella:focus-visible{outline:3px solid var(--accento);outline-offset:2px}
.mercati{display:flex;flex-wrap:wrap;gap:var(--s2);margin-top:var(--s4)}
.mercati a{display:inline-flex;align-items:center;min-height:44px;padding:0 var(--s4);border:1px solid var(--bordo);border-radius:999px;text-decoration:none;font-weight:600}
.tabella{overflow-x:auto;border:1px solid var(--bordo);border-radius:16px}
table{width:100%;border-collapse:separate;border-spacing:0;font-variant-numeric:tabular-nums}
th,td{padding:var(--s3) var(--s3);text-align:right;vertical-align:top;border-bottom:1px solid var(--bordo);white-space:nowrap;background:var(--fondo)}
thead th{font-size:.875rem;line-height:1.3;color:var(--tenue);font-weight:600;vertical-align:bottom}
thead th.gruppo-col{text-align:center;color:var(--testo);border-bottom:2px solid var(--accento)}
.nome{position:sticky;left:0;z-index:1;text-align:left;white-space:normal;min-width:8.5rem;max-width:11rem;box-shadow:1px 0 0 var(--bordo)}
tbody .nome{font-weight:600}
tbody tr:last-child th,tbody tr:last-child td{border-bottom:0}
tbody tr:hover th,tbody tr:hover td{background:var(--sopra)}
tr.mich th,tr.mich td{background:var(--tinta)}
tr.separa th{text-align:left;color:var(--tenue);font-size:.875rem;font-weight:600;background:var(--sopra)}
tr.separa span{position:sticky;left:var(--s3)}
.n{display:block;font-size:.875rem;color:var(--tenue)}
.vuoto{color:var(--tenue)}
footer{margin-top:var(--s7);font-size:.875rem;color:var(--tenue)}
@media (min-width:768px){.pagina{width:83%}h1{font-size:1.625rem}h2{font-size:1.3125rem}th,td{padding:var(--s3) var(--s4)}}
@media (min-width:1024px){.pagina{width:87%}body{font-size:1.0625rem}h1{font-size:1.8125rem}h2{font-size:1.375rem}}
@media (min-width:1440px){.pagina{width:89%}h1{font-size:1.875rem}h2{font-size:1.4375rem}}
"""

JS = """
(function(){var b=document.querySelectorAll('.lingue button'),d=document.querySelectorAll('.lingua');
function usa(l){d.forEach(function(x){x.hidden=x.lang!==l});b.forEach(function(x){x.setAttribute('aria-pressed',x.dataset.l===l)});
document.documentElement.lang=l;try{localStorage.setItem('lingua',l)}catch(e){}}
b.forEach(function(x){x.addEventListener('click',function(){usa(x.dataset.l)})});
var q=new URLSearchParams(location.search).get('lang'),s=null;try{s=localStorage.getItem('lingua')}catch(e){}
usa(q==='es'||q==='it'?q:(s||'it'));})();
"""

pagina = ("<!DOCTYPE html><html lang=\"it\"><head><meta charset=\"utf-8\">"
          "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
          "<title>Canali ASMR · MichASMR</title><meta name=\"robots\" content=\"noindex\">"
          "<meta name=\"description\" content=\"Views e formati di 51 canali ASMR, aggiornati ogni giorno.\">"
          "<link rel=\"canonical\" href=\"https://mattiadambrosio97-rgb.github.io/michasmr-ricerca-asmr/\">"
          "<link rel=\"icon\" href=\"data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 viewBox=%270 0 16 16%27%3E%3Ccircle cx=%278%27 cy=%278%27 r=%278%27 fill=%27%237a2d5d%27/%3E%3C/svg%3E\">"
          f"<style>{CSS}</style></head><body><div class=\"pagina\">"
          "<div class=\"barra lingue\" role=\"group\" aria-label=\"Lingua / Idioma\">"
          "<button type=\"button\" data-l=\"it\" aria-pressed=\"true\">Italiano</button>"
          "<button type=\"button\" data-l=\"es\" aria-pressed=\"false\">Español</button></div>"
          + blocco("it") + blocco("es") + f"</div><script>{JS}</script></body></html>")

DOCS.mkdir(parents=True, exist_ok=True)
(DOCS / "index.html").write_text(pagina, encoding="utf-8", newline=chr(10))
json.dump({"ultima_lettura": ora_lettura or ultima.isoformat(), "prima_fotografia": inizio.isoformat(),
           "periodo": {"dal": base.isoformat() if base else None, "al": ultima.isoformat(), "giorni": giorni},
           "canali": risultati, "ricostruzione": ricostruzione},
          open(DOCS / "dati.json", "w", encoding="utf-8", newline=chr(10)), ensure_ascii=False, indent=1)
print(f"Pagina generata: {len(risultati)} canali, fotografie {len(date_cont)}, periodo "
      f"{giorni if giorni is not None else 'non ancora'} giorni, canali senza dati: {len(anomalie)} {anomalie}")
