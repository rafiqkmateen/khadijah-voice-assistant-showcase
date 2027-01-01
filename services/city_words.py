r"""The words by which the local news reader (city_digest.py) judges a headline: data, no logic.

One row for each language: its alert words, its drill words (practice, never an alert) and its
everyday traffic words (never an alert); English has none for traffic. Each is a search pattern,
looked for by itself and in any capitals. A language with no row here is judged by its English.

The words of French, German, Portuguese, Italian and Dutch are a best effort: they can miss an
alert or tell other news as one (tests/news_fixtures/alert_headlines.py names some).
"""

from typing import NamedTuple


class Words(NamedTuple):
    """The words of one language."""

    alert: tuple
    drill: tuple
    traffic: tuple = ()


def _unless_ready(word, event, ready, purpose, trouble):
    """The pattern of a bare `word` (emergency), quiet only in a headline about getting ready.

    Such a headline is one plain sentence (no comma, colon or the like), tells of new gear or staff
    (`ready`) and what it is for (`purpose`), has no sign of `trouble`, and never uses the word for
    one emergency (`event`), only in general, as in "emergency services". In doubt: an alert.
    """
    return (rf"(?s:^(?!(?=[^,:;.!?–—]*[.!]?\s*$)(?=.*{ready})(?=.*{purpose})"
            rf"(?!.*{trouble})(?!.*{event})).*{word})")


_GEAR_EN = (r"(?:vehicles?|trucks?|engines?|ambulances?|equipment|gear|boats?|helicopters?"
            r"|motorcycles?|stations?)")
_EMERGENCY_EN = _unless_ready(
    r"\bemergency\b",
    event=r"\bemergency\b(?!\s+(?:response|services?|care|equipment|gear|vehicles?|rooms?|units?"
          r"|departments?|cent(?:er|re)s?|staff|capacity)\b)",
    ready=r"\b(?:(?:new|donat\w+|deliver\w*|receiv\w+|inaugurat\w+|acquir\w+|buys?|bought"
          rf"|purchas\w+|unveil\w*)\s+(?:[\w-]+\s+){{0,3}}{_GEAR_EN}"
          r"|(?:new|train\w*|hir(?:es?|ed|ing))\s+(?:[\w-]+\s+){0,3}(?:firefighters?|paramedics?"
          r"|nurses?|doctors?|staff))\b",
    purpose=r"\b(?:(?:strengthen|improv|boost|reinforc|enhanc|upgrad|expand|moderni[sz])\w*\s+"
            rf"(?:[\w-]+\s+){{0,3}}emergency|{_GEAR_EN}\s+for\s+(?:the\s+)?emergency"
            r"|inaugurat\w+|donat\w+)\b",
    trouble=r"\b(?:after|amid|as|during|while|because|due|dead|deaths?|die[sd]?|kill\w*|injur\w+"
            r"|wound\w*|hurt|victims?|explo\w+|blasts?|burn\w*|blaze|smoke|flood\w*|storms?"
            r"|hurricanes?|wildfires?|landslides?|mudslides?|cholera|dengue|hit|declar\w*"
            r"|crash\w*|collid\w*|overturn\w*"
            r"|collaps\w*|leak\w*|spill\w*|missing|trapped|rescued|stranded|evacu\w*|outbreak"
            r"|battl\w+|attack\w*|shooting|threat\w*|sink\w*|sank|calls?|called|rush\w*|sent"
            r"|disasters?|calamity|warn\w*|alerts?|respond\w*|deploy\w*|arriv\w*|rains?|rainfall"
            r"|rivers?|ris(?:es?|ing)|drought|heat\w*|winds?|waves?|quakes?|crisis"
            r"|fires?(?!\s+(?:trucks?|engines?|departments?|stations?|services?|brigades?|boats?"
            r"|vehicles?|equipment)\b))\b")
_EMERGENCY_ES = _unless_ready(
    "emergencia",
    event=r"(?<!\bde )emergencia(?!s)",
    ready=r"\b(?:(?:nuev[oa]s?|modern[oa]s?|entreg\w+|don(?:a|an|ó|aron|ad[oa]s?)|recib\w+"
          r"|inaugur\w+|ad(?:quier|quir)\w+|compr(?:a|an|ó|aron)|estren\w+)\s+(?:[\w-]+\s+){0,3}"
          r"(?:vehículos?|cami(?:ón|ones)|máquinas?|maquinaria|carros?|ambulancias?|equipos?"
          r"|equipamiento|lanchas?|motos?|motocicletas?|helicópteros?|estaci(?:ón|ones))"
          r"|(?:nuev[oa]s?|capacit\w+|entren\w+)\s+(?:[\w-]+\s+){0,3}(?:bomber[oa]s?|socorristas?"
          r"|paramédicos?|personal))\b",
    purpose=r"\b(?:(?:fortalec|mejor|refuerz|reforz|moderniz|amplí|ampli)\w*\s+"
            r"(?:[\w-]+\s+){0,3}emergencias?"
            r"|para\s+(?:atender|responder|la\s+atención|mejorar|fortalecer|reforzar)\s+"
            r"(?:[\w-]+\s+){0,4}emergencias?|inaugur\w+)\b",
    trouble=r"\b(?:tras|luego\s+de|después\s+de|por|ante|durante|mientras|debido|mur\w+|muer\w+"
            r"|fallec\w*|herid\w*|lesionad\w*|víctimas?|explo(?:sión|siones|siv\w+|t\w+)|arde\w*"
            r"|fuego|humo|quema\w*|incendios?|declar\w*|estado\s+de|zona\s+de|situación\s+de"
            r"|caso\s+de|calamidad\w*|colaps\w*|derrumb\w*|deslizamientos?|vendaval\w*|huracanes"
            r"|fugas?|derrame\w*|desaparecid\w*|atrapad\w*|rescatad\w*|cho(?:ca|can|có"
            r"|caron|ques?)"
            r"|volc\w+|balacera|accidente\w*|brotes?|ataque\w*|inund\w*|damnificad\w*|afectad\w*"
            r"|evacu\w*|desastre\w*|tragedia|llamad\w*|alertas?|desplieg\w*|despleg\w*|lluvias?"
            r"|aguaceros?|r[ií]os?|crecientes?|crecidas?|sequías?|calor|vientos?|oleaje|crisis"
            r"|anegad\w*|aislad\w*|incomunicad\w*|bloquead\w*|intoxicad\w*|ahogad\w*|dengue)\b")

