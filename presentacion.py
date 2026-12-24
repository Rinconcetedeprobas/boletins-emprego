"""Datos lexibles para a páxina, sacados do título e do extracto oficiais (sen IA).

Os títulos oficiais din pouco ("...referente a la convocatoria para proveer una plaza"), así que aquí
se busca o posto concreto, a entidade, a zona, a quenda e unha data límite estimada.
Se a IA xa analizou o anuncio, o seu titular ten preferencia.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta

from clasificar import CAT_REGRAS
from territorio import lugares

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


def categoria(posto: str) -> str:
    posto = re.sub(r"/\w{1,4}\b", "", posto)  # "Técnico/a de obras" -> "Técnico de obras"
    for c, rx in (("Educación e docencia", r"^(profesor|mestr|maestr)"),
                  ("Informática e telecomunicacións", r"tecnolox[ií]as da informaci"),
                  ("Servizos sociais", r"^t[eé]cnico socia|^t[eé]cnico socio"), ("Sanidade", r"laboratorio|recepcionista de mostras"),
                  ("Oficios, mantemento e limpeza", r"cafeter[ií]a|montaxe|xardineir|el[eé]ctric|vixiante|preimpresi|control e vixilancia"),
                  ("Administración xeral", r"relaci[oó]ns laborais|relaciones laborales"),
                  ("Medio ambiente, agro e mar", r"medio ambiente|medioambient|^(?!operari|pe[oó]n).*residuos|ciclo del? agua|agua potable|auga potable"),
                  ("Servizos sociais", r"cuidador|coidador|[gx]erocultor|auxiliar de hogar|acci[oó]n social"),
                  ("Educación e docencia", r"(escuelas?|escolas?) infant"),
                  ("Oficios, mantemento e limpeza", r"capataz|oficios|(encargad|ayudante|axudante)\w* (general|xeral|de (obras|servi))|electricidad|automoci|servi[cz]\w+ m[uú]ltiples"),
                  ("Cultura, deporte e turismo", r"tur[ií]stic"), ("Economía, facenda e xurídico", r"catastro|econ[oó]mic"), ("Administración xeral", r"t[eé]cnic\w* de personal|auxiliar de informaci"),
                  ("Enxeñaría, arquitectura e técnicos", r"riesgos laborales|riscos laborais|t[eé]cnic\w* de obras")):
        if re.search(rx, posto, I):
            return c
    return next((c for c, rx in CAT_REGRAS if rx.search(posto)), "")


def _sistema(t: str) -> str:
    for nome, rx in (("Concurso-oposición", r"concur\s?so[- –]+oposi"), ("Libre designación", r"libre designaci"),
                     ("Oposición", r"(?:sistema|proceso|turno)\s+(?:selectivo\s+)?(?:de|por)\s+oposici|oposici[oó]n libre|mediante (?:a |la )?oposici"),
                     ("Concurso", r"concurso")):
        if re.search(rx, t, I):
            return nome
    return ""


def _vinculo(t: str) -> str:
    if re.search(r"funcionari\S* interin|laboral temporal|persoal temporal|personal temporal|interinidade", t, I):
        return "Temporal"
    if re.search(r"persoal laboral|personal laboral", t, I):
        return "Laboral fixo" if re.search(r"laboral(?:\s+\S+)?\s+fi[xj]", t, I) else "Laboral"
    return "Funcionario" if re.search(r"escala de administraci|funcionari\S* de carreira|funcionari\S* de carrera|subescala", t, I) else ""


def _estudos(t: str) -> str:
    """Grupo de titulación. Se non se di, dedúcese da subescala, que por lei ten un grupo fixo."""
    m = re.search(r"\b(?:sub)?grupo\s+(?:de\s+clasificaci[oó]n\s+)?(?:profesional\s+)?[“\"«]?(A1|A2|B|C1|C2|E|AP)\b", t, I)
    if m:
        return m[1].upper().replace("AP", "E")
    m = re.search(r", (A1|A2|C1|C2) \(", t)
    if m:
        return m[1]
    for g, rx in (("A1", r"subescala t[eé]cnica y clase superior|administraci[oó]n general, subescala t[eé]cnica\b"),
                  ("A2", r"subescala t[eé]cnica y clase media|subescala (?:de )?gesti[oó]n"),
                  ("C1", r"subescala administrativa(?!/)|subescala t[eé]cnica y clase auxiliar"),
                  ("C2", r"subescala auxiliar"), ("E", r"subescala subalterna")):
        if re.search(rx, t, I):
            return g
    return ""


def _quenda(t: str) -> str:
    interna = re.search(r"promoci[oó]n interna", t, I)
    libre = re.search(r"(?:turno|quenda|acceso|sistema xeral de acceso|oposici[oó]n) libre", t, I)
    if not interna and not libre and re.search(r"(?:turno|quenda|sistema) de mo[vb]ili[dt]ad", t, I):
        return "mobilidade"
    return "mixta" if interna and libre else "interna" if interna else "libre" if libre else ""


def _posto(n: int, p: str, t: str, cat: str = "") -> dict:
    return {"n": n, "p": p, "cat": cat, "q": _quenda(t), "s": _sistema(t), "v": _vinculo(t), "gr": _estudos(t)}


def _postos_boe(texto: str) -> list[dict]:
    """Un elemento por posto, do formato fixo dos anuncios municipais do BOE."""
    m = re.search(r"para proveer([^:.]{0,60}):\s*(.+?)(?:Se ha publicado|Dichas bases|El plazo de|Los sucesivos|$)", texto, re.S)
    if not m:
        return []
    out: list[dict] = []
    for frase in re.split(r"\.\s+(?=[A-ZÁÉÍÓÚ])", m[2]):
        x = re.match(rf"\s*({NUM})\s+(?:plazas?|puestos?)\s+(?:de\s+)?(.+?)"
                     r"(?=,\s+(?:pertenec|por el|en turno|de la|mediante|encuadrad)|\s+de la plantilla|\.|$)", frase, I | re.S)
        if not (x and numero(x[1])):
            continue
        novo = _posto(numero(x[1]), _frase(x[2]), f"{m[1]} {frase}")
        novo["cat"] = categoria(novo["p"])
        igual = next((o for o in out if {**o, "n": 0} == {**novo, "n": 0}), None)
        if igual:
            igual["n"] += novo["n"]
        else:
            out.append(novo)
    return out


def _postos_ia(a: dict) -> list[dict]:
    try:
        xs = json.loads(a.get("postos") or "[]")
    except ValueError:
        return []
    return [{"n": int(x["prazas"]) if x["prazas"].isdigit() else 0, "p": x["posto"], "cat": x["categoria"], "q": x["quenda"],
             "s": x["sistema"], "v": x["vinculo"], "gr": x["grupo"]} for x in xs]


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
        if not m:  # o propio texto adoita dicir de que concello é
            c = re.search(r"Concello (?:de|do|da|dos|das) [A-ZÁÉÍÓÚ]\w+(?: (?:de |do |da )?[A-ZÁÉÍÓÚ]\w+)*", txt)
            return c[0] if c else "Provincia de Ourense"
        return _nome(m[1])
    if a["boletin"].startswith("BOP") and org:
        org = _nome(org.split(" · ")[0])
        if a["boletin"] == "BOP Lugo" and org.startswith("Servizo"):
            return "Deputación Provincial de Lugo"
        return org if re.match(r"(Conce|Deput|Mancom|Consor|Centro|Univ|Conse|Xunta|Entid|Patro|Fund)", org) else f"Concello de {org}" \
            if not re.match(r"(A|O|As|Os) ", org) else re.sub(r"^(A|O|As|Os) ", lambda m: {"A": "Concello da ", "O": "Concello do ",
                                                              "As": "Concello das ", "Os": "Concello dos "}[m[1]], org)
    return org or a["ambito"]


# títulos que din o posto sen usar a palabra "prazas de"
_XERAIS = [(re.compile(rx, I), antes) for rx, antes in (
    (r"reservad[oa]s? á escala de (.+?)(?= dependentes|,|\.|$)", ""),
    (r"ingreso na categoría .{0,90}?Xunta de Galicia, ([^,.]{4,80})", ""),
    (r"persoal (?:funcionario|laboral)[^,]{0,30}, ([^,]{4,60}), (?:escala|grupo|subgrupo)", ""),
    (r"bolsas? de (?:emprego|traballo) (?:en prazas )?(?:de|para) (?!a cobertura|a contrat|persoal)(.+?)(?= mediante| por |,|\.|$)", "Bolsa de "),
    (r"concurso público para a contratación de ([^.,;]{5,60})", ""),
    (r"proceso selectivo de (?!acceso|promoci|persoal|estabiliz)(?:\d+ )?([^,.;]{4,60}?)(?=[,.;]|$)", ""),
    (r"(?:ingreso|acceso)\b.{0,120}? (?:en|a) la ((?:Escala|Carrera) [^.;]{4,90})", ""))]


def _xeral(titulo: str) -> str:
    for rx, antes in _XERAIS:
        m = rx.search(titulo)
        if m:
            return antes + (_frase(m[1]).lower() if antes else _frase(m[1]))
    return ""


def _web(a: dict, txt: str) -> str:
    try:
        fonte = json.loads(a.get("detalle") or "{}").get("fonte")
    except ValueError:
        fonte = ""
    if fonte:
        return fonte
    m = re.search(r"https?://[^\s)»\"<>]+", txt) if a["boletin"] == "DOG" and len(txt) < 4000 else None
    return m[0].rstrip(".,;") if m else ""


def _titular(a: dict, postos: list) -> str:
    t = re.sub(r"\s*\(P[ÁA]X?G?\..*?\)\s*$", "", a["titulo"], flags=I)
    if postos:
        nomes = list(dict.fromkeys(p["p"] for p in postos))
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
        x = _xeral(t)
        if x:
            area = re.search(r"áreas? de coñecemento de ([^.]{4,160})\.", a.get("extracto") or "")
            return f"{x} ({area[1]})" if area and "profesorado" in x else x
        m = re.search(rf"(?:prazas?|plazas?|postos?)\s+(?:vacantes?\s+)?(?:de|como)\s+(?:persoal laboral,?\s+(?:fixo,?\s+)?de\s+)?([^,.;(]{{4,80}}?)"
                      r"(?=\s+(?:por|polo|pola|mediante|como|dentro|da escala|de administraci[oó]n [xg]eral|persoal|en r[eé]xime|baixo|con destino|para|do concello|vacante)\b|[,.;(]|$)", t, I) \
            or re.search(r"selecci[oó]n d(?:e|un|unha|un/ha)\s+(?:\d+\s+)?([^,.;(]{4,80}?)(?=\s+(?:por|como|mediante|para)\b|[,.;(]|$)", t, I)
        if m and not re.match(r"(persoal|personal|trabal|cuerpos|corpos|funcionari|acceso)", m[1], I):
            return _concreta(_frase(m[1]), t)
    s = re.sub(r"^(?:RESOLUCI[ÓO]N|ORDE|ORDEN|ANUNCIO|ACORDO|ACUERDO|CORRECCI[ÓO]N DE ERROS)\b.{0,260}?(?:pol[ao] que|por l[ao] que)\s+(?:se\s+(?:lle\s+)?)?",
               "", t, count=1, flags=I)
    return _frase(s if len(s) > 15 else t)


_TRAMITES = [(re.compile(rx, I), nome) for rx, nome in (
    (r"nulidade", "Anúlase o proceso"), (r"proposta de contrataci", "Persoas propostas"), (r"empraza|contencios", "Aviso xudicial"), (r"desist|sen efecto|sin efecto", "Queda sen efecto"),
    (r"correcci[oó]n|corrix|corrig|rectific", "Corrección de erros"), (r"aprazamento|aplazamiento", "Cambia a data do exame"),
    (r"reduce\w* (?:\w+ )?prazos", "Redúcense os prazos"), (r"ampl[ií]a\w* o prazo|ampl[ií]a\w* el plazo", "Amplíase o prazo"),
    (r"acreditaci[oó]n dos m[eé]ritos", "Como acreditar os méritos"), (r"mobilidade interna", "Mobilidade interna"),
    (r"curso (?:b[aá]sico )?selectivo", "Curso para quen xa aprobou"), (r"baremaci|puntuaci", "Puntuación dos méritos"),
    (r"admitid|excl[uú][ií]d", "Lista de admitidos"), (r"tribunal", "Tribunal"), (r"data d\w+ (?:exame|proba|exercicio)|fecha .{0,40}ejercicio|calendario d", "Data do exame"),
    (r"aprobad|superad|persoas seleccionadas", "Persoas aprobadas"), (r"desert", "Queda deserta"), (r"modific", "Cambian as bases"),
    (r"resolve|resuelve|adxudica|adjudica", "Resolución"), (r"nomea|nombra", "Nomeamento"))]
_OFICIO = re.compile(rf"(?:(?:prazas?|plazas?|postos?|puestos?|categor[ií]as?|escala|corpo|cuerpo|bolsa|proceso selectivo|selecci[oó]n)\s+(?:de emprego\s+)?(?:de|do|da|del|de la|dun|dunha)\s+(?:{NUM}\s+(?:prazas? de )?)?)"
                     r"(?!persoal|personal|traballo|trabajo|carreira|acceso|emprego|estabil|promoci|concurs|diversas|varias|m[eé]rit|libre|convocat)([^,.;:()]{4,70}?)"
                     r"(?=\s+(?:por|polo|pola|mediante|dentro|da escala|en r[eé]xime|baixo|con destino|para|do concello|del ayuntamiento|vacante|convocad|correspond|incluíd|desta|da área|como|no |na |en )|[,.;:()]|$)", I)


def _cambio(titulo: str) -> bool:
    return bool(re.search(r"nulidade|rectific|modific|corrix|corrig|correcci[oó]n|ampl[ií]a|resolve|resuelve|desert|desist|renuncia|empraza|contencios|baremaci|proposta de (?:contrataci|nomea)|"
                                 r"aprazamento|aplazamiento|reduce\w* (?:\w+ )?prazos|reducen os prazos|acreditaci[oó]n dos m[eé]ritos|mobilidade interna|sen efecto|sin efecto|"
                                 r"curso b[aá]sico selectivo|curso selectivo|suspen|calendario d|data d\w+ (?:exame|proba|exercicio)|proposta de resoluci|persoas seleccionadas",
                          titulo, I))


def _tramite(titulo: str) -> tuple[str, str]:
    """(que pasou, de que posto) para os anuncios que non son para presentarse."""
    nome = next((n for rx, n in _TRAMITES if rx.search(titulo)), "")
    if not nome:
        return "", ""
    m = re.search(r"profesor/a de [^,.;]{3,60}", titulo, I) or _OFICIO.search(titulo)
    return nome, _frase(m[1] if m.re is _OFICIO else m[0]) if m else ""


def _concreta(nome: str, t: str) -> str:
    """«Técnico» ou «Oficial» sós non din nada: súmalles o que vén despois no título."""
    if not re.fullmatch(r"(t[eé]cnic\w+|oficia\w+|auxiliar\w*|pe[oó]n\w*|operari\w+|especialista)(/\w+)?", nome, I):
        return nome
    m = re.search(re.escape(nome) + r"(?:/\w+)?\s+(como \w[^,.;(]{2,40}|da escala de [^,.;(]{4,50}?)(?=\s+(?:en|por|polo|mediante)\b|[,.;(]|$)", t, I)
    if not m:
        return nome
    return f"{nome} {m[1]}" if m[1].startswith("como") else f"{nome} ({re.sub(r'^da escala de ', '', m[1])[0].lower() + re.sub(r'^da escala de ', '', m[1])[1:]})"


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


PROBAS = {"test": "Test", "desenvolvemento": "Escrito", "practica": "Práctico", "fisica": "Probas físicas", "oral": "Oral",
          "entrevista": "Entrevista", "psicotecnica": "Psicotécnico", "galego": "Proba de galego", "meritos": "Méritos"}
REQUISITOS = {"carne": "Carné de conducir", "experiencia": "Experiencia", "antiguidade": "Xa ser persoal",
              "delitos": "Certificado de delitos sexuais", "reserva": "Praza reservada"}


def _bases(a: dict, postos: list[dict]) -> None:
    """Requisitos e probas (ver bases.py) e as súas claves para filtrar: rk e pk."""
    try:
        d = json.loads(a.get("detalle") or "{}")
    except ValueError:
        d = {}
    a["req"], a["pro"] = d.get("req") or [], d.get("pro") or []
    if any(p.get("t") for p in postos):  # cada posto xa leva o seu título
        a["req"] = [r for r in a["req"] if r["t"] != "titulacion"]
    # unhas bases para varias prazas distintas mesturan condicións: vense na ficha, pero non se etiquetan
    a["multi"] = bool(a["req"] or a["pro"]) and (len(postos) > 1 or bool(re.search(r"varios procesos|diversas prazas|varias prazas", a["titulo"], I)))
    if a["multi"]:
        a["rk"] = a["pk"] = []
        return
    # nos procesos con quenda libre a antigüidade só se lle pide á promoción interna
    if "antiguidade" in {r["t"] for r in a["req"]} and (len(postos) > 1 or postos[0]["q"] in ("libre", "mixta")):
        a["req"] = [{**r, "v": r["v"] + " (só promoción interna)", "t": "interna"} if r["t"] == "antiguidade" else r for r in a["req"]]
    req = {r["t"]: r for r in a["req"]}
    a["rk"] = [REQUISITOS[t] for t in REQUISITOS if t in req]
    m = re.search(r"celga\s*(\d)", req.get("galego", {}).get("v", ""), I)
    if m:
        a["rk"].insert(0, f"Celga {m[1]}")
    tipos = [p["t"] for p in a["pro"]]
    a["pk"] = ["Só méritos"] if tipos == ["meritos"] else [PROBAS[t] for t in dict.fromkeys(tipos) if t != "meritos"]
    if len(postos) == 1:
        p, tit = postos[0], req.get("titulacion", {}).get("v", "")
        if not p["gr"]:
            p["gr"] = "C2" if re.search(r"\bESO\b|secundaria|graduado escolar", tit, I) else "C1" if re.search(r"bach|t[eé]cnico(?!\S* superior)", tit, I) \
                else "B" if re.search(r"t[eé]cnico\S* superior", tit, I) else ""
        if not p["q"] and "antiguidade" in req:
            p["q"] = "interna"


def preparar(a: dict) -> dict:
    """Engade ao anuncio os campos que usa a páxina (non modifica a base de datos)."""
    a = dict(a)
    txt = a.get("extracto") or ""
    postos = _postos_boe(txt) if a["boletin"] == "BOE" else []
    en_lista = not postos
    if en_lista:
        try:
            postos = (json.loads(a.get("detalle") or "{}")).get("postos") or []
        except ValueError:
            pass
        for p in postos:  # o que se di no título vale para todos
            p["q"], p["s"], p["v"] = p["q"] or _quenda(a["titulo"]), p["s"] or _sistema(a["titulo"]), p["v"] or _vinculo(a["titulo"])
    en_lista = en_lista and bool(postos)
    if postos and not a.get("titular"):
        a["prazas"] = str(sum(p["n"] for p in postos))
    elif not a.get("titular"):
        # "corenta e dúas (42) prazas", "once (11) prazas... e tres (3)": manda a cifra entre parénteses
        m = re.search(r"\((\d{1,4})\)\s+(?:prazas|plazas)", a["titulo"], I) \
            or re.search(rf"\b({NUM})\s+(?:prazas?|plazas?|postos?|puestos?)\b", a["titulo"], I)
        n = numero(m[1]) if m else None
        if n and not 1990 < n < 2100:
            a["prazas"] = str(n)
        elif a["boletin"] == "BOP Lugo" or re.fullmatch(r"(19|20)\d\d", a.get("prazas") or ""):
            a["prazas"] = ""  # era un ano ou unha cifra doutro anuncio da mesma páxina
    a["titular_ia"] = bool(a.get("titular"))
    a["titular"] = a.get("titular") or _titular(a, [] if en_lista and _xeral(a["titulo"]) else postos)
    a["entidade"] = _entidade(a)
    # o BOE anuncia as rectificacións das bases co mesmo título ca unha convocatoria
    corrixe = a["boletin"] == "BOE" and not a.get("prazo") and re.search(r"rectificaci[oó]n de (?:dichas |las )?bases", a.get("extracto") or "", I)
    a["cambio"] = _cambio(a["titulo"]) or bool(corrixe)
    if not a["titular_ia"] and (a["cambio"] or a.get("tipo") not in PRESENTARSE + ("Oferta de emprego público (OEP)", "Concurso de traslados / provisión")):
        que, oficio = _tramite(a["titulo"])
        if not que:
            a["titular"] = a["titular"][:1].upper() + a["titular"][1:]
        else:
            a["titular"], a["oficio"] = f"{que}: {oficio[:1].lower() + oficio[1:]}" if oficio else que, oficio
    a["zona"] = _zona(a)
    if a.get("tipo") == "Concurso de traslados / provisión" and not a["cambio"] and not a["titular_ia"] and len(a["titular"]) > 60:
        m = _OFICIO.search(a["titulo"])
        a["titular"] = _frase(m[1]) if m and not re.match(r"(libre|m[eé]rit|servi)", m[1], I) else \
            "Posto de libre designación" if re.search("libre designaci", a["titulo"], I) else "Posto en comisión de servizos" if re.search("comisi[oó]n de servi", a["titulo"], I) else a["titular"]
    # o que non axuda a saber de que posto se trata
    a["titular"] = re.sub(r"(?i),? (?:e (?:a )?(?:elaboraci[oó]n|formaci[oó]n|creaci[oó]n|constituci[oó]n) d\w+ bolsa|como persoal la\w+ral|(?:de|con car[aá]cter de) persona?l laboral|persoal laboral fixo).*$", "", a["titular"])
    if not postos:
        postos = _postos_ia(a)
    if not postos:
        # a páxina do BOP de Lugo trae varios anuncios xuntos: aí só vale o título
        corpo = a["titulo"] if a["boletin"] == "BOP Lugo" else f"{a['titulo']} {txt}"
        p = _posto(int(a["prazas"]) if (a["prazas"] or "").isdigit() else 0, a["titular"], corpo)
        p["q"], p["gr"] = a.get("quenda") or p["q"], a.get("grupo") or p["gr"]
        if a.get("tipo") not in PRESENTARSE:
            p["s"] = p["v"] = ""  # nas listas e ofertas estes datos adoitan ser doutros procesos
        postos = [p]
    _bases(a, postos)
    # onde seguir lendo cando o anuncio só remite a outra web
    a["web"] = _web(a, txt)
    m = re.search(r"con destino (?:en |na |no |nas |nos )(?:a |o )?([^.;(]{5,170}?)(?=[.;(]|, (?:mediante|polo|pola|por)|$)", txt, I)
    a["destino"] = _maiuscula(m[1]) if m and a["boletin"] == "DOG" and len(postos) == 1 else ""
    for p in postos:
        p["cat"] = categoria(p["p"]) or p["cat"] or (a.get("categoria") if len(postos) == 1 else "") or "Outros"
    a["postos"] = postos
    a["quenda"] = postos[0]["q"] if len({p["q"] for p in postos}) == 1 else "mixta"
    # Nos BOP o prazo adoita contar desde un anuncio posterior no BOE: só se estima se consta que conta desde este.
    try:
        pz = json.loads(a.get("detalle") or "{}").get("prazo") or {}
    except ValueError:
        pz = {}
    if pz:
        a["prazo"] = pz["n"]
    en = pz.get("en") or ""
    local = a["boletin"] == "BOE" and (a.get("organismo") or "").startswith("ADMINISTRACIÓN LOCAL")
    desde = en if en in ("BOE", "DOG") and en != a["boletin"] and not local else "esta publicación" if en or a["boletin"] == "BOE" \
        else (a.get("conta_desde") or "").replace("outra publicación", "BOE")
    abre = a.get("tipo") in PRESENTARSE + ("Concurso de traslados / provisión",) and not a["cambio"]
    a["ata"] = data_limite(a["data"], a["prazo"]) if abre and desde == "esta publicación" else ""
    a["conta_desde"] = desde
    a["lug"] = lugares(a["entidade"], " ".join([a["destino"], a["titulo"], *(p.get("l", "") for p in postos)])) if a["zona"] == "galicia" else []
    if not a["lug"] and a["ambito"] in ("A Coruña", "Lugo", "Ourense", "Pontevedra"):
        a["lug"] = [[a["ambito"], ""]]
    return a
