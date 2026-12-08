"""Analisi leggera dei video degli ultimi 12 mesi: canali principali e MichASMR.

Uso: python analisi.py [--dati CARTELLA] [--solo ID,ID] [--uscita FILE]
Legge dati/video/<canale>.csv e l'ultimo file di dati/contatori/ e scrive dati/analisi.json,
che genera_pagina.py mostra nella sezione «Analisi» della pagina.

Per canale e formato (lunghi, short, live; il formato viene dalle playlist di YouTube):
  - sui video usciti negli ultimi 12 mesi: numero, durata mediana, giorno e ora di uscita (ora di Roma),
    lunghezza dei titoli, maiuscole, emoji, hashtag, tag, capitoli e link nelle descrizioni;
  - sui video degli ultimi 12 mesi con almeno 30 giorni: mediana delle views, like e commenti ogni mille views
    (mediana dei rapporti video per video), video fuori scala (views >= 3 volte la mediana).
Temi e roleplay: ogni titolo riceve zero, uno o più temi dal dizionario TEMI (parole chiave in italiano,
spagnolo, inglese e tedesco, applicate a tutti i titoli dopo aver tolto accenti e maiuscole).
Lo script conta i video letti, analizzati e scartati e si ferma dopo cinque anomalie.
"""
import csv, datetime, glob, gzip, json, os, pathlib, re, statistics, sys, unicodedata
from zoneinfo import ZoneInfo

csv.field_size_limit(10_000_000)
QUI = pathlib.Path(__file__).resolve().parent
ROMA = ZoneInfo("Europe/Rome")
FORMATI = ("lungo", "short", "live")
LINGUA = {"Italia": "it", "LATAM": "es", "Spagna": "es", "USA": "en", "Regno Unito": "en", "Germania": "de"}
SOGLIA_FUORI = 3
MIN_AFFIDABILE = 5

