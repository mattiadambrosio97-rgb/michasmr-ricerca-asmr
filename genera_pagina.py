"""Genera docs/index.html e docs/dati.json dai dati di fotografia.py.

Uso: python genera_pagina.py [--dati CARTELLA] [--docs CARTELLA]
Due colonne di views per canale e formato:
  - tutto il canale nel periodo: differenza video per video fra la fotografia di 30 giorni prima
    (o la prima successiva) e l'ultima;
  - video usciti negli ultimi 30 giorni: somma delle views attuali dei video pubblicati in quei giorni.
Se esiste dati/analisi.json (scritto da analisi.py), aggiunge la sezione con l'analisi degli ultimi 12 mesi.
"""
import csv, datetime, glob, gzip, html, json, os, pathlib, re, statistics, sys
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
        "nav": "Sezioni",
        "come_titolo": "Come leggere i numeri",
        "come": [
            "<strong>Tutto il canale:</strong> le views prese da tutti i video del canale, vecchi e nuovi, nel periodo indicato. Ogni giorno leggiamo le views di ogni video e facciamo la differenza video per video.",
            "<strong>Video usciti negli ultimi 30 giorni:</strong> la somma delle views attuali dei video pubblicati negli ultimi 30 giorni. È esatta da subito, ma non conta le views dei video più vecchi, che per molti canali sono la maggior parte.",
            "<strong>Lunghi, short e live:</strong> il formato di ogni video lo indica YouTube stesso, non la durata.",
            "<strong>Fuori scala:</strong> quanti video lunghi degli ultimi 12 mesi hanno almeno tre volte le views della mediana dei lunghi del canale, esclusi quelli usciti da meno di 30 giorni. «×13,8» vuol dire che il più forte ha 13,8 volte quelle views; il link apre il video.",
            "<strong>Analisi degli ultimi 12 mesi:</strong> riguarda i video dei canali principali e di MichASMR pubblicati negli ultimi 12 mesi. Views mediane, like, commenti e temi usano solo i video usciti da almeno 30 giorni, perché i più recenti non hanno ancora raccolto le loro views. Like e commenti sono la mediana, video per video, dei like e dei commenti ogni 1.000 views; le lettere maiuscole sono contate senza la parola «ASMR».",
            "<strong>Giorno e ora:</strong> il giorno e l’ora di Roma in cui il canale ha pubblicato più video lunghi, con la quota dei suoi video usciti in quel giorno o a quell’ora. Nella riga «Mediana» il giorno è quello con più video lunghi di tutto il mercato e l’ora è la più frequente fra i canali.",
            "<strong>Temi e roleplay:</strong> ogni titolo riceve zero, uno o più temi da un elenco di parole chiave in italiano, spagnolo, inglese e tedesco. «×» è la mediana, fra i video del tema, delle views divise per la mediana dei video dello stesso formato e canale; con meno di cinque video misurati compare «pochi video». I video di MichASMR contano fra quelli in italiano. Il confronto mostra quali temi accompagnano i video migliori, ma non dimostra che il tema ne sia la causa.",
            "<strong>Guadagni:</strong> saranno stime fatte con le views pubbliche e con l’RPM medio di ogni mercato, non ricavi dichiarati dai creator.",
            "Dal 15 dicembre 2026 si aggiungono le views dal 9 novembre all’8 dicembre, ricostruite con i totali di Social Blade e con la quota dei formati misurata qui.",
        ],
        "piede": "Dati pubblici di YouTube letti ogni giorno. Pagina preparata per MichASMR.",
        "mesi": ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"],
        "quando": "{g} {m} {a}, ore {ora}",
        "data": "{g} {m}",
        "data_anno": "{g} {m} {a}",
        "col_guadagni": "Guadagni stimati dei lunghi, ultimi {g} giorni",
        "col_guadagni1": "Guadagni stimati dei lunghi, ultimo giorno",
        "non_stimati": "non stimati",
        "nav_guadagni": "Guadagni",
        "rpm_titolo": "Guadagni stimati: RPM per mercato",
        "rpm_intro": "L’RPM è il guadagno del creator in euro ogni 1.000 views. Le stime usano le views pubbliche dei video lunghi nel periodo, l’RPM del mercato del canale e un fattore per la durata di ogni video: non sono ricavi dichiarati dai creator. Nelle tabelle dei mercati c’è lo scenario medio, sotto il basso e l’alto. Short e live restano fuori; per MichASMR la stima non compare.",
        "rpm_mercato": "Mercato",
        "rpm_basso": "Basso (€)",
        "rpm_medio": "Medio (€)",
        "rpm_alto": "Alto (€)",
        "rpm_fonte": "Fonte",
        "rpm_aff": "Affidabilità",
        "rpm_fattori": "Fattori per la durata del video, ricavati dagli RPM per fascia di durata di un canale ASMR italiano: {fasce}. I video più corti di 3 minuti o senza durata hanno fattore 1.",
        "oltre": "oltre",
        "rpm_metodo": "Per l’Italia il medio è una stima ricavata dai dati di YouTube Studio di un canale ASMR italiano negli ultimi 12 mesi, arrotondata a 0,5 €. Per gli altri mercati il medio è 3,5 € moltiplicato per il rapporto fra il CPM del mercato e quello italiano: sono i CPM per riproduzione monetizzata che Dynamoi ha misurato su canali musicali dal 6/12/2025 al 5/12/2026; per LATAM è la mediana di Messico, Colombia, Argentina, Perù e Cile. In tutti i mercati basso e alto sono la metà e una volta e mezzo il medio.",
        "rpm_attesa": "Le stime compaiono nelle tabelle dei mercati dalla prossima lettura, quando c’è un periodo da misurare.",
        "guadagni_attivi": "<strong>Guadagni:</strong> sono stime fatte con le views pubbliche dei video lunghi nel periodo, con l’RPM di ogni mercato in tre scenari (basso, medio e alto) e con un fattore per la durata del video. Non sono ricavi dichiarati dai creator. Le fonti degli RPM sono nella sezione «Guadagni stimati».",
        "an": {
            "nav_analisi": "Analisi",
            "nav_temi": "Temi",
            "titolo": "Analisi degli ultimi 12 mesi",
            "intro": "Video pubblicati {da} {a}. Views, like, commenti e temi contano solo i video usciti fino {fino}, che hanno avuto almeno 30 giorni per raccogliere views. Nella riga «Mediana» di ogni mercato c’è la mediana dei suoi canali, senza MichASMR.",
            "formati_t": "Formati, durata e pubblico",
            "titoli_t": "Titoli, tag e descrizioni dei video lunghi",
            "temi_t": "Temi e roleplay nei titoli",
            "temi_intro": "«×1,30» vuol dire che il video tipico del tema fa il 30% di views in più del video tipico dello stesso canale. Un titolo può avere più temi.",
            "g_usciti": "Video usciti in 12 mesi",
            "g_lunghi": "Video lunghi",
            "g_titoli": "Titoli",
            "g_tag": "Tag",
            "g_descr": "Descrizioni",
            "g_lingue": "× dei video lunghi per lingua del canale",
            "durata": "Durata mediana (min)",
            "views": "Views mediane",
            "like": "Like ogni 1.000 views",
            "commenti": "Commenti ogni 1.000 views",
            "giorno": "Giorno più frequente",
            "ora": "Ora più frequente (Roma)",
            "car": "Caratteri",
            "maiu": "Lettere maiuscole",
            "emoji": "Con emoji",
            "tag_n": "Tag per video",
            "senza_tag": "Video senza tag",
            "hashtag": "Con hashtag",
            "capitoli": "Con capitoli",
            "link": "Con link",
            "mediana": "Mediana",
            "giorni": ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"],
            "canali_su": "{k} canali su {n}",
            "varia": "varia",
            "col_tema": "Tema",
            "t_video": "Video",
            "t_canali": "Canali",
            "x_titolo": "volte la mediana del canale",
            "lingue": {"it": "Italiano", "es": "Spagnolo", "en": "Inglese", "de": "Tedesco"},
            "gruppi": {"roleplay": "Roleplay", "trigger": "Trigger", "promessa": "Promesse nel titolo", "formato": "Formati e occasioni"},
        },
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
        "nav": "Secciones",
        "come_titolo": "Cómo leer los números",
        "come": [
            "<strong>Todo el canal:</strong> las vistas de todos los videos del canal, antiguos y nuevos, en el periodo indicado. Cada día leemos las vistas de cada video y calculamos la diferencia video por video.",
            "<strong>Videos publicados en los últimos 30 días:</strong> la suma de las vistas actuales de los videos publicados en los últimos 30 días. Es exacta desde el primer día, pero no cuenta las vistas de los videos más antiguos, que en muchos canales son la mayoría.",
            "<strong>Largos, shorts y directos:</strong> el formato de cada video lo indica el propio YouTube, no la duración.",
            "<strong>Fuera de lo común:</strong> cuántos videos largos de los últimos 12 meses tienen al menos el triple de vistas que la mediana de los largos del canal, sin contar los que tienen menos de 30 días. «×13,8» significa que el más fuerte tiene 13,8 veces esas vistas; el enlace abre el video.",
            "<strong>Análisis de los últimos 12 meses:</strong> se refiere a los videos de los canales principales y de MichASMR publicados en los últimos 12 meses. Las vistas medianas, los likes, los comentarios y los temas usan solo los videos publicados hace al menos 30 días, porque los más recientes todavía no han sumado sus vistas. Likes y comentarios son la mediana, video por video, de los likes y comentarios por cada 1.000 vistas; las mayúsculas se cuentan sin la palabra «ASMR».",
            "<strong>Día y hora:</strong> el día y la hora de Roma en que el canal publicó más videos largos, con la proporción de sus videos publicados ese día o a esa hora. En la fila «Mediana» el día es el que tiene más videos largos en todo el mercado y la hora es la más frecuente entre los canales.",
            "<strong>Temas y roleplays:</strong> cada título recibe cero, uno o varios temas de una lista de palabras clave en italiano, español, inglés y alemán. «×» es la mediana, entre los videos del tema, de las vistas divididas por la mediana de los videos del mismo formato y canal; con menos de cinco videos medidos aparece «pocos videos». Los videos de MichASMR cuentan entre los de italiano. La comparación muestra qué temas acompañan a los mejores videos, pero no demuestra que el tema sea la causa.",
            "<strong>Ingresos:</strong> serán estimaciones hechas con las vistas públicas y con el RPM medio de cada mercado, no ingresos declarados por los creadores.",
            "A partir del 15 de diciembre de 2026 se añaden las vistas del 9 de noviembre al 8 de diciembre, reconstruidas con los totales de Social Blade y con la proporción de formatos medida aquí.",
        ],
        "piede": "Datos públicos de YouTube leídos cada día. Página preparada para MichASMR.",
        "mesi": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
        "quando": "{g} de {m} de {a}, {ora}",
        "data": "{g} de {m}",
        "data_anno": "{g} de {m} de {a}",
        "col_guadagni": "Ingresos estimados de los largos, últimos {g} días",
        "col_guadagni1": "Ingresos estimados de los largos, último día",
        "non_stimati": "no estimados",
        "nav_guadagni": "Ingresos",
        "rpm_titolo": "Ingresos estimados: RPM por mercado",
        "rpm_intro": "El RPM es el ingreso del creador en euros por cada 1.000 vistas. Las estimaciones usan las vistas públicas de los videos largos en el periodo, el RPM del mercado del canal y un factor según la duración de cada video: no son ingresos declarados por los creadores. En las tablas de los mercados aparece el escenario medio y, debajo, el bajo y el alto. Shorts y directos quedan fuera; para MichASMR no se muestra la estimación.",
        "rpm_mercato": "Mercado",
        "rpm_basso": "Bajo (€)",
        "rpm_medio": "Medio (€)",
        "rpm_alto": "Alto (€)",
        "rpm_fonte": "Fuente",
        "rpm_aff": "Fiabilidad",
        "rpm_fattori": "Factores según la duración del video, obtenidos de los RPM por franja de duración de un canal ASMR italiano: {fasce}. Los videos de menos de 3 minutos o sin duración tienen factor 1.",
        "oltre": "más de",
        "rpm_metodo": "Para Italia el medio es una estimación obtenida de los datos de YouTube Studio de un canal ASMR italiano en los últimos 12 meses, redondeada a 0,5 €. Para los demás mercados el medio es 3,5 € multiplicado por la relación entre el CPM del mercado y el italiano: son los CPM por reproducción monetizada que Dynamoi midió en canales musicales del 6/12/2025 al 5/12/2026; para LATAM es la mediana de México, Colombia, Argentina, Perú y Chile. En todos los mercados el bajo y el alto son la mitad y una vez y media el medio.",
        "rpm_attesa": "Las estimaciones aparecen en las tablas de los mercados a partir de la próxima lectura, cuando hay un periodo que medir.",
        "guadagni_attivi": "<strong>Ingresos:</strong> son estimaciones hechas con las vistas públicas de los videos largos en el periodo, con el RPM de cada mercado en tres escenarios (bajo, medio y alto) y con un factor según la duración del video. No son ingresos declarados por los creadores. Las fuentes de los RPM están en la sección «Ingresos estimados».",
        "an": {
            "nav_analisi": "Análisis",
            "nav_temi": "Temas",
            "titolo": "Análisis de los últimos 12 meses",
            "intro": "Videos publicados {da} {a}. Vistas, likes, comentarios y temas cuentan solo los videos publicados hasta {fino}, que han tenido al menos 30 días para sumar vistas. En la fila «Mediana» de cada mercado está la mediana de sus canales, sin MichASMR.",
            "formati_t": "Formatos, duración y público",
            "titoli_t": "Títulos, etiquetas y descripciones de los videos largos",
            "temi_t": "Temas y roleplays en los títulos",
            "temi_intro": "«×1,30» significa que el video típico del tema tiene un 30% más de vistas que el video típico del mismo canal. Un título puede tener varios temas.",
            "g_usciti": "Videos publicados en 12 meses",
            "g_lunghi": "Videos largos",
            "g_titoli": "Títulos",
            "g_tag": "Etiquetas",
            "g_descr": "Descripciones",
            "g_lingue": "× de los videos largos por idioma del canal",
            "durata": "Duración mediana (min)",
            "views": "Vistas medianas",
            "like": "Likes por cada 1.000 vistas",
            "commenti": "Comentarios por cada 1.000 vistas",
            "giorno": "Día más frecuente",
            "ora": "Hora más frecuente (Roma)",
            "car": "Caracteres",
            "maiu": "Letras mayúsculas",
            "emoji": "Con emojis",
            "tag_n": "Etiquetas por video",
            "senza_tag": "Videos sin etiquetas",
            "hashtag": "Con hashtags",
            "capitoli": "Con capítulos",
            "link": "Con enlaces",
            "mediana": "Mediana",
            "giorni": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"],
            "canali_su": "{k} canales de {n}",
            "varia": "varía",
            "col_tema": "Tema",
            "t_video": "Videos",
            "t_canali": "Canales",
            "x_titolo": "veces la mediana del canal",
            "lingue": {"it": "Italiano", "es": "Español", "en": "Inglés", "de": "Alemán"},
            "gruppi": {"roleplay": "Roleplays", "trigger": "Triggers", "promessa": "Promesas en el título", "formato": "Formatos y ocasiones"},
        },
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


