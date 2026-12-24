"""Datos lexibles para a páxina, sacados do título e do extracto oficiais (sen IA).

Os títulos oficiais din pouco ("...referente a la convocatoria para proveer una plaza"), así que aquí
se busca o posto concreto, a entidade, a zona, a quenda e unha data límite estimada.
Se a IA xa analizou o anuncio, o seu titular ten preferencia.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

I = re.IGNORECASE
UNIDADES = {p: n for n, ps in {
    1: "un una uno unha dun dunha", 2: "dos dous dúas", 3: "tres", 4: "cuatro catro", 5: "cinco", 6: "seis",
    7: "siete sete", 8: "ocho oito", 9: "nueve nove", 10: "diez dez", 11: "once", 12: "doce", 13: "trece",
    14: "catorce", 15: "quince", 16: "dieciséis dezaseis", 17: "diecisiete dezasete", 18: "dieciocho dezaoito",
    19: "diecinueve dezanove", 20: "veinte vinte", 21: "veintiuna veintiún", 22: "veintidós", 23: "veintitrés",
    24: "veinticuatro", 25: "veinticinco", 26: "veintiséis", 27: "veintisiete", 28: "veintiocho", 29: "veintinueve",
    30: "treinta trinta", 40: "cuarenta corenta", 50: "cincuenta", 60: "sesenta", 70: "setenta",
    80: "ochenta oitenta", 90: "noventa", 100: "cien cen"}.items() for p in ps.split()}
_PAL = "|".join(sorted(UNIDADES, key=len, reverse=True))
NUM = rf"(?:\d{{1,4}}|(?:{_PAL})(?:\s+[ye]\s+(?:{_PAL}))?)"
PROVINCIAS_GAL = r"\((?:A |La )?Coruña\)|\(Lugo\)|\(Ourense\)|\(Orense\)|\(Pontevedra\)"
PRESENTARSE = ("Convocatoria / bases", "Bolsa de emprego")


def numero(s: str) -> int | None:
    s = s.lower().strip()
    if s.isdigit():
        return int(s)
    partes = [UNIDADES.get(p) for p in re.split(r"\s+[ye]\s+", s)]
    return sum(partes) if partes and all(partes) else None


def _maiuscula(s: str) -> str:
    return s[:1].upper() + s[1:]


def _frase(s: str) -> str:
    """MAIÚSCULAS -> frase normal; recorta espazos e puntuación final."""
    s = re.sub(r"\s+", " ", s).strip(" .,;:-")
    letras = [c for c in s if c.isalpha()]
    if letras and sum(c.isupper() for c in letras) > 0.7 * len(letras):
        s = s.lower()
    return _maiuscula(s)


def _nome(s: str) -> str:
    """Nomes propios en maiúsculas -> Nome Propio."""
    if s.isupper():
        s = re.sub(r"\b(De|Da|Do|Das|Dos|E|Y|Del|La|En)\b", lambda m: m[0].lower(), s.title())
    m = re.fullmatch(r"(.+), (A|O|As|Os)", s)
    return _maiuscula(f"{m[2]} {m[1]}" if m else s)


def _postos_boe(texto: str) -> list[tuple[int, str, bool]]:
    """[(prazas, posto, reservada_discapacidade)] do formato fixo dos anuncios municipais do BOE."""
    m = re.search(r"para proveer[^:.]{0,60}:\s*(.+?)(?:Se ha publicado|Dichas bases|El plazo de|Los sucesivos|$)", texto, re.S)
    if not m:
        return []
    out = []
    for frase in re.split(r"\.\s+(?=[A-ZÁÉÍÓÚ])", m[1]):
        x = re.match(rf"\s*({NUM})\s+(?:plazas?|puestos?)\s+(?:de\s+)?(.+?)"
                     r"(?=,\s+(?:pertenec|por el|en turno|de la|mediante|encuadrad)|\s+de la plantilla|\.|$)", frase, I | re.S)
        if x and numero(x[1]):
            out.append((numero(x[1]), _frase(x[2]), bool(re.search(r"discapacid|diversidad", frase, I))))
    return out


def _entidade(a: dict) -> str:
    t, org, txt = a["titulo"], a.get("organismo") or "", a.get("extracto") or ""
    if a["boletin"] == "BOE":
        if org.startswith("ADMINISTRACIÓN LOCAL"):
            m = re.search(r"\d{4}, (?:del|de la|de los|de las|de) (.+?), (?:referente|por l[ao] que|sobre|de )", t)
            return _maiuscula(m[1]) if m else "Administración local"
        if org.startswith("UNIVERSIDADES"):
            m = re.search(r"(Universi\w+[^,]*?)(?:,| y el Servicio)", t)
            return m[1] if m else "Universidade"
        return _nome(org.split(" · ")[0])
    if a["boletin"] == "BOP Ourense" and not org:
        i = txt.upper().find(t[:25].upper())
        m = re.search(r"(?:LOCAIS|PROVINCIAL|XUSTIZA|AUTONÓMICA|ESTADO)\s+(.{4,70}?)\s*$", txt[:i]) if i > 0 else None
        if m and "DEPUTACI" in m[1].upper():
            return "Deputación Provincial de Ourense"
        return _nome(m[1]) if m else "Provincia de Ourense"
    if a["boletin"].startswith("BOP") and org:
        org = _nome(org.split(" · ")[0])
        if a["boletin"] == "BOP Lugo" and org.startswith("Servizo"):
            return "Deputación Provincial de Lugo"
        return org if re.match(r"(Conce|Deput|Mancom|Consor|Centro|Univ|Conse|Xunta|Entid|Patro|Fund)", org) else f"Concello de {org}" \
            if not re.match(r"(A|O|As|Os) ", org) else re.sub(r"^(A|O|As|Os) ", lambda m: {"A": "Concello da ", "O": "Concello do ",
                                                              "As": "Concello das ", "Os": "Concello dos "}[m[1]], org)
    return org or a["ambito"]


def _titular(a: dict, postos: list) -> str:
    t = re.sub(r"\s*\(P[ÁA]X?G?\..*?\)\s*$", "", a["titulo"], flags=I)
    if postos:
        nomes = list(dict.fromkeys(p[1] for p in postos))
        return nomes[0] + (f" e {nomes[1][:1].lower() + nomes[1][1:]}" if len(nomes) == 2 else
                           f" e {len(nomes) - 1} postos máis" if len(nomes) > 2 else "")
    if a["boletin"] == "BOE":
        if (a.get("organismo") or "").startswith("ADMINISTRACIÓN LOCAL") and "convocatoria para proveer" in t:
            return "Varias prazas municipais" if "varias" in t else "Unha praza municipal"
        corpo = (a.get("organismo") or "").partition(" · ")[2]
        fixos = {"Cuerpos docentes universitarios": "Profesorado universitario",
                 "Procedimientos de libre designación": "Postos de libre designación"}
        if corpo in fixos:
            return fixos[corpo]
        if re.match(r"(Cuerpo|Escala|Personal estatutario)", corpo):
            return corpo
    if a.get("tipo") in PRESENTARSE:
        m = re.search(rf"(?:prazas?|plazas?|postos?)\s+(?:vacantes?\s+)?(?:de|como)\s+(?:persoal laboral,?\s+(?:fixo,?\s+)?de\s+)?([^,.;(]{{4,80}}?)"
                      r"(?=\s+(?:por|polo|pola|mediante|como|dentro|da escala|de administraci[oó]n [xg]eral|persoal|en r[eé]xime|baixo|con destino|para|do concello|vacante)\b|[,.;(]|$)", t, I) \
            or re.search(r"selecci[oó]n d(?:e|un|unha|un/ha)\s+(?:\d+\s+)?([^,.;(]{4,80}?)(?=\s+(?:por|como|mediante|para)\b|[,.;(]|$)", t, I)
        if m and not re.match(r"(persoal|personal|trabal|cuerpos|corpos|funcionari|acceso)", m[1], I):
            return _frase(m[1])
    s = re.sub(r"^(?:RESOLUCI[ÓO]N|ORDE|ORDEN|ANUNCIO|ACORDO|ACUERDO|CORRECCI[ÓO]N DE ERROS)\b.{0,260}?(?:pol[ao] que|por l[ao] que)\s+(?:se\s+(?:lle\s+)?)?",
               "", t, count=1, flags=I)
    return _frase(s if len(s) > 15 else t)


def _quenda(a: dict) -> str:
    # a páxina do BOP de Lugo trae varios anuncios xuntos: aí só vale o título
    t = a["titulo"] if a["boletin"] == "BOP Lugo" else f"{a['titulo']} {a.get('extracto') or ''}"
    interna = re.search(r"promoci[oó]n interna", t, I)
    libre = re.search(r"(?:turno|quenda|acceso|sistema xeral de acceso|oposici[oó]n) libre", t, I)
    return "mixta" if interna and libre else "interna" if interna else "libre" if libre else ""


def _zona(a: dict) -> str:
    if a["ambito"] != "Estatal":
        return "galicia"
    t, org = a["titulo"], a.get("organismo") or ""
    if re.search(PROVINCIAS_GAL, t) or re.search(r"\bGalicia\b|Santiago de Compostela|Universidade? (?:de|da) (?:Vigo|A Coruña)", f"{t} {org}", I):
        return "galicia"
    return "resto" if re.match(r"ADMINISTRACIÓN LOCAL|UNIVERSIDADES|COMUNIDAD", org) else "estatal"


def _pascua(ano: int) -> date:
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    j, k = c // 4, c % 4
    m = (a + 11 * h) // 319
    r = (2 * e + 2 * j - k - h + m + 32) % 7
    n = (h - m + r + 90) // 25
    return date(ano, n, (h - m + r + n + 19) % 32)


def _festivo(d: date) -> bool:
    return (d.month, d.day) in {(1, 1), (1, 6), (5, 1), (8, 15), (10, 12), (11, 1), (12, 6), (12, 8), (12, 25)} \
        or d == _pascua(d.year) - timedelta(days=2)


def data_limite(publicado: str, prazo: str) -> str:
    """Data límite estimada. Só desconta festivos estatais: ante a dúbida queda antes, nunca despois."""
    m = re.search(rf"({NUM})\s*(?:\(\d+\)\s*)?d[ií]as\s*(naturai?s|naturales)?", prazo or "", I)
    n = numero(m[1]) if m else None
    if not n:
        return ""
    d = date.fromisoformat(publicado)
    if m[2]:
        return (d + timedelta(days=n)).isoformat()
    while n:
        d += timedelta(days=1)
        if d.weekday() < 5 and not _festivo(d):
            n -= 1
    return d.isoformat()


def preparar(a: dict) -> dict:
    """Engade ao anuncio os campos que usa a páxina (non modifica a base de datos)."""
    a = dict(a)
    txt = a.get("extracto") or ""
    postos = _postos_boe(txt) if a["boletin"] == "BOE" else []
    if postos and not a.get("titular"):
        a["prazas"] = str(sum(p[0] for p in postos))
        reservadas = sum(p[0] for p in postos if p[2])
        if reservadas:
            a["prazas_disc"], a["discapacidade"] = str(reservadas), 1
    elif not a.get("titular"):
        # "corenta e dúas (42) prazas", "once (11) prazas... e tres (3)": manda a cifra entre parénteses
        m = re.search(r"\((\d{1,4})\)\s+(?:prazas|plazas)", a["titulo"], I) \
            or re.search(rf"\b({NUM})\s+(?:prazas?|plazas?|postos?|puestos?)\b", a["titulo"], I)
        n = numero(m[1]) if m else None
        if n and not 1990 < n < 2100:
            a["prazas"] = str(n)
        elif a["boletin"] == "BOP Lugo" or re.fullmatch(r"(19|20)\d\d", a.get("prazas") or ""):
            a["prazas"] = ""  # era un ano ou unha cifra doutro anuncio da mesma páxina
    if (a.get("prazas_disc") or "").isdigit() and int(a["prazas_disc"]) > max(200, int(a["prazas"]) if (a["prazas"] or "").isdigit() else 0):
        a["prazas_disc"] = "Si (ver bases)"
    a["titular_ia"] = bool(a.get("titular"))
    a["titular"] = a.get("titular") or _titular(a, postos)
    a["entidade"] = _entidade(a)
    a["zona"] = _zona(a)
    a["quenda"] = a.get("quenda") or _quenda(a)
    a["cambio"] = bool(re.search(r"nulidade|modific|corrix|corrig|correcci[oó]n|ampl[ií]a|resolve|resuelve|desert|desist|renuncia|baremaci|proposta de (?:contrataci|nomea)",
                                 a["titulo"], I))
    # Nos BOP o prazo adoita contar desde un anuncio posterior no BOE: só se estima se consta que conta desde este.
    desde = a.get("conta_desde") or ("esta publicación" if a["boletin"] == "BOE" else "")
    abre = a.get("tipo") in PRESENTARSE + ("Concurso de traslados / provisión",) and not a["cambio"]
    a["ata"] = data_limite(a["data"], a["prazo"]) if abre and desde == "esta publicación" else ""
    a["conta_desde"] = desde
    return a