# Temi: (id, gruppo, nome italiano, nome spagnolo, espressioni). Le espressioni lavorano sul titolo
# in minuscolo e senza accenti (vedi normalizza): «più» diventa «piu», «Ärztin» diventa «arztin».
TEMI = [
    ("medico", "roleplay", "Visite mediche ed esami", "Visitas médicas y exámenes", [
        r"\bvisita (medica|oculistica|del sonno)", r"\bdott(or|ore|oressa)\b", r"\bmedic[oaie]\b", r"\bmedical\b",
        r"infermier", r"oculist", r"nervi cranici", r"esame (della|dei|delle|del)\b", r"check.?up", r"guardia medica",
        r"clinica del (sonno|sueno)", r"\bdoctor(a|es)?\b", r"enfermer", r"nervios cranea", r"\bexamen (de|del|medico|completo|y)\b", r"examin", r"botox", r"verarzt", r"iniezion", r"inyeccion", r"injection", r"chequeo", r"\bfiller", r"dental", r"\bdient", r"\bdenti\b", r"cavity", r"chirurgi", r"cirugia", r"surgery", r"\breviso tu",
        r"psiquiatr", r"psicolog", r"alergias", r"\bnurse\b", r"cranial", r"\bexams?\b", r"\bclinic\b",
        r"dermatolog", r"physio", r"chiropract", r"chiroprat", r"\btherapist", r"health assessment", r"lymph",
        r"\barzt", r"untersuchung", r"augenarzt", r"ohrenarzt", r"hortest", r"krankenschwester", r"schlafklinik",
        r"therapeut", r"terapeut", r"dentist", r"optometr", r"sleep clinic", r"akupunktur", r"acupunt", r"agopunt", r"\bcurando tus heridas",
        r"eye cleaning", r"clean (yer|your) eyes", r"limpio el ojo", r"reinige dein auge", r"\bvet\b", r"veterinar"]),
    ("nervi_cranici", "roleplay", "Esame dei nervi cranici", "Examen de nervios craneales", [
        r"nervi cranici", r"nervios cranea", r"cranial nerve", r"hirnnerv"]),
    ("spa", "roleplay", "Spa, skincare e trattamenti viso", "Spa, skincare y tratamientos faciales", [
        r"\bspa\b", r"skin ?care", r"\bfacial", r"trattamento (viso|alla schiena)", r"pulizia (del )?viso",
        r"limpieza facial", r"mascarilla", r"estetist", r"gesichtsbehandlung", r"cosmetolog", r"face massage",
        r"masaje facial", r"abschmink"]),
    ("massaggio", "roleplay", "Massaggi e grattini", "Masajes y rascado de espalda", [
        r"massagg", r"\bmasaje", r"\bmassage", r"grattin", r"back scratch", r"\brasc(a|o|ar)\b", r"te rasca",
        r"reflexolog", r"chiropract", r"chiroprat", r"seitai", r"your back\b", r"tu espalda", r"la tua schiena", r"\bschiena\b", r"\bespalda\b"]),
    ("capelli", "roleplay", "Capelli, parrucchiere e barbiere", "Cabello, peluquería y barbería", [
        r"capell", r"parrucch", r"barbier", r"\bbarba\b", r"\bhair", r"barber", r"cabello", r"peluquer",
        r"\bpein[oa]\b", r"peinado", r"afeitad", r"shampoo", r"scalp", r"friseur", r"\bhaare?\b", r"haarschnitt",
        r"\blice\b", r"pidocch", r"piojo", r"piojit", r"caspa", r"forfora", r"dandruff", r"schuppen", r"\blause\b", r"braid", r"capilar", r"\bbarbershop", r"\bpelo\b"]),
    ("trucco", "roleplay", "Trucco", "Maquillaje", [
        r"\btrucc", r"make.?up", r"maquill", r"schmink", r"\bglam\b", r"makeover", r"rossetto", r"lipstick",
        r"eyebrow", r"sopraccigl", r"\bcejas\b", r"augenbrauen", r"\bbrow", r"\blash", r"ciglia", r"pestan"]),
    ("moda", "roleplay", "Moda, vestiti e stile", "Moda, ropa y estilo", [
        r"stylist", r"clothes", r"clothing", r"outfit", r"wardrobe", r"\bdress", r"jacket", r"fitting", r"vestit",
        r"\bropa\b", r"jewel", r"gioiell", r"\bjoyas\b", r"accessor", r"lint roll", r"photoshoot"]),
    ("misure", "roleplay", "Misure e ritratti", "Medidas y retratos", [
        r"misur", r"measur", r"medidas", r"\bmido\b", r"vermess", r"\bmesse\b", r"\bmisst\b", r"costurer",
        r"dibuj", r"disegn", r"zeichne", r"drawing", r"sketch", r"ritratt", r"retrato"]),
    ("orecchie", "roleplay", "Orecchie: esame, pulizia, attenzioni", "Oídos: examen, limpieza, atenciones", [
        r"orecch", r"(?<!al )\boid[oa]s?\b", r"\borej", r"\bears?\b", r"\bohr", r"ohren"]),
    ("scuola", "roleplay", "Scuola e compagni di classe", "Escuela y compañeros de clase", [
        r"scuol", r"\bclasse\b", r"insegnant", r"\bclases?\b", r"colegio", r"escuela", r"\bmaestr[ao]\b",
        r"profesor", r"\buni\b", r"\bclass\b", r"school", r"teacher", r"\bschul", r"unterricht", r"lehrer",
        r"nuev[oa] del salon"]),
    ("servizi", "roleplay", "Negozi, viaggi e altri servizi", "Tiendas, viajes y otros servicios", [
        r"negozi", r"agenzia", r"agencia", r"\bhotel", r"commess", r"tienda", r"vendedor", r"cafeteria", r"panaderia",
        r"floristeria", r"\bshop\b", r"\bstore\b", r"thrift", r"checkout", r"boutique", r"\bladen\b", r"room ?service",
        r"check in", r"ticketkontrolle", r"polizei", r"emporium", r"azafata", r"flight attendant", r"receptionist",
        r"\bbooth\b", r"oficina", r"ufficio", r"\boffice\b", r"consultation", r"consulenza", r"tattoo",
        r"piercing", r"perforacion", r"\btatu", r"policia", r"aeropuerto", r"airport", r"aeroporto", r"\bjef[ae]\b", r"\bboss\b", r"\bintern\b"]),
    ("relazioni", "roleplay", "Amica, partner o sorella", "Amiga, pareja o hermana", [
        r"\bamic[ao]\b", r"fidanzat", r"sorell", r"\bamig[ao]s?\b", r"\bnovi[ao]\b", r"hermana",
        r"crush", r"\bex\b", r"roomie", r"girlfriend", r"boyfriend", r"\bfriends?\b", r"\bsister", r"\bdate\b",
        r"freundin", r"schwester", r"compan(era|ero) de", r"husband", r"marito", r"\bmorra\b",
        r"(cosas|palabras|parole) (de |d')?amor", r"love words"]),
    ("fantasy", "roleplay", "Fantasy, horror e fantascienza", "Fantasía, terror y ciencia ficción", [
        r"horror", r"creepy", r"\bandroid", r"robot", r"\bdoll\b", r"recalibrat", r"fixing you\b", r"fixe dich", r"malfunction", r"backrooms", r"extraterrestr", r"abduccion", r"\bpirat", r"capitan", r"apothecary", r"last human", r"infestat", r"haunted", r"\bterror", r"spooky", r"\bpaura\b", r"\bmiedo\b",
        r"\bstreg", r"vampir", r"\belf", r"\bsiren", r"bruja", r"princes", r"fairy", r"curander", r"spider",
        r"merlina", r"frieren", r"cosplay", r"\balien", r"witch", r"guardian", r"dragon", r"knight", r"caballero", r"\bmagic", r"\bmagia\b", r"fantasy",
        r"\bhexe", r"charakter", r"odyssey", r"odissea", r"angelic", r"devilish", r"hunter x hunter", r"sirvienta",
        r"futura reina", r"boticaria", r"gatita", r"diva hollywood", r"\bocs\b"]),
    ("istruzioni", "roleplay", "Istruzioni e test di attenzione", "Instrucciones y pruebas de atención", [
        r"istruzion", r"instruccion", r"instruction", r"\btest(e|en|s)?\b", r"\btesto la\b", r"follow the light", r"folge dem licht", r"segui la luce", r"sigue (el|la) (sonido|luz)", r"\bfinde (den|die|das)\b", r"findest du", r"fokus", r"focus",
        r"konzentr", r"\biq\b", r"\btdah\b", r"\bprueba\b(?! de agua)", r"100 fragen", r"this or that", r"quiz", r"mimica"]),
    ("occhi_chiusi", "roleplay", "A occhi chiusi", "Con los ojos cerrados", [
        r"occhi chiusi", r"ojos cerrados", r"eyes closed", r"closed eyes", r"close your eyes", r"cierra tus ojos",
        r"geschlossenen augen", r"chiudi gli occhi", r"chiuderai gli occhi", r"eyes.closed", r"eyes close\b", r"occhi aperti (e|\+) chiusi"]),
    ("reiki", "roleplay", "Reiki ed energia negativa", "Reiki y energía negativa", [
        r"reiki", r"energia", r"energy", r"\baura\b", r"te lo quito", r"pensieri negativi", r"negative", r"negativ",
        r"plucking", r"cord cutting", r"chakra", r"energie"]),
    ("bocca", "trigger", "Mouth sounds, baci e spit painting", "Mouth sounds, besitos y spit painting", [
        r"mouth", r"tongue", r"\bbac(i|io|ini|etti)\b", r"\bkiss", r"\bspit", r"besit", r"\bbesos?\b", r"\bbab(a|ita)\b",
        r"sonidos de boca", r"ear eating", r"\blips?\b", r"labbra", r"labios", r"lippen", r"\bmiel\b", r"comiendome", r"\bcome tu\b", r"ronrone", r"\blick"]),
    ("sussurri", "trigger", "Sussurri, soft spoken e inaudible", "Susurros, soft spoken e inaudible", [
        r"sussurr", r"whisper", r"inaudib", r"susurr", r"soft spoken", r"unintelligib", r"flust", r"al oido"]),
    ("oggetti", "trigger", "Tapping, scratching e suoni di oggetti", "Tapping, scratching y sonidos de objetos", [
        r"tapping", r"\btap(s|pers?)\b", r"scratch", r"\bmic (triggers?|brushing|scratching|rubbing|tapping|pumping)", r"crinkl", r"brush", r"slime", r"squish", r"keyboard", r"keybored", r"tastier",
        r"teclado", r"unboxing", r"\bhaul\b", r"pegajos", r"espuma", r"orbeez", r"\brings?\b", r"\banelli\b",
        r"\bnails?\b", r"\bwood", r"legno", r"madera", r"\bholz", r"\bcrisp", r"\bpaper\b", r"\bpapel\b",
        r"\bcrema\b", r"\bcream\b", r"brochas", r"pennell", r"cepillado", r"spazzol", r"blind box", r"squishy",
        r"\bgloves\b", r"guantes", r"\bbag\b", r"\bborse\b", r"carpet", r"ice ball", r"jeringa", r"coconut",
        r"\bspray", r"schium", r"liquid", r"rivista", r"magazine", r"revista", r"sensorial", r"sensoriali", r"\bbolso\b", r"\bcartera\b", r"\bpurse\b", r"pine cone", r"pigna", r"\bobjet", r"\boggett", r"\bobjects?\b", r"\btoys?\b", r"juguet", r"giocattol", r"\bitems?\b"]),
    ("mani", "trigger", "Hand sounds e trigger visivi", "Hand sounds y estímulos visuales", [
        r"hand sound", r"hand movement", r"hand visual", r"visual", r"visiv", r"tracing", r"touching the camera",
        r"ti tocco", r"lichttrigger", r"light stick", r"vortex", r"sigue la luz", r"contacto visual", r"eye contact",
        r"mimica", r"lightsaber", r"\bfloating touch", r"camera touch", r"touching the camera"]),
    ("fast", "trigger", "Fast & aggressive e caotico", "Fast & aggressive y caótico", [
        r"fast\s*(&|and|e|y|n)\s*aggressive", r"aggressiv", r"caotic", r"chaotic", r"impredec", r"impredesc",
        r"unpredictab", r"imprevedib", r"(?<!asleep )(?<!sleep )\bfast\b(?! (asleep|jeder|alle|immer|nie|nicht|wie))", r"fastest", r"quick changing"]),
    ("attenzione", "trigger", "Attenzione personale e coccole", "Atención personal y mimos", [
        r"personal attention", r"attenzione personale", r"atencion personal", r"coccol", r"\bmimos?\b",
        r"te consiento", r"te cuid", r"te cuida", r"prendo cura", r"prende cura", r"cura di te", r"care of you",
        r"taking care", r"pamper", r"regazo", r"en mis piernas", r"in my lap", r"\btuck", r"kummer", r"bettfertig",
        r"ins bett", r"im bett", r"en tu cam", r"a letto", r"in bed\b", r"caricias", r"carezz", r"cuddl",
        r"\bti curo\b", r"ti consolo", r"ti consola", r"te ayudo a dormir", r"personlich", r"safeplace",
        r"bei mir im bett", r"zu mir ins bett", r"comfort(ing)?\b", r"consient", r"cuida de ti", r"te da amor", r"attention you need"]),
    ("binaurale", "trigger", "Binaurale, da un orecchio all'altro", "Binaural, de un oído al otro", [
        r"binaural", r"ear to ear", r"ear-to-ear", r"orecchio a orecchio", r"lado a lado", r"oido a oido", r"3dio",
        r"both ears", r"in your ears", r"sonidos 3d", r"100% (della )?sensibilita", r"100% sensitivity",
        r"sensibilidad", r"\bin den ohren", r"deep in your ears", r"suoni nel cervello"]),
    ("ambienti", "trigger", "Pioggia, natura e ambienti", "Lluvia, naturaleza y ambientes", [
        r"nature sounds", r"\bnatura\b", r"naturaleza", r"ambience", r"ambient", r"fireplace", r"\bcamino\b",
        r"chimenea", r"lluvia", r"pioggia", r"\brain\b", r"\bregen\b", r"thunder", r"temporale", r"tormenta",
        r"snowstorm", r"\bforest", r"\bbosco\b", r"bosque", r"campfire", r"\bocean", r"outside", r"all'aperto"]),
    ("no_talking", "trigger", "Senza parlare", "Sin hablar", [
        r"no talking", r"no-talking", r"senza parlare", r"sin hablar", r"ohne (reden|sprechen)"]),
    ("cibo", "trigger", "Cibo e assaggi", "Comida y degustaciones", [
        r"\bassagg", r"\bmangi", r"\bcibo\b", r"\bdolci\b", r"mukbang", r"\bcomida\b", r"(?<!ear )\beating\b",
        r"\bfood\b", r"\bessen\b", r"\bdrinks?\b", r"snack", r"\bcandy\b", r"cioccolat", r"chocolate", r"mcdonald",
        r"mccafe", r"postre", r"\bcaffe\b", r"\bdulces\b", r"gomit", r"helado", r"gelato", r"\bcaldo\b", r"muckbang", r"sandwich", r"\bsnacks?\b"]),
    ("storie", "trigger", "Chiacchiere, storie e domande", "Charlas, historias y preguntas", [
        r"chiacchier", r"story ?time", r"racconto", r"ti leggo", r"q ?& ?a\b", r"\bvlog\b", r"life update",
        r"aggiornamenti sulla mia vita", r"grwm", r"chism", r"\bcuento", r"\bhistori", r"\bstor(y|ies)\b",
        r"reading", r"fragen beantworten", r"fakten", r"te cuento", r"\bstori[ae]\b", r"house tour", r"\bupdate\b",
        r"preguntas", r"\bdomande\b", r"\bquestions?\b", r"questionnaire", r"\bfragen\b", r"blooper", r"breaking character", r"behind the scenes", r"dietro le quinte"]),
    ("dormire", "promessa", "Promessa di sonno", "Promesa de sueño", [
        r"\bdorm", r"sonno", r"addorment", r"sleep", r"duerm", r"\bsueno\b", r"schlaf", r"\bnanna\b",
        r"bedtime", r"insonni", r"insomni", r"\bmude\b"]),
    ("velocita", "promessa", "Rapidità promessa (in pochi minuti o secondi)", "Rapidez prometida (en pocos minutos o segundos)", [
        r"\b(in|en|within|innerhalb)\s+((meno di|menos de|less than|nur|solo|only|just|apenas)\s+)?\d+\s*(minut|min\b|segund|second|sekund)",
        r"\bin (pochi|meno di) ", r"en minutos", r"in minutes", r"al instante", r"immediat", r"\binstant",
        r"\bsubito\b", r"\bsofort", r"en segundos", r"\bin seconds"]),
    ("durata", "promessa", "Durata nel titolo (1 ora, 3 ore)", "Duración en el título (1 hora, 3 horas)", [
        r"\b\d+([.,]\d+)?\s*(ore|ora|h|hr|hrs|hour|hours|horas?|stunden?)\b", r"\b(un'?|una|one|an|eine)\s+(ora|hora|hour|stunde)\b",
        r"compilation", r"compilado", r"zusammenschnitt", r"recopilacion",
        r"\b\d+\s*(min|minuti|minutos|minutes|minuten)\s+(di|de|of|von)\b", r"\(\d+\s*min\)"]),
    ("immunita", "promessa", "Per chi non sente più i brividi", "Para quien ya no siente cosquillas", [
        r"tingle immunity", r"immunit", r"don'?t get tingles", r"chi non prova", r"torneranno i brividini",
        r"recuperar las cosquillas", r"nulla ti fa piu effetto", r"break tingle", r"removing all your tingles",
        r"still get tingles", r"no tingles"]),
    ("sfida", "promessa", "Sfide, livelli e curiosità", "Retos, niveles y curiosidad", [
        r"livell", r"\blevels?\b", r"\bnivel", r"illegal", r"ilegal", r"prohibid", r"vietat", r"riuscirai",
        r"can you", r"podras", r"kannst du", r"resist", r"won'?t survive", r"warnung", r"warning", r"\battenzione:",
        r"99[.,]9+ ?%", r"nessuno fa", r"\bnadie\b", r"nie wieder", r"\bnever\b", r"don'?t watch",
        r"money back", r"(your|tu|ti|dir) (\w+ )?garant", r"garantit", r"einschlafgarantie", r"adivin", r"indovin",
        r"\bguess"]),
    ("ansia", "promessa", "Ansia, stress e pensieri", "Ansiedad, estrés y pensamientos", [
        r"\bansia\b", r"ansios", r"ansied", r"stress", r"estres", r"pensieri negativi", r"troppi pensieri", r"annullare i pensieri",
        r"pensamientos negativos", r"\btuoi pensieri", r"\btus pensamientos", r"anxiety", r"anxious",
        r"overthink", r"\badhd\b", r"\btdah\b", r"nervous system", r"\btriste\b", r"dia dificil", r"calmar tu mente",
        r"spegnere il cervello", r"spegnero il cervello", r"\bcalma\b", r"calmante", r"meditat", r"meditaz", r"meditacion", r"\byour mind\b", r"\btu mente\b", r"\bla tua mente\b", r"\bminds\b"]),
    ("giochi", "formato", "Giochi, videogiochi e collezioni", "Juegos, videojuegos y colecciones", [
        r"\bgioc(o|hi)\b", r"videogioc", r"\bjuegos?\b", r"videojueg", r"\bgames?\b", r"gameplay", r"\bgamer\b",
        r"\bgaming\b", r"\bspielen\b", r"mario kart", r"\bps5\b", r"playstation", r"nintendo", r"\bpanini\b", r"\balbum\b",
        r"figurin", r"blind box", r"\blego\b", r"minecraft", r"roblox", r"\bspiele?\b"]),
    ("collab", "formato", "Collaborazioni", "Colaboraciones", [
        r"\bft\.? ", r"\bfeat", r"\bcon @", r"\bwith @", r"collab", r"colaboracion", r"\bcreadores\b",
        r"asmrtists", r"@\w+"]),
    ("feste", "formato", "Feste e stagioni", "Fiestas y estaciones", [
        r"natal", r"christmas", r"navidad", r"weihnacht", r"xmas", r"halloween", r"san valentin", r"valentine",
        r"pasqua", r"easter", r"pascua", r"ostern", r"capodanno", r"new year", r"nuovo anno", r"anno nuovo", r"ano nuevo", r"silvester",
        r"autunn", r"autumn", r"\bfall\b(?! asleep)", r"\boton", r"herbst", r"primaver", r"\bspring\b", r"fruhling",
        r"invern", r"\bwinter\b", r"invierno", r"\bestate\b", r"summer", r"verano", r"\bsommer\b", r"\bpride\b",
        r"mundial"]),
    ("persona_reale", "formato", "Su persona reale", "Con persona real", [
        r"real person", r"su persona", r"persona real", r"a una mia amica", r"\ble hago\b", r"tucking my friend",
        r"faccio addormentare una persona", r"la faccio addormentare"]),
]
COMPILATI = [(t[0], re.compile("|".join(t[4]))) for t in TEMI]
GIORNI_IT = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿⌀-⏿←-⇿〰〽©®]")
HASHTAG = re.compile(r"(?<![\w&])#[^\W\d_][\w]*")
CAPITOLI = re.compile(r"(?<![\d:])0?0:00(?![\d:])")
LINK = re.compile(r"https?://|www\.", re.I)


