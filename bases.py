"""Requisitos e tipo de probas, sacados das bases completas.

Cada dato leva a frase oficial da que sae ("c"), para poder comprobalo na páxina.
Formato: {"req": [{"t": tipo, "v": texto, "c": cita}], "pro": [{"t", "v", "e": eliminatoria, "c"}], "ia": bool}
Un detalle baleiro significa que o anuncio non trae bases (remite a outro boletín), non que non haxa requisitos.
"""
from __future__ import annotations

import re

from presentacion import NUM, _frase, _posto, categoria, numero

I = re.IGNORECASE
REQ_TIPOS = ["titulacion", "galego", "carne", "experiencia", "antiguidade", "delitos", "idade", "reserva", "outro"]
RESERVADA = "Praza reservada: mira nas bases quen pode presentarse"
PRO_TIPOS = ["test", "desenvolvemento", "practica", "fisica", "oral", "entrevista", "psicotecnica", "galego", "meritos"]


def limpar_bases(t: str) -> str:
    t = re.sub(r"\s+", " ", t)
    for rx in (r"BOLET[ÍI]N OFICIAL DA PROVINCIA DA CORU[ÑN]A.{0,260}?N[úu]mero de anuncio \d{4}/\d+",
               r"BOP\|Ourense.{0,260}?P[áa]x\. \d+", r"(?:\b\d+ )?N[úu]m\. \d+ [–-] \w+, \d+ de \w+ de \d{4} BOP Lugo",
               r"Anuncio publicado en: Num BOP \d+ año \d+ \([^)]*\)",
               r"Pode verificar a integridade deste documento.{0,330}?\d+ BOPPO", r"As copias en papel deste documento.{0,330}?@xunta\.gal \d+"):
        t = re.sub(rx, " ", t, flags=I)
    t = re.sub(r"(?<=[a-záéíóúñ])- (?=(?!e |ou |o |a |y )[a-záéíóúñ])", "", t)  # palabras partidas ao final da liña
    return re.sub(r"\s+", " ", t).strip()


def _cita(t: str, i: int, f: int) -> str:
    """A frase que contén t[i:f], sen pasar de 320 caracteres."""
    ini = max([t.rfind(s, max(0, i - 170), i) + len(s) for s in (". ", "; ", ": ") if t.rfind(s, max(0, i - 170), i) >= 0] or [t.find(" ", max(0, i - 90)) + 1 if i > 90 else 0])
    m = re.search(r"[.;](?=\s|$)", t[f:f + 200])
    fin = f + m.start() + 1 if m else min(len(t), t.find(" ", min(len(t), f + 150)) if len(t) > f + 150 else len(t))
    return t[ini:fin].strip()[:330]


def _seccion(t: str) -> str:
    """O apartado de requisitos das persoas aspirantes (as citas búscanse logo no texto enteiro)."""
    # Cada boletín titúlao á súa maneira: vale o sitio despois do cal aparecen máis condicións típicas.
    mellor, punto = 2, -1
    for m in re.finditer(r"requisitos|nacionalidad|condici[oó]ns (?:das|dos|de admisi)", t, I):
        n = sum(bool(re.search(rx, t[m.start():m.start() + 3500], I)) for rx in _MARCAS)
        if n > mellor:
            mellor, punto = n, m.start()
    return t[max(0, punto - 1100):punto + 5000] if punto >= 0 else ""


_MARCAS = (r"nacionalidad|uni[oó]n europea", r"inhabilit", r"separad[oa]", r"(?:16|dezaseis|dieciséis) (?:anos|años)", r"xubilaci|jubilaci",
           r"t[ií]tulo (?:de|univ|oficial)|titulaci[oó]n", r"capacidade? funcional", r"data (?:l[ií]mite|en que|de remate|de finaliz)|seguintes requisitos|siguientes requisitos")