def secondi_iso(d):
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    if not m or d in ("", "P0D"):
        return None
    g, h, mi, se = (int(x or 0) for x in m.groups())
    return g * 86400 + h * 3600 + mi * 60 + se or None


# Stima dei guadagni (Scelte tecniche 5 e 6): fattori di durata e RPM per mercato
FASCE = []
if (QUI / "fattori-durata.csv").exists():
    for r in csv.DictReader(open(QUI / "fattori-durata.csv", encoding="utf-8")):
        FASCE.append((r["fascia"], int(r["da_secondi"]), int(r["a_secondi"]) if r["a_secondi"] else None, float(r["fattore"])))
RPM = {}
if (QUI / "rpm.csv").exists():
    for r in csv.DictReader(open(QUI / "rpm.csv", encoding="utf-8")):
        RPM[r["mercato"]] = r
SCENARI = ("basso", "medio", "alto")


def fattore(sec):
    # Fattore 1 per i video senza durata o fino a 3 minuti (Scelte tecniche 5)
    for _, a, b, f in FASCE:
        if sec and a < sec and (b is None or sec <= b):
            return f
    return 1.0


def stima(pesate, c):
    # Nessuna stima per il canale di Mich (Scelte tecniche 6) né senza periodo o senza RPM del mercato
    if pesate is None or c["gruppo"] == "mich" or c["mercato"] not in RPM:
        return None
    r = RPM[c["mercato"]]
    return {sc: (round(pesate * float(r[sc]) / 1000) if r.get(sc) else None) for sc in SCENARI}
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
    periodo, pesate = None, None
    if base and cid in cont_base:
        vecchi = cont_base[cid]
        periodo, pesate = {f: 0 for f in FORMATI}, 0.0
        for r in righe:
            if r["tipo"] not in periodo:
                continue
            ora = int(r["views"] or 0)
            delta = max(0, ora - vecchi[r["video"]]) if r["video"] in vecchi else ora
            periodo[r["tipo"]] += delta
            if r["tipo"] == "lungo":
                pesate += delta * fattore(secondi_iso(meta.get(r["video"], {}).get("durata", "")))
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
                      "fuori_scala": fuori, "guadagni": stima(pesate, c)})