ROWS = {
    "en": Words(
        alert=(r"\b(?:water|power)\s+(?:outage|cut|shut-?off)s?\b", r"\bblackout\b",
               r"\bboil[- ]water\b", r"\bflood(?:s|ing)?\b", r"\bflash\s+flood",
               r"\bhurricane\b", r"\btornado\b", r"\btyphoon\b", r"\bcyclone\b",
               r"\bearthquake\b", r"\bwildfire\b", r"\bevacuat\w*", r"\bcurfew\b",
               r"\bstate\s+of\s+emergency\b", _EMERGENCY_EN,
               r"\b(?:storm|weather|red|amber)\s+(?:warning|alert)\b", r"\blandslide\b"),
        # "exercise caution" is advice in a real alert, not a practice
        drill=(r"\bdrills?\b",
               r"\bexercise\b(?!\s+(?:(?:the|all|every|due|utmost|extreme|extra|great|greater|more"
               r"|increased|heightened|high|maximum|proper|reasonable|particular|special|a"
               r"|degree|of)"
               r"\s+){0,5}"
               r"(?:caution|care|vigilance|restraint|patience|prudence|judge?ment"
               r"|common\s+sense)\b)"),
    ),
    "es": Words(
        alert=(r"cortes?\s+de\s+agua", r"sin\s+agua\b", r"cortes?\s+de\s+luz", "apagón",
               r"sin\s+energía", r"sin\s+luz\b", "derrumbe", "colapso",
               "inundaci(?:ón|ones)", _EMERGENCY_ES, r"alerta\s+(?:roja|naranja|amarilla)",
               "huracán", "tormenta", "ciclón", r"toque\s+de\s+queda", "evacuación",
               r"alerta\s+de\s+seguridad",
               r"\bterremotos?\b(?!\s+(?:polític|financier))", r"\bsismos?\b",
               r"\bdeslizamientos?\s+de\s+tierra\b", r"\bincendios?\s+forestal(?:es)?\b",
               r"\bevac(?:u|ú)an?\b(?!\s+(?:a\s+un|al)\s+herid)", r"\bevacuad[oa]s\b",
               # spelled as in English; not "se ha tornado" (has turned) and not the curtains
               r"(?<!\bha )(?<!\bhan )(?<!\bhabía )\btornado\b",
               r"(?<!\bcortina )(?<!\bcortinas )\bblackout\b"),
        drill=(r"simulacros?\b",),
        # only one that opens with the traffic, in one piece (no comma or colon behind it), and
        # names no evacuation, collapse, cut, earthquake or death
        traffic=(r"^(?!.*(?:evacu|derrumb|colapso|sin\s+(?:agua|luz|energía)|terremoto|sismo"
                 r"|muert))\W*(?:\w+\s+)?(?:cierres?\s+vial(?:es)?|tráfico|vías?\s+cerradas?"
                 # the last one is the traffic rule of one country's cities
                 r"|congestión|movilidad|pico\s*y\s*placa)\b[^,:;]*$",),
    ),
    "fr": Words(
        alert=(r"\bcoupures?\s+(?:\w+\s+)?(?:d['’]\s?(?:eau|[ée]lectricit[ée])|de\s+courant)\b",
               r"\b(?:eau|[ée]lectricit[ée]|courant)\s+(?:potable\s+)?coup[ée]e?\b",
               r"\b(?:eau|[ée]lectricit[ée])\b.{0,30}\b(?:interromp|suspend)ue?\b",
               r"\b(?:sans|priv[ée]e?s?\s+d['’])\s?(?:eau|[ée]lectricit[ée])\b",
               r"\b(?:sans|priv[ée]e?s?\s+de)\s+courant\b(?!\s+d['’]\s?air)",
               r"\bpannes?\s+(?:\w+\s+)?(?:d['’]\s?[ée]lectricit[ée]|de\s+courant"
               r"|[ée]lectriques?)\b",
               r"\bblack[\s-]?outs?\b",
               r"\beau\b.{0,25}\b(?:non[\s-]potable|impropre|plus\s+potable)\b",
               r"\b(?:faire\s+bouillir|bouill(?:ir|ez))\s+(?:l['’]\s?|votre\s+)eau\b",
               r"\bavis\s+d['’]\s?[ée]bullition\b",
               r"\binondations?\b", r"\binond[ée]e?s?\b(?!\s+(?:de|des|d['’])\b)",
               r"(?:^\W*|:\s*|\b(?:la|les|des|une|en|alerte|vigilance)\s+)crues?\b(?!\s+ou\b)",
               r"\b(?:rivi[èe]re|fleuve|ruisseau)x?s?\b.{0,15}\bd[ée]bord\w+",
               r"\bouragans?\b", r"\btornades?\b", r"\btyphons?\b", r"\bcyclones?\b",
               r"\btemp[êe]tes?\b(?!\s+(?:dans\s+un\s+verre|politique|m[ée]diatique)\b)",
               r"\borages?\b(?!\s+de\s+critiques)", r"\bs[ée]ismes?\b(?!\s+politique)",
               r"\btremblements?\s+de\s+terre\b", r"\bterre\b.{0,12}\btrembl(?:e|é)\b",
               r"\bsecousses?\s+(?:sismique|tellurique)s?\b",
               r"\b(?:feux?|incendies?)\s+de\s+(?:for[êe]t|broussaille|v[ée]g[ée]tation)s?\b",
               r"\b[ée]vacu(?:er?|ez|ent|ations?|[ée]e?s)\b"
               r"(?!\s+(?:des\s+(?:eaux|d[ée]chets)|d['’]\s?(?:eau|air)|sanitaires?)\b)",
               # one person taken away hurt is no alert
               r"\b[ée]vacu[ée]e?\b(?!\s+(?:(?:sur|en)\s+(?:une?\s+)?(?:civi[èe]re|brancard)"
               r"|(?:vers|[àa])\s+(?:l['’]|un\s)\s?h[ôo]pital)\b)",
               r"\bcouvre[-\s]feux?\b", r"\b[ée]tat\s+d['’]\s?urgence\b",
               r"\b(?:vigilance|alerte)s?\s+(?:rouge|orange|jaune|m[ée]t[ée]o|vent|pluie"
               r"|neige|cyclonique)s?\b",
               r"\balertes?\s+(?:de\s+)?s[ée]curit[ée]\b", r"\bglissements?\s+de\s+terrain\b",
               r"\b[ée]boulements?\b", r"\bcoul[ée]es?\s+de\s+boue\b",
               r"\beffondrements?\b(?!\s+(?:des?|du|de\s+la|de\s+l['’])\s?(?:prix|cours|ventes?"
               r"|march[ée]s?|bourse|monnaie|[ée]conomie|gouvernement|parti|secteur)\b)",
               r"\b(?:immeuble|b[âa]timent|maison|pont|toit|toiture|mur|balcon|tunnel)s?\b"
               r".{0,30}\beffondr(?:er?|ent|[ée]e?s?)\b"),
        # a military exercise can start a fire, and "en exercice" is "in office"
        drill=(r"(?<!\ben )\bexercices?\b(?!\s+(?:militaire|de\s+(?:tir|ses|leurs|son|sa)\b))",
               r"\bs['’]exercent?\b", r"\bsimul(?:ations?|e|ent|er|[ée]e?s?)\b"),
        # only one that opens with the traffic, in one piece (no comma or colon behind it), and
        # names no evacuation, collapse, cut or earthquake
        traffic=(r"^(?!.*(?:[ée]vacu|effondr|(?:sans|d['’])\s?(?:eau|[ée]lectri)"
                 r"|(?:sans|de)\s+courant|s[ée]isme|tremblement))\W*"
               r"(?:[a-z]{1,2}\s?\d+\W+)?(?:de\s+)?(?:\w+\s+)?(?:bouchons?|embouteillages?"
               r"|(?:circulation|trafic)\s+(?:difficile|dense|ralenti|perturb[ée])e?)\b"
               r"[^,:;]*$",
               r"^(?!.*(?:[ée]vacu|effondr|(?:sans|d['’])\s?(?:eau|[ée]lectri)"
                 r"|(?:sans|de)\s+courant|s[ée]isme|tremblement))\W*"
               r"(?:[a-z]{1,2}\s?\d+\W+)?(?:de\s+)?(?:\w+\s+)?(?:fermetures?\s+de\s+(?:la\s+"
               r"|l['’]\s?)?(?:route|rue|voie|autoroute)s?\b|(?:route|rue|voie|autoroute)s?\b"
               r"[^,:;.]{0,40}\b(?:ferm|coup|barr)[ée]e?s?\b)[^,:;]*$"),
    ),
    "de": Words(
        alert=(r"\b(?:trink)?wasser(?:ausf(?:a|ä|ae)ll|abschaltung|sperrung)\w*",
               r"\bstrom(?:ausf(?:a|ä|ae)ll|abschaltung|sperrung)\w*", r"\bstromlos\b",
               r"\b(?:ohne|kein(?:en)?)\s+(?:flie(?:ß|ss)end\w+\s+)?(?:(?:trink|leitungs)?wasser"
               r"|strom)\b(?!\s+aus\b)",
               r"\b(?:wasser|strom)(?:versorgung|netz)?\b.{0,30}\b(?:ausgefallen|unterbrochen"
               r"|zusammengebrochen|abgestellt)\b",
               r"\bf(?:ä|ae)llt\b.{0,30}\b(?:wasser|strom)(?:versorgung)?\b.{0,25}\baus\b",
               r"\b(?:wasser|strom)(?:versorgung)?\s+f(?:ä|ae)llt\b.{0,25}\baus\b",
               r"\bblack[\s-]?outs?\b", r"\b(?:trink|leitungs)?wasser\b.{0,20}\babkochen\b",
               r"\babkoch(?:gebot|empfehlung|pflicht)\w*",
               r"\w*hochwasser(?![-\s]?schutz)\w*",
               r"\b(?:ü|ue)ber(?:schwemm|flut)ung(?:en|sgefahr)?\b",
               r"\b(?:keller|stra(?:ß|ss)en?|(?:alt|innen)?stadt|viertel|ort|dorf|d(?:ö|oe)rfer"
               r"|h(?:ä|ae)user|unterf(?:ü|ue)hrung|tal|campingplatz)\b(?:(?!tourist).){0,30}"
               r"\b(?:(?:ü|ue)ber(?:flutet|schwemmt)|unter\s+wasser)\b",
               r"\b(?:ü|ue)ber\s+die\s+ufer\b", r"\bland\s+unter\b",
               r"\b(?:sturz|sturm|jahrhundert)flut(?:en)?\b", r"\bflutwellen?\b",
               r"\bhurrikan(?:e|en|s)?\b",
               r"\b(?:tornados?|windhosen?)\b(?!-(?:jet|kampf|pilot))",
               r"\btaifun(?:e|s)?\b",
               r"\bzyklon(?:e|en|s)?\b(?![\s-]+b\b)", r"\borkan\w*", r"\bunwetter\w*",
               r"\bsturm(?:warnung|tief|b(?:ö|oe)e|sch(?:ä|ae)d)\w*",
               r"\b(?:herbst|winter|schnee|sand|tropen|wirbel)st(?:u|ü|ue)rme?n?\b",
               r"\b(?:schwere|heftige|tropische)[rsnm]?\s+st(?:u|ü|ue)rme?n?\b",
               # "Sturm" by itself is a club, an attack and a rush too
               r"\bsturm\s+(?:fegt|tobt|w(?:ü|ue)tet|zieht|richtet|naht|deckt|entwurzelt|sorgt"
               r"|rei(?:ß|ss)t|trifft(?!\s+auf)|(?:ü|ue)ber)\b",
               r"\b(?:nach|wegen|durch|vor)\s+sturm\b(?!\s+auf)", r"^\W*sturm\s*:",
               r"(?<!reinigendes )\bgewitter(?!stimmung)\w*",
               r"\berde\b.{0,15}\bbeb(?:t|te)\b",
               r"(?<!politisches )\berdbeben(?:s|geb\w+)?\b",
               r"\berdst(?:o|ö|oe)(?:ß|ss)(?:e|en)?\b",
               r"\b(?:wald|vegetations|busch|moor)br(?:a|ä|ae)nd(?:e|es|en|s)?\b",
               r"\w*evakuier\w*",
               # "geräumt" is also said of an eviction
               r"(?<!besetztes )(?<!besetzte )\b(?:geb(?:ä|ae)ude|h(?:ä|ae)user|(?:wohn|hoch)?haus"
               r"|schule|kita|bahnhof|klinik|krankenhaus|viertel|stadtteil)\b.{0,30}"
               r"\bger(?:ä|ae)umt\b",
               r"\bausgangssperren?\b",
               r"\bnotstand\b(?!\s+(?:in|an|bei)\s+(?:der\s+pflege|(?:den\s+)?(?:kliniken|schulen"
               r"|kitas|krankenh\w+)))",
               r"\bkatastrophen(?:fall|alarm)\b",
               r"\bausnahmezustand\b.{0,20}\b(?:ausgerufen|verh(?:ä|ae)ngt)\b",
               r"\b(?:wetter|regen|starkregen|schnee|glatteis|hitze)warnung(?:en)?\b",
               r"\b(?:warn|alarm)stufe\s+(?:rot|orange|gelb)\b",
               r"\b(?:rote[rn]?|orange(?:ne)?|gelbe)\s+(?:warnung(?:en)?|alarm)\b",
               r"\bsicherheitswarnung(?:en)?\b",
               r"\b(?:erd|hang|berg)rutsch(?:e|es|en|s)?\b(?!\s+bei\s+der\s+wahl)",
               r"\b(?:felsst(?:u|ü|ue)rze?|schlammlawinen?)\b",
               r"\b\w*(?<!kurs)(?<!preis)einsturz(?:gefahr)?\b", r"\beingest(?:ü|ue)rzt\w*",
               r"\bst(?:ü|ue)rz(?:t|en)\b.{0,30}\bein(?=\s*(?:$|[,:;.–-]|und\b))"),
        # a military exercise can start a fire; "Ausübung" and "Trübung" are other words
        drill=(r"(?<!aus)(?<!tr)(?<!militär)(?<!schieß)(?<!schiess)(?:ü|ue)bung"
               r"(?:en|s(?:alarm|einsatz|szenario|lage))?\b",
               r"\b(?:ü|ue)b(?:t|en)\b(?!\s+(?:\w+\s+)?(?:kritik|druck))", r"\b(?:ge)?probt\b",
               r"\bproben\s+(?:den\s+)?(?:ernstfall|evakuierung)\b",
               r"\bprobealarm\w*", r"\bwarntag\w*"),
        # only one that opens with the traffic, in one piece (no comma or colon behind it), and
        # names no evacuation, collapse, cut or earthquake
        traffic=(r"^(?!.*(?:evaku|einst(?:u|ü|ue)rz|eingest"
                 r"|(?:ohne|kein(?:en)?)\s+(?:strom|\w*wasser)|stromlos|ger(?:ä|ae)umt"
                 r"|erdbeben))\W*"
               r"(?:[a-z]{1,2}\s?\d+\W+)?(?:\w+\s+)?(?:staus?|verkehr"
               r"|verkehrs(?:behinderung|chaos)\w*)\b[^,:;]*$",
               r"^(?!.*(?:evaku|einst(?:u|ü|ue)rz|eingest"
                 r"|(?:ohne|kein(?:en)?)\s+(?:strom|\w*wasser)|stromlos|ger(?:ä|ae)umt"
                 r"|erdbeben))\W*"
               r"(?:\w+\s+)?(?:(?:stra(?:ß|ss)en|voll|autobahn)sperrung(?:en)?\b"
               r"|(?:\w*stra(?:ß|ss)en?|autobahn|[a-z]\s?\d+)\b[^,:;.]{0,40}"
                 r"\bgesperrt\b)[^,:;]*$"),
    ),
    "pt": Words(
        alert=(r"\b(?:cortes?|faltas?|quedas?|interrup(?:ção|ções|cao|coes))\s+(?:d[eao]\s+"
               r"|[nd][oa]\s+(?:fornecimento|abastecimento|distribuição)\s+de\s+)?"
               r"(?:[áa]gua|luz|energia|elec?tricidade)\b",
               r"\bfalta\s+d['’]\s?[áa]gua\b", r"\btorneiras\s+secas\b",
               r"\bsem\s+(?:abastecimento\s+de\s+)?(?:[áa]gua|luz|energia|elec?tricidade)\b",
               r"\b(?:fornecimento|abastecimento)\s+de\s+(?:[áa]gua|energia)\b.{0,30}"
               r"\b(?:suspens|interromp|cortad)\w*",
               r"\bapag(?:ão|ões|ao|oes)\b(?!\s+de\s+(?:m[ãa]o|dados|talentos|professores)\b)",
               r"\bblecautes?\b", r"(?<!\bcortina )(?<!\bcortinas )\bblack[\s-]?outs?\b",
               r"\b(?:cidade|bairro|vila|zona|casa|rua)s?\b.{0,15}\b[àa]s\s+escuras\b",
               r"\bferv(?:er|am|a)\s+(?:a\s+)?[áa]gua\b",
               r"\b[áa]gua\b.{0,20}\b(?:impr[óo]pria\s+(?:para|ao)\s+(?:o\s+)?consumo"
               r"|n[ãa]o\s+pot[áa]vel)\b",
               r"\binunda(?:ção|ções|cao|coes)\b", r"\benchentes?\b", r"\balagamentos?\b",
               r"\b(?:rua|casa|bairro|avenida|cidade|zona|t[úu]nel|t[úu]neis)s?\b.{0,20}"
               r"\b(?:alagad|inundad)[oa]s?\b",
               r"\b(?:rio|ribeira)s?\b.{0,20}\btransbord\w+",
               r"\bcheias?\s+d[eoa]s?\s+(?:rio|ribeir)\w*", r"\bem\s+cheia\b",
               # "cheias" is "full" too
               r"(?:^\W*|:\s*|\b(?:as|das|nas|pelas|por|com|de|às)\s+)cheias\b(?!\s+de\b)",
               r"\bfurac(?:ão|ões|ao|oes)\b",
               # "tornado" is "made" too: "tornado público"
               r"(?<!\bfoi )(?<!\bser )(?<!\bsido )(?<!\bter )(?<!\btem )(?<!\btinha )(?<!\bse )"
               r"\btornado\b(?!\s+(?:p[úu]blic|obrigat|poss|oficia|real|nul))",
               r"\btornados\b(?!\s+(?:p[úu]blic|obrigat|poss))",
               r"\btuf(?:ão|ões|ao|oes)\b", r"\bciclones?\b",
               r"\btempestades?\b(?!\s+(?:n?um\s+copo|em\s+(?:um\s+)?copo|de\s+ideias))",
               # "temporal" is "of time" too: "marco temporal"
               r"(?:^\W*|[:,]\s*|\b(?:um|o|do|pelo|ao|por|de|com|após|fortes?|novo|violento)\s+)"
               r"tempora(?:l|is)\b",
               r"\btrovoadas?\b", r"\bvendava(?:l|is)\b",
               r"\bterr[ea]motos?\b(?!\s+pol[íi]tico)", r"\bsismos?\b",
               r"\bterra\s+trem(?:e|eu)\b",
               r"\b(?:abalos?\s+s[íi]smicos?|tremor(?:es)?\s+de\s+terra)\b",
               r"\b(?:inc[êe]ndio|fogo)s?\s+(?:(?:florest|rur)(?:al|ais)"
               r"|em\s+(?:mata|mato|vegeta\w+))\b",
               r"\bevacu(?:a|am|ou|aram|ar|ad[oa]s?|a(?:ção|ções|cao|coes))\b",
               r"\btoques?\s+de\s+recolher\b", r"\brecolher\s+obrigat[óo]rio\b",
               r"\b(?:estado|situa(?:ção|cao))\s+de\s+(?:emerg[êe]ncia|calamidade)\b",
               r"\b(?:alertas?|avisos?)\s+(?:vermelhos?|laranjas?|amarelos?|meteorol[óo]gicos?)\b",
               r"\balertas?\s+(?:de|para|por)\s+(?:seguran[çc]a|chuvas?|ventos?)\b",
               r"\bdeslizamentos?\b", r"\bdesabamentos?\b", r"\bdesmoronamentos?\b",
               r"\bderrocadas?\b(?!\s+(?:eleitoral|pol[íi]tica|financeira|d[oa]\s+(?:partido"
               r"|equipa|bolsa)))",
               r"\b(?:pr[ée]dio|casa|ponte|muro|tec?to|telhado|edif[íi]cio|barranco|encosta)s?\b"
               r".{0,25}\b(?:desab|desmoron|desliz)(?!amento)\w+",
               r"\bcolapsos?\s+d[eao]\s+(?:uma?\s+)?(?:pr[ée]dio|ponte|edif[íi]cio|viaduto)\b"),
        # a military exercise can start a fire, and "em exercício" is "in office"
        drill=(r"\bsimulados?\b", r"\bsimulacros?\b", r"\bsimula(?:m|ção|ções|cao|coes)?\b",
               r"(?<!\bem )\bexerc[íi]cios?\b(?!\s+(?:militar|(?:d[aeo]s?\s+)?(?:suas?\s+)?"
               r"(?:cargo|fun[çc]|mandato|profiss|poder|presid|f[íi]sic|fiscal)))"),
        # only one that opens with the traffic, in one piece (no comma or colon behind it), and
        # names no evacuation, collapse, cut or earthquake
        traffic=(r"^(?!.*(?:evacu|desab|desmoron|sem\s+(?:[áa]gua|luz|energia)"
                 r"|sismo|terr[ea]moto|sem\s+elec?tricidade))\W*"
               r"(?:[a-z]{1,2}[\s-]?\d+\W+)?(?:\w+\s+)?(?:(?:engarrafa|congestiona)mentos?"
               r"|tr[âa]nsito\s+(?:lento|parado|intenso|interditado|congestionado|cortado"
               r"|interrompido))\b[^,:;]*$",
               r"^(?!.*(?:evacu|desab|desmoron|sem\s+(?:[áa]gua|luz|energia)"
                 r"|sismo|terr[ea]moto|sem\s+elec?tricidade))\W*"
               r"(?:[a-z]{1,2}[\s-]?\d+\W+)?(?:\w+\s+)?(?:(?:interdi(?:ção|ções|cao|coes)"
               r"|cortes?)\s+(?:de|da|das|na|nas)\s+(?:rua|via|avenida|estrada|rodovia)s?\b"
               r"|(?:rua|via|avenida|estrada|rodovia)s?\b[^,:;.]{0,40}"
               r"\b(?:interditad|fechad|bloquead|cortad)[oa]s?\b)[^,:;]*$"),
    ),
    "it": Words(
        alert=(r"\b(?:interruzion|sospension)[ei]\b.{0,30}"
               r"\b(?:acqua|idric\w+|elettric\w+|energia|corrente)\b",
               r"\bsenz(?:a\s+|['’]\s?)acqua\b",
               r"\bsenza\s+(?:luce|corrente|elettricit[àa]|energia\s+elettrica)\b(?!\s+naturale)",
               r"\bmancanza\s+(?:d['’]\s?|di\s+)(?:acqua|corrente|luce)\b",
               r"\b(?:manca|salta)\s+(?:l['’]\s?|la\s+)?(?:acqua|corrente|luce)\b",
               r"\brubinetti\s+a\s+secco\b",
               r"\bguasto\s+(?:idrico|alla\s+rete\s+(?:idrica|elettrica))\b",
               r"\b(?:citt[àa]|quartiere|paese|case|zona)\b.{0,15}\bal\s+buio\b",
               r"\bblack[\s-]?out\b",
               r"\bacqua\b.{0,20}\bnon\s+(?:[èe]\s+)?potabile\b",
               r"\bboll(?:ire|ite)\s+l['’]\s?acqua\b(?!\s+(?:della|per\s+la)\s+pasta)",
               r"\b(?:vietato|divieto\s+di|non)\s+bere\s+l['’]\s?acqua\b",
               r"\balluvion[ei]\b", r"\bromp\w+\s+gli\s+argini\b",
               r"\b(?:in|es)ondazion[ei]\b", r"\besonda(?:no|t[oaie])?\b",
               r"\binondat[oaie]\b(?!\s+d[ia]\b)", r"\ballaga(?:ment[oi]|t[oaie])\b",
               r"\b(?:fium|torrent)[ei]\b.{0,20}\bin\s+piena\b",
               r"\bpiena\s+del\s+(?:fiume|torrente)\b",
               r"\bnubifrag(?:io|i)\b", r"\bbomb[ae]\s+d['’]\s?acqua\b",
               r"\buragan[oi]\b(?!\s+di\s+applausi)",
               r"\btornado\b", r"\btromb[ae]\s+d['’]\s?aria\b",
               r"\btifon[ei]\b", r"\bciclon[ei]\b",
               r"\btempest[ae]\b(?!\s+(?:in\s+un\s+bicchier|perfett|politic|di\s+emozioni))",
               # "temporale" is "of time" too: "arco temporale"
               r"(?:^\W*|[:,]\s*|\b(?:un|il|i|dei|del|dal|dai|per|forti?|forte|violent[oi]"
               r"|intens[oi]|nuov[oi]|allerta)\s+)temporal[ei]\b",
               r"\bterremot[oi]\b(?!\s+(?:politic|giudiziari))", r"\bsism[ai]\b",
               r"\bterra\b.{0,10}\btrema\w*",
               r"\bscoss[ae]\s+(?:sismic\w+|di\s+magnitudo|avvertit\w+)",
               r"\b(?:incend(?:io|i)|rogo)\b.{0,12}\b(?:boschiv[oi]|bosc(?:o|hi)|pinet[ae]"
               r"|sterpagli[ae])\b",
               r"\bevacua(?:zion[ei]|t[oaie]|re|no)?\b", r"\bcoprifuoco\b",
               r"\bstato\s+d(?:i\s+|['’]\s?)(?:emergenza|calamit[àa])\b",
               r"\ballert[ae]\s+(?:ross[ae]|arancion[ei]|giall[ae]|meteo|maltempo|pioggia"
               r"|vento|neve)\b",
               r"\ballert[ae]\s+(?:di\s+|per\s+la\s+)?sicurezza\b", r"(?<!\bborsa )\bfran[ae]\b",
               r"\bsmottament[oi]\b", r"\b(?:colat|valang)[ae]\s+di\s+fango\b",
               r"\bcroll(?:[oai]|ano|at[oaie])\b(?:(?!prezz|vendit|mercat|mutu|bors).){0,25}"
               r"\b(?:palazz\w+|edifici[oi]?|pont[ei]|tett[oi]|mur[oi]|solaio|soffitto|viadotto"
               r"|balcone|cornicione|casa|scuola)\b",
               r"\b(?:palazz\w+|edificio|ponte|tetto|muro|solaio|soffitto|viadotto|balcone"
               r"|cornicione)\b.{0,20}\bcroll(?:a|ano|at[oaie])\b",
               r"\bcroll[oi]\s+in\s+(?:centro|via|piazza|(?:un\s+)?cantiere)\b"),
        # a military exercise can start a fire
        drill=(r"\besercitazion[ei]\b(?!\s+(?:militar|a\s+fuoco))", r"\bsi\s+esercitano\b",
               r"\bsimula(?:zion[ei]|no|t[oaie]|re)?\b", r"\bprov[ae]\s+di\s+evacuazione\b"),
        # only one that opens with the traffic, in one piece (no comma or colon behind it), and
        # names no evacuation, collapse, cut or earthquake
        traffic=(r"^(?!.*(?:evacu|croll|senz(?:a\s+|['’]\s?)(?:acqua|luce|corrente)"
                 r"|terremot|sism[ai]))\W*"
               r"(?:[a-z]{1,2}\s?\d+\W+)?(?:\w+\s+)?(?:ingorg(?:o|hi)"
               r"|cod[ae]\s+(?:in|su|sulla|sull['’])\s?(?:autostrada|tangenziale|statale)"
               r"|traffico\s+(?:intenso|rallentato|bloccato|in\s+tilt))\b[^,:;]*$",
               r"^(?!.*(?:evacu|croll|senz(?:a\s+|['’]\s?)(?:acqua|luce|corrente)"
                 r"|terremot|sism[ai]))\W*"
               r"(?:[a-z]{1,2}\s?\d+\W+)?(?:\w+\s+)?(?:chiusur[ae]\s+(?:stradal[ei]"
               r"|della\s+strada|al\s+traffico)\b"
               r"|(?:auto)?strad[ae]\b[^,:;.]{0,40}\bchius[ae]\b)[^,:;]*$"),
    ),
    "nl": Words(
        alert=(r"\b(?:water|stroom)(?:storing|onderbreking|uitval)(?:en)?\b",
               r"\b(?:stroom|elektriciteits)pannes?\b",
               r"\b(?:zonder|geen)\s+(?:(?:schoon|stromend)\s+)?(?:(?:drink|kraan|leiding)?water"
               r"|stroom|elektriciteit)\b(?!\s+(?:bij\s+de\s+wijn|voor\s+nieuwe))",
               r"\b(?:water|stroom)\b[^,:;.]{0,25}\b(?:uitgevallen|afgesloten"
               r"|(?:valt|viel)\s+uit)\b",
               r"\b(?:valt|viel)\b.{0,25}\b(?:water|stroom)\s+uit\b", r"\bblack[\s-]?outs?\b",
               r"\bkookadvies\b", r"\b(?:drink|kraan)water\b.{0,15}\bkoken\b",
               r"\boverstroming(?:en)?\b", r"\boverstroom[dt]\b(?!\s+(?:met|door\s+toeristen)\b)",
               r"\bbuiten\s+(?:de|haar|zijn)\s+oevers\b",
               r"\b(?:kelders?|straat|straten|huizen|tunnel)\b.{0,15}"
               r"\b(?:loopt|lopen|staat|staan)\s+(?:onder|blank)\b",
               r"\b(?:stad|dorp|wijk|huizen)\b.{0,15}\bin\s+het\s+donker\b",
               r"\bwateroverlast\b", r"\bhoogwater\b", r"\bdijkdoorbra(?:ak|ken)\b",
               r"\borka(?:an|nen)\b", r"\b(?:tornado(?:['’]?s)?|windho(?:os|zen))\b",
               r"\btyfo(?:on|nen)\b", r"\bcyclo(?:on|nen)\b",
               r"(?<!\bloopt )(?<!\bliep )\bstorm(?:schade|vloed|depressie)?\b"
               r"(?!\s+(?:van\s+(?:kritiek|protest|verontwaardiging|reacties)|in\s+een\s+glas)\b)"
               r"(?!\s*\(\d+\))",
               r"\b(?:zomer|najaars|herfst|winter|sneeuw|zand)storm(?:en)?\b",
               r"\b(?:zware|hevige)\s+stormen\b", r"\bstormachtige?\b",
               r"\bonweer(?:sbui(?:en)?)?\b",
               # "noodweer" is "self-defence" too
               r"(?<!\buit )(?<!\bberoep op )(?<!\bclaimt )(?<!\bwas )\bnoodweer\b(?!\s+of\b)",
               r"(?<!politieke )(?<!bestuurlijke )\b(?:aard)?beving(?:en)?\b",
               r"\baardschok(?:ken)?\b", r"\baarde\b.{0,10}\bbee(?:ft|fde)\b",
               r"\bbrand\s+(?:op\s+de\s+hei(?:de)?|in\s+(?:het\s+)?(?:bos|natuurgebied))\b",
               r"\b(?:bos|natuur|heide|duin)brand(?:en)?\b",
               r"\b(?:ge)?[ëe]vacu(?:e\w+|atie\w*)",
               # "ontruimd" is also said of an eviction
               r"^(?!.*(?:krak(?:er|en)|kraak|huurschuld|bezett|tentenkamp))"
               r".*\bontruim(?:d|t|en|ing)\b",
               r"\bavondklok\b", r"\bnoodtoestand\b", r"\bcode\s+(?:rood|oranje|geel)\b",
               r"\bweeralarm\b", r"\b(?:storm|weer|onweers|veiligheids)waarschuwing(?:en)?\b",
               r"(?<!politieke )(?<!electorale )\baardverschuiving(?:en)?\b",
               r"\bmodderstro(?:om|men)\b", r"\binstorting(?:en|sgevaar)?\b",
               r"(?<!markt )\bingestort\w*",
               r"\b(?:flat|dak|gebouw|huis|woning|brug|muur|balkon|parkeergarage|\w*pand)\b"
               r".{0,20}\bstort(?:te)?\b.{0,15}\bin\b"),
        # a military exercise can start a fire; "uitoefening" and "beoefening" are other words
        drill=(r"(?<!uit)(?<!be)(?<!schiet)(?<!militaire )oefening(?:en)?\b",
               r"\boefen(?:t|en|den|de|alarm)\b"),
        # only one that opens with the traffic, in one piece (no comma or colon behind it), and
        # names no evacuation, collapse, cut or earthquake
        traffic=(r"^(?!.*(?:[ëe]vacu|ontruim|ingestort|instort"
                 r"|(?:zonder|geen)\s+(?:stroom|\w*water)"
                 r"|beving))\W*"
               r"(?:[a-z]{1,2}\s?\d+\W+)?(?:\w+\s+)?(?:files?|verkeer"
               r"|verkeers(?:hinder|drukte|opstopping|chaos)\w*)\b[^,:;]*$",
               r"^(?!.*(?:[ëe]vacu|ontruim|ingestort|instort"
                 r"|(?:zonder|geen)\s+(?:stroom|\w*water)"
                 r"|beving))\W*"
               r"(?:\w+\s+)?(?:(?:weg|straat)afsluiting(?:en)?\b|(?:\w*weg(?:en)?|straat"
               r"|straten|[a-z]\s?\d+)\b[^,:;.]{0,40}\b(?:afgesloten|dicht)\b)[^,:;]*$"),
    ),
}