def requisitos(t: str) -> list[dict]:
    out, s = [], _seccion(t)

    def pon(tipo, valor, m, base):
        if not any(r["t"] == tipo for r in out):
            out.append({"t": tipo, "v": valor[:1].upper() + valor[1:], "c": _cita(base, m.start(), m.end())})

    for m in re.finditer(r"t[ií]tulo(?: acad[eé]mico| oficial| universitario)*(?: de| en)?:?\s+(?:la |el |o |a )?(.{3,240}?)(?=[.;]|,? (?:ou|o|u) (?:titulaci|t[ií]tulo|outr|equival|calquer|estar)|,? ou equival|,? expedido|,? a la fecha|,? na data|,? que habilit|,? regulad|,? de acordo|,? conforme|,? segundo (?:o|a|os|as|se|el|la)\b|,? para os efectos|\(|$)", s, I):
        v = re.sub(r"^(?:de|en) ", "", m[1]).strip(" ,-")
        if len(v) > 60:
            v = v.split(",")[0]
        if len(v) > 2 and not re.match(r"(familia|equivalen|celga|esixid|exigid|ou |que |oficial|correspond|habilitante|acad|cando|requirid|debidamente|no |t[ií]tulo |[ivx]+ d|haya |obti?d|de |ou equiv|universitarios que|estranx|extranj)", v, I):
            pon("titulacion", v, m, s)
            break
    m = re.search(r"(?:posesi[oó]n|posu[ií]r|titulaci[oó]n|nivel)(?:(?!equivalencias)[^.]){0,140}?(?:ensinanza|educaci[oó]n|enseñanza) secundaria obri?gat\w+|(?:posesi[oó]n|nivel)[^.]{0,140}?certificado de escolaridad", s, I)
    if m:  # só conta se non se atopou xa un título
        pon("titulacion", "ESO" if "ecundaria" in m[0].lower() else "Certificado de escolaridade", m, s)
    m = re.search(r"celga\s*\(?(?:nivel\s*|n[ºo.]*\s*)?([1-5])|lingua galega\s*\(?(?:nivel\s*)?([1-5])\b", t, I)
    if m:
        nivel = m[1] or m[2]
        proba = re.search(r"(?:non (?:o )?(?:acredit|teñ|dispo|posú|presenten)|exent|exim)[^.]{0,220}(?:celga|galeg)|(?:celga|galeg)[^.]{0,220}(?:exent|exim|non (?:o )?acredit)", t, I)
        pon("galego", f"Celga {nivel}" + (" ou superar a proba de galego" if proba else ""), m, t)
    m = re.search(r"(?i:posesi[oó]n|dispo[ñn]\w+|contar|posu[ií]r|\bter\b|\btener\b|obter)[^.;]{0,60}?(?i:(?:carn[eé]t?|permiso)s? (?:de|do) condu\w+)(?:[^.;]{0,25}?\b([A-E]\d?(?:\s?\+\s?E)?)\b)?", s)
    if m:
        pon("carne", f"Carné de conducir {m[1]}" if m[1] else "Carné de conducir", m, s)
    m = re.search(rf"(?:antig[uü]idade|antig[uü]edad|servi[zc]os? efectivos?)[^.;]{{0,60}}?({NUM})\s*(?:\(\d+\)\s*)?(?:anos|años)", s, I)
    if m and numero(m[1]):
        pon("antiguidade", f"{numero(m[1])} {'ano' if numero(m[1]) == 1 else 'anos'} de antigüidade na administración que convoca", m, s)
    m = re.search(rf"experiencia (?:laboral |profesional |previa |m[ií]nima |acreditada )*(?:de |dun m[ií]nimo de )({NUM}) (anos?|años?|meses)", s, I)
    if m and numero(m[1]):
        pon("experiencia", f"{numero(m[1])} {m[2].replace('ñ', 'n')} de experiencia", m, s)
    # hai prazas ás que só pode optar un colectivo concreto: sen este aviso parecerían abertas a calquera
    m = re.search(r"\b(?:Ter|Tener) (?:recoñecida |reconocida )?(?:a |la )?condici[oó]n legal de pers\w+ con discapacidad", s)
    if m:
        pon("reserva", RESERVADA, m, s)
    m = re.search(r"delitos? (?:de natureza|de naturaleza|contra a liberdade|contra la libertad)[^.;]{0,30}sexua", t, I)
    if m:
        pon("delitos", "Certificado de delitos sexuais", m, t)
    return out