MOSTRA_GUADAGNI = giorni is not None and bool(RPM)

ricostruzione = {}
for f in sorted(glob.glob(str(DATI / "ricostruzione-*.csv"))):
    for r in csv.DictReader(open(f, encoding="utf-8")):
        ricostruzione[r.get("canale", "")] = r

# Analisi degli ultimi 12 mesi, scritta da analisi.py (step 4)
ANALISI = None
if (DATI / "analisi.json").exists():
    ANALISI = json.load(open(DATI / "analisi.json", encoding="utf-8"))
ISCRITTI = {x["id"]: int(x["iscritti"] or 0) for x in risultati}
LINGUE = ("it", "es", "en", "de")
MIN_X = 5  # video misurati sotto cui il «×» di un tema non compare


def dec(x, n=1):
    return f"{x:.{n}f}".replace(".", ",")


def pct(x):
    return f"{int(x * 100 + 0.5)}%"


def quanti(x):
    return num(x) if float(x).is_integer() else dec(x)


def mediana(valori):
    v = [x for x in valori if x is not None]
    return statistics.median(v) if v else None


def data_lunga(lang, d):
    t = T[lang]
    return t["data_anno"].format(g=d.day, m=t["mesi"][d.month - 1], a=d.year)


def con_prep(lang, prep, d):
    if lang == "it":
        el = d.day in (8, 11)
        return {"da": "dall’" if el else "dal ", "a": "all’" if el else "al "}[prep] + data_lunga(lang, d)
    return {"da": "del ", "a": "al "}[prep] + data_lunga(lang, d)