def normalizza(testo):
    t = unicodedata.normalize("NFKD", testo.lower())
    return "".join(c for c in t if not unicodedata.combining(c)).replace("’", "'")


def temi_del_titolo(titolo):
    t = normalizza(titolo)
    return [tid for tid, rx in COMPILATI if rx.search(t)]


def secondi(durata):
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", durata or "")
    if not m or not any(m.groups()):
        return None
    g, h, mi, s = (int(x or 0) for x in m.groups())
    tot = g * 86400 + h * 3600 + mi * 60 + s
    return tot or None


def mediana(valori):
    valori = [v for v in valori if v is not None]
    return statistics.median(valori) if valori else None


def quota(sel, tot):
    return round(sel / tot, 3) if tot else None


def maiuscole(titolo):
    lettere = [c for c in re.sub(r"(?i)\basmr\b", "", titolo) if c.isalpha()]
    return sum(1 for c in lettere if c.isupper()) / len(lettere) if lettere else None


def fuori_scala(video):
    """video: lista di (views, id, titolo) dello stesso canale e formato, usciti negli ultimi 12 mesi da almeno 30 giorni.
    Restituisce mediana, numero di video, affidabilità e video fuori scala (Scelte tecniche 7)."""
    if not video:
        return {"n": 0, "mediana": None, "affidabile": False, "fuori": None}
    med = statistics.median(v for v, _, _ in video)
    ris = {"n": len(video), "mediana": med, "affidabile": len(video) >= MIN_AFFIDABILE, "fuori": None}
    if len(video) >= MIN_AFFIDABILE and med:
        sopra = sorted((x for x in video if x[0] >= SOGLIA_FUORI * med), reverse=True)
        ris["fuori"] = {"n": len(sopra),
                        "top": [{"video": i, "titolo": t, "views": v, "volte": round(v / med, 1)} for v, i, t in sopra[:5]]}
    return ris