_CTX = r"(?:consist|contestar|responder|realiza|resoluci|resolver|desenvolver|exercicio|ejercicio)"
_PROBAS = {
    "test": rf"{_CTX}[^.]{{0,170}}?(?:tipo test|proba test|respostas? alternativas|respuestas alternativas)|proba (?:tipo )?test\b|(?:exame|examen) tipo test\. consist|exame de \d+ preguntas",
    "desenvolvemento": rf"{_CTX}[^.]{{0,120}}?(?:preguntas curtas|preguntas cortas|desenvolver por escrito|desarrollar por escrito|desenvolvemento (?:por escrito )?d\w+ (?:un|dous|tema)|(?:desenvolver|desarrollar|desenvolvemento|desarrollo)[^.]{{0,80}}?temas?\b)",
    "oral": r"consist[^.]{0,120}?(?:exposici[oó]n|defensa)[^.]{0,90}?(?:tema|prox?ecto|proyecto|oral|p[uú]blica)|proba oral|prueba oral",
    "practica": rf"{_CTX}[^.]{{0,170}}?(?:(?:suposto|supuesto|caso|exercicio|ejercicio)s? (?:\w+[- ])?pr[aá]ctic|proba (?:\w+[- ])?pr[aá]ctica|prueba pr[aá]ctica)",
    "fisica": r"probas? (?:de aptitude )?f[ií]sicas?\b|pruebas? (?:de aptitud )?f[ií]sicas?\b",
    "entrevista": r"(?:consist|realiza|fase|mediante)\w*[^.]{0,80}entrevista|entrevista (?:persoal|personal|curricular)",
    "psicotecnica": r"(?:proba|prueba|test)s? psicot[eé]cnic",
    "galego": r"traduci[oó]n[^.]{0,90}(?:gal+eg|castel)|redacci[oó]n en galego|(?:proba|exercicio)[^.]{0,60}coñecemento[^.]{0,30}(?:lingua|idioma) galeg|(?:proba|exame|exercicio) de (?:lingua )?galeg",
    "meritos": r"fase de concurso|valoraci[oó]n (?:de|dos|de los) m[eé]ritos|baremo de m[eé]ritos",
}


def _dato(t: str) -> str:
    """«50 preguntas · 2 h», se se di preto."""
    p = re.search(rf"(?<!cada )\b({NUM})\s*(?:\(\d+\)\s*)?(?:preguntas|cuesti[oó]ns|cuestiones)", t, I)
    d = re.search(rf"\b({NUM})\s*(?:\(\d+\)\s*)?(minutos|horas?)", t, I)
    out = []
    if p and (numero(p[1]) or 0) > 1:
        out.append(f"{numero(p[1])} preguntas")
    if d and numero(d[1]):
        out.append(f"{numero(d[1])} {'min' if d[2].lower().startswith('m') else 'h'}")
    return " · ".join(out)


def probas(t: str) -> list[dict]:
    # os temarios e os anexos falan de "probas" noutros sentidos: só conta o corpo das bases
    m = re.search(r"\b(?:ANEXO|Anexo) (?:I|1)\b[ .:–-]{1,4}(?:TEMARIO|Temario|PROGRAMA|Programa)", t)
    corpo = t[:m.start()] if m and m.start() > 6000 else t
    out = []
    for tipo, rx in _PROBAS.items():
        m = re.search(rx, corpo, I)
        if not m:
            continue
        if tipo == "oral" and re.search(r"galeg", corpo[max(0, m.start() - 450):m.end()], I):
            continue  # é a parte oral da proba de galego
        perto = corpo[m.start():m.end() + 330]
        corte = re.search(r"\b(?:segund[oa]|terceir[oa]|tercer|cuart[oa]) (?:exercicio|ejercicio|proba|prueba)\b", perto[40:], I)
        perto = perto[:40 + corte.start()] if corte else perto
        ini = max(corpo.rfind(". ", max(0, m.start() - 160), m.start()), 0) or m.start()
        out.append({"t": tipo, "v": _dato(corpo[ini:m.start()] + perto) if tipo in ("test", "practica", "desenvolvemento", "oral") else "", "e": False,
                    "p": m.start(), "c": _cita(corpo, m.start(), m.end())})
        antes = corpo[max(0, m.start() - 160):m.start()] + perto
        out[-1]["e"] = tipo not in ("meritos", "entrevista", "galego") and bool(re.search(r"(?<!non )(?<!no )eliminatori[oa]", antes, I))
    out.sort(key=lambda x: ({"galego": 1, "meritos": 2}.get(x["t"], 0), x["p"]))  # as de galego e os méritos, ao final
    return [{k: v for k, v in x.items() if k != "p"} for x in out]