def td(testo, sotto=None, vuoto=False):
    cl = " class=\"vuoto\"" if vuoto else ""
    s = f"<span class=\"n\">{sotto}</span>" if sotto else ""
    return f"<td{cl}>{testo}{s}</td>"


CAMPI = ("like_mille", "commenti_mille", "titolo_car", "maiuscole", "emoji", "tag_n", "senza_tag", "hashtag_descr", "capitoli", "link")


def valori_canale(c):
    L = c["formati"]["lungo"]
    v = {k: L[k] for k in CAMPI}
    v["n"] = {f: c["formati"][f]["video"] for f in FORMATI}
    v["durata"] = L["durata_mediana_s"] / 60 if L["durata_mediana_s"] else None
    v["views"], v["affidabile"] = L["views"]["mediana"], L["views"]["affidabile"]
    v["giorno"] = (L["giorno"]["top"], L["giorno"]["quota"]) if L["giorno"] else None
    v["ora"] = (L["ora"]["top"], L["ora"]["quota"]) if L["ora"] else None
    return v


def valori_mercato(cs):
    vs = [valori_canale(c) for c in cs]
    m = {k: mediana([v[k] for v in vs]) for k in CAMPI + ("durata", "views")}
    m["n"] = {f: mediana([v["n"][f] for v in vs]) for f in FORMATI}
    m["affidabile"] = True
    giorni = [sum(c["formati"]["lungo"]["giorni"][i] for c in cs) for i in range(7)]
    m["giorno"] = (giorni.index(max(giorni)), max(giorni) / sum(giorni)) if sum(giorni) else None
    ore = {}
    for v in vs:
        if v["ora"]:
            ore[v["ora"][0]] = ore.get(v["ora"][0], 0) + 1
    m["ora"] = None
    if ore:
        h = max(ore, key=lambda x: ore[x])
        m["ora_canali"] = (h, ore[h], sum(ore.values()))
    return m