def analizza(dati=QUI / "dati", solo=None):
    canali = [c for c in csv.DictReader(open(QUI / "canali.csv", encoding="utf-8")) if c["gruppo"] in ("principale", "mich")]
    if solo:
        canali = [c for c in canali if c["id"] in solo]
    file_cont = sorted(glob.glob(str(pathlib.Path(dati) / "contatori" / "*.csv.gz")))
    if not file_cont:
        sys.exit("ERRORE: nessun file dei contatori")
    ultima = datetime.date.fromisoformat(os.path.basename(file_cont[-1])[:10])
    inizio12, fine30 = ultima - datetime.timedelta(days=365), ultima - datetime.timedelta(days=30)
    cont = {}
    with gzip.open(file_cont[-1], "rt", encoding="utf-8") as h:
        for r in csv.DictReader(h):
            cont[r["video"]] = r
    conti = {"canali": 0, "video_letti": 0, "video_analizzati": 0, "scartati_senza_contatori": 0,
             "scartati_senza_data": 0, "fuori_12_mesi": 0}
    anomalie, risultati, titoli = [], [], []
    for c in canali:
        f = pathlib.Path(dati) / "video" / f"{c['id']}.csv"
        if not f.exists():
            anomalie.append(f"manca {f.name} ({c['nome']})")
            if len(anomalie) >= 5:
                sys.exit("ERRORE: cinque anomalie: " + "; ".join(anomalie))
            continue
        conti["canali"] += 1
        tutti = {x: 0 for x in FORMATI}
        per_formato = {x: [] for x in FORMATI}
        for m in csv.DictReader(open(f, encoding="utf-8")):
            conti["video_letti"] += 1
            if m["tipo"] in tutti:
                tutti[m["tipo"]] += 1
            else:
                anomalie.append(f"tipo sconosciuto {m['tipo']!r} in {m['video']} ({c['nome']})")
                if len(anomalie) >= 5:
                    sys.exit("ERRORE: cinque anomalie: " + "; ".join(anomalie))
                continue
            r = cont.get(m["video"])
            if r is None:
                conti["scartati_senza_contatori"] += 1
                continue
            if not m["pubblicato"]:
                conti["scartati_senza_data"] += 1
                continue
            pub = datetime.datetime.fromisoformat(m["pubblicato"].replace("Z", "+00:00")).astimezone(ROMA)
            if not inizio12 <= pub.date() <= ultima:
                conti["fuori_12_mesi"] += 1
                continue
            conti["video_analizzati"] += 1
            views = int(r["views"] or 0)
            like = int(r["like"]) if r["like"] not in ("", None) else None
            com = int(r["commenti"]) if r["commenti"] not in ("", None) else None
            tag = [x for x in m["tag"].split(" | ") if x] if m["tag"] else []
            v = {"video": m["video"], "tipo": m["tipo"], "pub": pub, "maturo": pub.date() <= fine30, "views": views,
                 "like": like, "commenti": com, "durata": secondi(m["durata"]), "titolo": m["titolo"],
                 "tag": tag, "descrizione": m["descrizione"], "temi": temi_del_titolo(m["titolo"])}
            per_formato[m["tipo"]].append(v)
        formati = {}
        for fm, vs in per_formato.items():
            maturi = [x for x in vs if x["maturo"]]
            fs = fuori_scala([(x["views"], x["video"], x["titolo"]) for x in maturi])
            giorni = [x["pub"].weekday() for x in vs]
            ore = [x["pub"].hour for x in vs]
            descr = [x["descrizione"] for x in vs]
            def moda(lst):
                if not lst:
                    return None
                top = max(set(lst), key=lambda k: (lst.count(k), -k))
                return {"top": top, "quota": quota(lst.count(top), len(lst))}
            formati[fm] = {
                "video": len(vs),
                "durata_mediana_s": mediana([x["durata"] for x in vs]),
                "giorno": moda(giorni), "ora": moda(ore),
                "giorni": [giorni.count(i) for i in range(7)],
                "views": {"mediana": fs["mediana"], "n": fs["n"], "affidabile": fs["affidabile"]},
                "fuori_scala": fs["fuori"],
                "like_mille": mediana([x["like"] / x["views"] * 1000 for x in maturi if x["views"] and x["like"] is not None]),
                "commenti_mille": mediana([x["commenti"] / x["views"] * 1000 for x in maturi if x["views"] and x["commenti"] is not None]),
                "titolo_car": mediana([len(x["titolo"]) for x in vs]),
                "maiuscole": mediana([maiuscole(x["titolo"]) for x in vs]),
                "emoji": quota(sum(1 for x in vs if EMOJI.search(x["titolo"])), len(vs)),
                "hashtag_titolo": quota(sum(1 for x in vs if HASHTAG.search(x["titolo"])), len(vs)),
                "hashtag_descr": quota(sum(1 for d in descr if HASHTAG.search(d)), len(vs)),
                "hashtag_descr_n": mediana([len(HASHTAG.findall(d)) for d in descr]),
                "tag_n": mediana([len(x["tag"]) for x in vs]),
                "tag_car": mediana([sum(len(t) for t in x["tag"]) for x in vs]),
                "senza_tag": quota(sum(1 for x in vs if not x["tag"]), len(vs)),
                "capitoli": quota(sum(1 for d in descr if CAPITOLI.search(d)), len(vs)),
                "link": quota(sum(1 for d in descr if LINK.search(d)), len(vs)),
            }
            med = fs["mediana"] if fs["affidabile"] else None
            for x in vs:
                titoli.append({"canale": c["id"], "nome": c["nome"], "mercato": c["mercato"], "lingua": LINGUA[c["mercato"]],
                               "tipo": fm, "video": x["video"], "titolo": x["titolo"], "temi": x["temi"],
                               "rapporto": (x["views"] / med) if (med and x["maturo"]) else None})
        risultati.append({"id": c["id"], "nome": c["nome"], "mercato": c["mercato"], "gruppo": c["gruppo"],
                          "lingua": LINGUA[c["mercato"]], "totale_formati": tutti, "formati": formati})
    temi = []
    for tid, gruppo, it, es, _ in TEMI:
        voce = {"id": tid, "gruppo": gruppo, "it": it, "es": es}
        for fm in FORMATI:
            sel = [t for t in titoli if t["tipo"] == fm and tid in t["temi"]]
            rap = [t["rapporto"] for t in sel if t["rapporto"] is not None]
            per_lingua = {}
            for lg in ("it", "es", "en", "de"):
                sl = [t for t in sel if t["lingua"] == lg]
                rl = [t["rapporto"] for t in sl if t["rapporto"] is not None]
                per_lingua[lg] = {"video": len(sl), "canali": len({t["canale"] for t in sl}),
                                  "rapporto": round(statistics.median(rl), 2) if rl else None, "misurati": len(rl)}
            voce[fm] = {"video": len(sel), "canali": len({t["canale"] for t in sel}),
                        "rapporto": round(statistics.median(rap), 2) if rap else None, "misurati": len(rap),
                        "lingue": per_lingua}
        temi.append(voce)
    senza_tema = {fm: sum(1 for t in titoli if t["tipo"] == fm and not t["temi"]) for fm in FORMATI}
    return {"data": ultima.isoformat(), "dal": inizio12.isoformat(), "maturi_fino_al": fine30.isoformat(),
            "conteggi": conti, "anomalie": anomalie, "canali": risultati, "temi": temi,
            "titoli_senza_tema": senza_tema, "titoli": titoli}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    arg = sys.argv[1:]
    dati = pathlib.Path(arg[arg.index("--dati") + 1]) if "--dati" in arg else QUI / "dati"
    solo = set(arg[arg.index("--solo") + 1].split(",")) if "--solo" in arg else None
    uscita = pathlib.Path(arg[arg.index("--uscita") + 1]) if "--uscita" in arg else dati / "analisi.json"
    ris = analizza(dati, solo)
    titoli = ris.pop("titoli")
    if "--titoli" in arg:
        json.dump(titoli, open(arg[arg.index("--titoli") + 1], "w", encoding="utf-8", newline=chr(10)), ensure_ascii=False, indent=0)
    tmp = uscita.with_suffix(".tmp")
    json.dump(ris, open(tmp, "w", encoding="utf-8", newline=chr(10)), ensure_ascii=False, indent=1, default=str)
    os.replace(tmp, uscita)
    k = ris["conteggi"]
    print(f"Analisi del {ris['data']}: canali {k['canali']}, video letti {k['video_letti']}, analizzati (12 mesi) "
          f"{k['video_analizzati']}, scartati senza contatori {k['scartati_senza_contatori']}, senza data "
          f"{k['scartati_senza_data']}, fuori dai 12 mesi {k['fuori_12_mesi']}, anomalie {len(ris['anomalie'])} "
          f"{ris['anomalie']}; titoli senza tema {ris['titoli_senza_tema']}")