def postos(t: str) -> list[dict]:
    """Os postos dun anuncio que os trae en lista («1. Unha praza de...») ou no cadro da RPT da Xunta."""
    out = []
    # cadro da RPT: DENOMINACIÓN en maiúsculas, código do posto, destino e motivo da cobertura
    filas = list(re.finditer(r"([A-ZÁÉÍÓÚÑÜ][A-ZÁÉÍÓÚÑÜ/ ,.-]{7,110}?) ?([A-Z]{2,3}\w?\d{12,}\w*) (.{4,90}?) (?=Substituci|Vacante|Exceso|Programa)", t))
    vistos = set()
    for i, m in enumerate(filas):
        if m[2] in vistos:  # os anexos adoitan repetir o cadro
            continue
        vistos.add(m[2])
        fila = t[m.end():filas[i + 1].start() if i + 1 < len(filas) else m.end() + 900].split("Total efectivos")[0]
        nome = re.sub(r"\s*-\s*especialidade\s+", ": ", _frase(m[1]), flags=I)
        p = {**_posto(1, nome, ""), "cat": categoria(nome), "l": m[3].strip()}
        partes = re.split(r"\((?:R\.I\.|M[ÉE]RITO)\)(?:\s*\(\*\))?", fila)
        tit = re.sub(r"\s+-\s+", "; ", partes[-1].strip(" -")) if len(partes) > 1 and i + 1 < len(filas) or "Total efectivos" in t[m.end():m.end() + 900] else ""
        out.append({**p, "t": tit[:200]} if tit else p)
    if out:
        return out
    corpo = t[:15000]
    filas = list(re.finditer(rf"(?:[–•]|\b\d{{1,2}}[.)])\s+({NUM})\s+(?:prazas?|postos?|plazas?)\s+(?:de|como)\s+(.{{3,110}}?)(?=,|\(|\.|;)", corpo, I))
    if len(filas) < 2:
        return []
    for i, m in enumerate(filas):
        frase = corpo[m.start():filas[i + 1].start() if i + 1 < len(filas) else m.end() + 330]
        frase = re.split(r"\.\s+O prazo|TERCEIRA|CUARTA", frase)[0]
        p = {**_posto(numero(m[1]) or 0, _frase(m[2]), frase), "cat": categoria(m[2])}
        out.append({**p, "r": True} if re.search(r"reservad\w+ (?:a|para) persoas", frase, I) else p)
    return out


_INSC = re.compile(rf"(?:prazo|plazo)(?P<pre>[^;]{{0,230}}?)\b(?P<n>{NUM})\s*(?:\(\s*[\wú]+\s*\)\s*)?d[ií]as\s*(?:\(\d+\)\s*)?(?P<t>h[aá]biles|natura(?:i|le)s)?(?P<pos>.{{0,330}})", I)


def prazo(t: str) -> dict:
    """{"n": "20 días hábiles", "en": "BOE" | "DOG" | "BOP" | ""}: canto dura o prazo de solicitudes e en que boletín empeza."""
    for m in _INSC.finditer(t):
        antes = t[max(0, m.start() - 450):m.start()] + m["pre"]
        if not re.search(r"solicitude?s|instancias|inscrici|presentaranse|tomar parte|participar", antes, I) \
                or re.search(r"emenda|subsan|correx|corrix|reclamac|alegaci|recurso|reposici|aprobad|nomea|nombra|admitid|excluíd|excluid", re.split(r"\.\s", antes)[-1][-110:], I):
            continue
        pos = re.split(r"\.\s+(?=[A-ZÁÉÍÓÚ])", m["pos"])[0]
        if re.search(r"aprobad|admitid|taboleiro|tablón|notificaci|finalizaci|emenda|subsan", pos[:140], I):
            continue
        b = re.search(r"(Bolet[ií]n Oficial (?:do|del) Estado|\bBOE\b)|(Diario Oficial de Galicia|\bDOGA?\b)|(Bolet[ií]n Oficial da Provincia|Bolet[ií]n Oficial de la Provincia|\bBOP\b)", pos, I)
        n = numero(m["n"])
        if n and 2 < n <= 90:
            return {"n": f"{n} días {(m['t'] or 'hábiles').lower().replace('naturales', 'naturais')}", "en": ("BOE" if b[1] else "DOG" if b[2] else "BOP") if b else ""}
    return {}


def validar(d: dict, texto: str) -> dict:
    """Do que devolve a IA só vale o que traia unha cita que exista de verdade nas bases."""
    chan = lambda s: re.sub(r"\W+", "", str(s or "")).lower()
    t, out = chan(limpar_bases(texto)), {"req": [], "pro": [], "ia": True}
    for clave, tipos in (("req", REQ_TIPOS), ("pro", PRO_TIPOS)):
        for x in d.get(clave) if isinstance(d.get(clave), list) else []:
            if not isinstance(x, dict) or x.get("tipo") not in tipos or len(chan(x.get("cita"))) < 12 or chan(x["cita"]) not in t:
                continue
            valor = str(x.get("valor") or "").strip()[:140]
            if x["tipo"] == "reserva":
                valor = RESERVADA
            if clave == "req" and valor:
                out["req"].append({"t": x["tipo"], "v": valor, "c": str(x["cita"]).strip()[:330]})
            elif clave == "pro":
                out["pro"].append({"t": x["tipo"], "v": valor[:80], "e": x.get("eliminatoria") is True, "c": str(x["cita"]).strip()[:330]})
    return out


def extraer(texto: str) -> dict:
    t = limpar_bases(texto)
    return {"req": requisitos(t), "pro": probas(t), "postos": postos(t), "prazo": prazo(t), "ia": False}