def nome_canale(c):
    return f"<a href=\"https://www.youtube.com/channel/{c['id']}\">{html.escape(c['nome'])}</a>"


def riga_an(lang, tipo, nome, v, classe=""):
    t, a = T[lang], T[lang]["an"]
    nd = td("n.d.", vuoto=True)
    cl = f" class=\"{classe}\"" if classe else ""
    r = f"<tr{cl}><th scope=\"row\" class=\"nome\">{nome}</th>"
    if tipo == "formati":
        for f in FORMATI:
            r += td(quanti(v["n"][f]), vuoto=not v["n"][f])
        r += td(dec(v["durata"])) if v["durata"] is not None else nd
        r += nd if v["views"] is None else td(num(round(v["views"])), None if v["affidabile"] else t["pochi"])
        r += td(dec(v["like_mille"])) if v["like_mille"] is not None else nd
        r += td(dec(v["commenti_mille"], 2)) if v["commenti_mille"] is not None else nd
        r += td(a["giorni"][v["giorno"][0]], pct(v["giorno"][1])) if v["giorno"] else nd
        if v["ora"]:
            r += td(f"{v['ora'][0]}:00", pct(v["ora"][1]))
        elif v.get("ora_canali"):
            h, k, n = v["ora_canali"]
            r += td(f"{h}:00", a["canali_su"].format(k=k, n=n)) if k > 1 else td(a["varia"], vuoto=True)
        else:
            r += nd
    else:
        r += td(str(int(v["titolo_car"] + 0.5))) if v["titolo_car"] is not None else nd
        for k in ("maiuscole", "emoji"):
            r += td(pct(v[k])) if v[k] is not None else nd
        r += td(quanti(v["tag_n"])) if v["tag_n"] is not None else nd
        for k in ("senza_tag", "hashtag_descr", "capitoli", "link"):
            r += td(pct(v[k])) if v[k] is not None else nd
    return r + "</tr>"


def tabella_an(lang, tipo, hid):
    t, a = T[lang], T[lang]["an"]
    if tipo == "formati":
        colonne = 10
        testa = (f"<tr><th scope=\"col\" rowspan=\"2\" class=\"nome\">{t['col_canale']}</th>"
                 f"<th scope=\"colgroup\" colspan=\"3\" class=\"gruppo-col\">{a['g_usciti']}</th>"
                 f"<th scope=\"colgroup\" colspan=\"6\" class=\"gruppo-col\">{a['g_lunghi']}</th></tr><tr>"
                 + "".join(f"<th scope=\"col\">{t['formati'][f]}</th>" for f in FORMATI)
                 + "".join(f"<th scope=\"col\">{a[k]}</th>" for k in ("durata", "views", "like", "commenti", "giorno", "ora")) + "</tr>")
    else:
        colonne = 9
        gruppi = (("g_titoli", ("car", "maiu", "emoji")), ("g_tag", ("tag_n", "senza_tag")), ("g_descr", ("hashtag", "capitoli", "link")))
        testa = (f"<tr><th scope=\"col\" rowspan=\"2\" class=\"nome\">{t['col_canale']}</th>"
                 + "".join(f"<th scope=\"colgroup\" colspan=\"{len(cc)}\" class=\"gruppo-col\">{a[g]}</th>" for g, cc in gruppi)
                 + "</tr><tr>" + "".join(f"<th scope=\"col\">{a[k]}</th>" for _, cc in gruppi for k in cc) + "</tr>")
    corpo = ""
    for m in MERCATI:
        cs = [c for c in ANALISI["canali"] if c["mercato"] == m]
        if not cs:
            continue
        mich = [c for c in cs if c["gruppo"] == "mich"]
        altri = sorted([c for c in cs if c["gruppo"] != "mich"], key=lambda c: -ISCRITTI.get(c["id"], 0))
        corpo += f"<tr class=\"separa\"><th colspan=\"{colonne}\" scope=\"colgroup\"><span>{t['mercati'][m]}</span></th></tr>"
        corpo += "".join(riga_an(lang, tipo, nome_canale(c), valori_canale(c), "mich") for c in mich)
        corpo += "".join(riga_an(lang, tipo, nome_canale(c), valori_canale(c)) for c in altri)
        if len(altri) > 1:
            corpo += riga_an(lang, tipo, a["mediana"], valori_mercato(altri), "mediana")
    return (f"<div class=\"tabella an\" tabindex=\"0\" role=\"region\" aria-labelledby=\"{hid}\"><table>"
            f"<caption class=\"nascosto\">{a[tipo + '_t']}</caption><thead>{testa}</thead><tbody>{corpo}</tbody></table></div>")


def volte(lang, p, sotto=False):
    t = T[lang]
    if not p["video"]:
        return td("0", vuoto=True)
    if p["rapporto"] is None or p["misurati"] < MIN_X:
        return td(t["pochi"], vuoto=True)
    s = (t.get("video1", t["video"]) if p["video"] == 1 else t["video"]).format(n=p["video"]) if sotto else None
    return td("×" + dec(p["rapporto"], 2), s)


def tabella_temi(lang, hid):
    t, a = T[lang], T[lang]["an"]
    x_ = f"<abbr title=\"{a['x_titolo']}\">×</abbr>"
    testa = (f"<tr><th scope=\"col\" rowspan=\"2\" class=\"nome\">{a['col_tema']}</th>"
             f"<th scope=\"colgroup\" colspan=\"3\" class=\"gruppo-col\">{a['g_lunghi']}</th>"
             f"<th scope=\"colgroup\" colspan=\"2\" class=\"gruppo-col\">{t['formati']['short']}</th>"
             f"<th scope=\"colgroup\" colspan=\"4\" class=\"gruppo-col\">{a['g_lingue']}</th></tr><tr>"
             f"<th scope=\"col\">{a['t_video']}</th><th scope=\"col\">{a['t_canali']}</th><th scope=\"col\">{x_}</th>"
             f"<th scope=\"col\">{a['t_video']}</th><th scope=\"col\">{x_}</th>"
             + "".join(f"<th scope=\"col\">{a['lingue'][lg]}</th>" for lg in LINGUE) + "</tr>")
    corpo = ""
    gruppi = list(dict.fromkeys(x["gruppo"] for x in ANALISI["temi"]))
    for g in gruppi:
        corpo += f"<tr class=\"separa\"><th colspan=\"10\" scope=\"colgroup\"><span>{a['gruppi'].get(g, g)}</span></th></tr>"
        for x in sorted([x for x in ANALISI["temi"] if x["gruppo"] == g], key=lambda x: -x["lungo"]["video"]):
            L, S = x["lungo"], x["short"]
            corpo += (f"<tr><th scope=\"row\" class=\"nome\">{html.escape(x[lang])}</th>"
                      + td(num(L["video"]), vuoto=not L["video"]) + td(num(L["canali"]), vuoto=not L["canali"]) + volte(lang, L)
                      + td(num(S["video"]), vuoto=not S["video"]) + volte(lang, S)
                      + "".join(volte(lang, L["lingue"][lg], True) for lg in LINGUE) + "</tr>")
    return (f"<div class=\"tabella an\" tabindex=\"0\" role=\"region\" aria-labelledby=\"{hid}\"><table>"
            f"<caption class=\"nascosto\">{a['temi_t']}</caption><thead>{testa}</thead><tbody>{corpo}</tbody></table></div>")


def sezione_rpm(lang):
    if not RPM:
        return ""
    t = T[lang]
    righe = ""
    for m in MERCATI:
        r = RPM.get(m)
        if not r:
            righe += f"<tr><th scope=\"row\" class=\"nome\">{t['mercati'][m]}</th>" + "<td class=\"vuoto\">n.d.</td>" * 3 + "<td class=\"testo\"></td><td class=\"sinistra\"></td></tr>"
            continue
        celle = "".join(td(dec(float(r[sc]), 2)) if r.get(sc) else td("n.d.", vuoto=True) for sc in SCENARI)
        fonte = html.escape(r.get(f"fonte_{lang}") or r["fonte"])
        aff = html.escape(r.get(f"affidabilita_{lang}") or r["affidabilità"])
        righe += (f"<tr><th scope=\"row\" class=\"nome\">{t['mercati'][m]}</th>{celle}"
                  f"<td class=\"testo\">{fonte}</td><td class=\"sinistra\">{aff}</td></tr>")
    testa = (f"<tr><th scope=\"col\" class=\"nome\">{t['rpm_mercato']}</th>"
             + "".join(f"<th scope=\"col\">{t['rpm_' + sc]}</th>" for sc in SCENARI)
             + f"<th scope=\"col\" class=\"testo\">{t['rpm_fonte']}</th><th scope=\"col\" class=\"sinistra\">{t['rpm_aff']}</th></tr>")
    fasce = "; ".join(f"{n.replace(' min', '').replace('oltre', t['oltre'])} min ×{dec(f, 2)}" for n, _, _, f in FASCE)
    sid = f"{lang}-guadagni"
    return (f"<section id=\"{sid}\" class=\"analisi\"><h2 id=\"{sid}-t\">{t['rpm_titolo']}</h2>"
            f"<p>{t['rpm_intro']}{'' if MOSTRA_GUADAGNI else ' ' + t['rpm_attesa']}</p>"
            f"<div class=\"tabella an rpm\" tabindex=\"0\" role=\"region\" aria-labelledby=\"{sid}-t\"><table>"
            f"<caption class=\"nascosto\">{t['rpm_titolo']}</caption><thead>{testa}</thead><tbody>{righe}</tbody></table></div>"
            + f"<p>{t['rpm_metodo']}</p>"
            + (f"<p>{t['rpm_fattori'].format(fasce=fasce)}</p>" if FASCE else "") + "</section>")


def sezione_analisi(lang):
    if not ANALISI:
        return ""
    a = T[lang]["an"]
    dal, al, fino = (datetime.date.fromisoformat(ANALISI[k]) for k in ("dal", "data", "maturi_fino_al"))
    fino_txt = con_prep(lang, "a", fino) if lang == "it" else "el " + data_lunga(lang, fino)
    sid = f"{lang}-analisi"
    out = (f"<section id=\"{sid}\" class=\"analisi\"><h2 id=\"{sid}-t\">{a['titolo']}</h2>"
           f"<p>{a['intro'].format(da=con_prep(lang, 'da', dal), a=con_prep(lang, 'a', al), fino=fino_txt)}</p>")
    for tipo in ("formati", "titoli"):
        out += f"<h3 id=\"{sid}-{tipo}\">{a[tipo + '_t']}</h3>" + tabella_an(lang, tipo, f"{sid}-{tipo}")
    out += f"<h3 id=\"{lang}-temi\">{a['temi_t']}</h3><p>{a['temi_intro']}</p>" + tabella_temi(lang, f"{lang}-temi")
    return out + "</section>"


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
    if MOSTRA_GUADAGNI:
        gd = x["guadagni"]
        if mich:
            r += f"<td class=\"vuoto\">{t['non_stimati']}</td>"
        elif not gd or gd["medio"] is None:
            r += "<td class=\"vuoto\">n.d.</td>"
        else:
            forbice = (f"<span class=\"n\">{num(gd['basso'])}-{num(gd['alto'])} €</span>"
                       if gd["basso"] is not None and gd["alto"] is not None else "")
            r += f"<td>{num(gd['medio'])} €{forbice}</td>"
    return r + "</tr>"


def tabella(lang, titolo_id, didascalia, righe_mich, princ, ris):
    t = T[lang]
    colonne = 2 + (3 if giorni is not None else 0) + 3 + 1 + (1 if MOSTRA_GUADAGNI else 0)
    sotto = "".join(f"<th scope=\"col\">{t['formati'][f]}</th>" for f in FORMATI)
    testa = (f"<tr><th scope=\"col\" rowspan=\"2\" class=\"nome\">{t['col_canale']}</th>"
             f"<th scope=\"col\" rowspan=\"2\">{t['col_iscritti']}</th>")
    if giorni is not None:
        testa += f"<th scope=\"colgroup\" colspan=\"3\" class=\"gruppo-col\">{(t['col_periodo1'] if giorni == 1 else t['col_periodo']).format(g=giorni)}</th>"
    testa += (f"<th scope=\"colgroup\" colspan=\"3\" class=\"gruppo-col\">{t['col_usciti']}</th>"
              f"<th scope=\"col\" rowspan=\"2\">{t['col_fuori']}</th>")
    if MOSTRA_GUADAGNI:
        testa += f"<th scope=\"col\" rowspan=\"2\" class=\"a-capo\">{(t['col_guadagni1'] if giorni == 1 else t['col_guadagni']).format(g=giorni)}</th>"
    testa += "</tr>"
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
    if ANALISI:
        nav += f"<a href=\"#{lang}-analisi\">{t['an']['nav_analisi']}</a><a href=\"#{lang}-temi\">{t['an']['nav_temi']}</a>"
    if RPM:
        nav += f"<a href=\"#{lang}-guadagni\">{t['nav_guadagni']}</a>"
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
    out.append(sezione_analisi(lang))
    out.append(sezione_rpm(lang))
    attivi = t["guadagni_attivi"]
    come = [attivi if (RPM and p.split("</strong>")[0] == attivi.split("</strong>")[0]) else p for p in t["come"]]
    out.append(f"<section id=\"{lang}-come\" class=\"prosa\"><h2>{t['come_titolo']}</h2>" + "".join(f"<p>{p}</p>" for p in come) + "</section>")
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
h3{font-size:1.0625rem;line-height:1.3;font-weight:700;margin:var(--s6) 0 var(--s3)}
.analisi>p{max-width:75ch}
.an thead th{white-space:normal;min-width:5.5rem}
.an thead th.nome{min-width:8.5rem}
.an .n{display:inline;margin-left:var(--s2)}
@media (min-width:1024px){.an .nome{max-width:18rem}}
.rpm .testo{text-align:left;white-space:normal;min-width:14rem}
.rpm .sinistra{text-align:left}
th.a-capo{white-space:normal;min-width:9rem}
.analisi .tabella+p{margin-top:var(--s4)}
tr.mediana th{color:var(--tenue)}
tr.mediana td{font-weight:600}
abbr[title]{text-decoration:none}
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
           "canali": risultati, "ricostruzione": ricostruzione,
           "rpm": list(RPM.values()), "fattori_durata": [{"fascia": n, "fattore": f} for n, _, _, f in FASCE]},
          open(DOCS / "dati.json", "w", encoding="utf-8", newline=chr(10)), ensure_ascii=False, indent=1)
print(f"Pagina generata: {len(risultati)} canali, fotografie {len(date_cont)}, periodo "
      f"{giorni if giorni is not None else 'non ancora'} giorni, canali senza dati: {len(anomalie)} {anomalie}")
