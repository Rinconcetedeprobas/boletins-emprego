"""Clasificación por palabras clave (galego e castelán). Non precisa IA nin internet.

Decide para cada anuncio:
  emprego        -> ten que ver con oposicións, prazas, bolsas, listas, traslados...
  discapacidade  -> trata de discapacidade (reserva de prazas, axudas, accesibilidade...)
  tipo, categoria, prazas, prazas_disc, prazo, grupo
"""
from __future__ import annotations

import re

I = re.I

CATEGORIAS = [
    "Sanidade", "Educación e docencia", "Universidade e investigación",
    "Administración xeral", "Policía e seguridade", "Bombeiros e emerxencias",
    "Xustiza", "Servizos sociais", "Enxeñaría, arquitectura e técnicos",
    "Informática e telecomunicacións", "Economía, facenda e xurídico",
    "Oficios, mantemento e limpeza", "Medio ambiente, agro e mar",
    "Cultura, deporte e turismo", "Forzas armadas", "Outros",
]

TIPOS = [
    "Oferta de emprego público (OEP)", "Convocatoria / bases", "Bolsa de emprego",
    "Listas de admitidos/excluídos", "Tribunal / datas de exame", "Resultados / aprobados",
    "Nomeamento / adxudicación", "Concurso de traslados / provisión", "Outros",
]

# ------------------------------------------------------------------ emprego
EMPREGO = re.compile(
    r"oposici|proces\w* selectiv|procedement\w* selectiv|procedimient\w* selectiv|"
    r"proceso de selecci|selecci[oó]n de (persoal|personal)|para a selecci[oó]n|para la selecci[oó]n|"
    r"bolsa (de|para) |listas? de (contrataci|reserva|agarda|espera)|"
    r"admitid|exclu[ií]d[oa]s|aprobad[oa]s (no|en el|en la) (proceso|exercicio|ejercicio)|"
    r"tribunal (cualificador|calificador|de selecci)|"
    r"\b(praza|plaza)s?\b|\bpostos? de traballo\b|\bpuestos? de trabajo\b|"
    r"persoal laboral|personal laboral|persoal funcionario|personal funcionario|funcionari[oa]s? (de carreira|de carrera|interin)|interin[oa]s?\b|"
    r"oferta de emprego p[uú]blico|oferta de empleo p[uú]blico|estabiliza|"
    r"libre designaci|concurso de traslado|concurso de m[eé]ritos|concurso xeral|concurso general|"
    r"provisi[oó]n de (postos|puestos)|comisi[oó]n de servi|"
    r"\b(cuerpo|corpo|escala) (de|superior|t[eé]cnic|administrativ|auxiliar|xeral|general)|"
    r"ingreso (no|en el|en la) (corpo|cuerpo|escala)|personal estatutario|persoal estatutario|"
    r"profesorado|cuerpo docente|maestr[oa]s|mestres|"
    r"contrataci[oó]n (laboral|temporal) de|contratar (persoal|personal)|programa de emprego|"
    r"monitor|socorrista|peón|peon|auxiliar administrativ|policía local|policia local|bomber",
    I)
FORTE = re.compile(r"oposici|selectiv|bolsa (de|para)|admitid|traslado|libre designaci|"
                   r"oferta de emprego|oferta de empleo|cuerpo de|corpo de|escala de", I)
EXCLUIR = re.compile(
    r"subvenci|\baxudas?\b|\bayudas?\b|padr[oó]n|ordenanza|orzamento|presupuesto|"
    r"contrataci[oó]n d(o|el|e) (servizo|servicio|subministr|suministr|obra)|licitaci|"
    r"expropiaci|relaci[oó]n de (postos|puestos)|\bRPT\b|prezo p[uú]blico|precio p[uú]blico|"
    r"premios?|becas? de|estatutos|municipalizaci|aparcadoir|abastos|mercadillo|aparcamiento|"
    r"contencioso|remisi[oó]n (ao|al) (tribunal|xulgado|juzgado)|(plaza|praza) n\.?\s?[º°o]\.?\s?\d",
    I)

# ------------------------------------------------------------ discapacidade
DISCAPACIDADE = re.compile(
    r"discapacid|discapacit|diversidade funcional|diversidad funcional|minusv[aá]l|"
    r"grao de discapacidade|grado de discapacidad|persoas con discapacidade|personas con discapacidad|"
    r"centros? especia(is|les) de emp|inclusi[oó]n (laboral|social) de persoas|"
    r"accesibilidade universal|accesibilidad universal|lingua de signos|lengua de signos|"
    r"autismo|par[aá]lise cerebral|parálisis cerebral|síndrome de down|s[ií]ndrome de down|"
    r"cegos|ciegos|xordos|sordos|\bONCE\b|COGAMI|Plena Inclusi[oó]n|CERMI|"
    r"recoñecemento da dependencia|reconocimiento de la dependencia|lei de dependencia|ley de dependencia",
    I)
_DISC = r"(?:discapacid|diversidad[e]? funcional)"
RESERVA_DISC = re.compile(
    rf"(reserv\w*|turno|cupo|quenda)[^.]{{0,120}}{_DISC}|{_DISC}[^.]{{0,120}}(reserv\w*|turno|cupo|quenda)", I)
NUM_RESERVA = re.compile(
    rf"\b(\d+|unha|una|dunha|dúas|dos|tres|catro|cuatro|cinco)\s*(?:\(\d+\)\s*)?(?:(?:praza|plaza)s?\s*)?"
    rf"(?:[^.,]{{0,40}}?)(?:quenda|turno|cupo|reserva)\s+[^.,]{{0,25}}?{_DISC}", I)

# --------------------------------------------------------------- tipo
TIPO_REGRAS = [
    ("Oferta de emprego público (OEP)", r"oferta de emprego p[uú]blico|oferta de empleo p[uú]blico|\bOEP\b"),
    ("Listas de admitidos/excluídos", r"admitid|exclu[ií]d"),
    ("Resultados / aprobados", r"aprobad[oa]s|cualificaci[oó]ns?|calificaci[oó]n|resultado|puntuaci|superad"),
    ("Tribunal / datas de exame", r"tribunal|data (do|de realizaci)|fecha (del|de celebraci)|lugar.{0,40}(exercicio|ejercicio|exame|examen)"),
    ("Nomeamento / adxudicación", r"nomea|nombra|toma de posesi|adxudica|adjudica|funcionari\w* en pr[aá]cticas"),
    ("Concurso de traslados / provisión", r"traslado|provisi[oó]n|libre designaci|comisi[oó]n de servi|concurso (xeral|general|espec[ií]fico|de m[eé]ritos)"),
    ("Bolsa de emprego", r"bolsa|listas? de (contrataci|reserva|agarda|espera)"),
    ("Convocatoria / bases", r"convoca|bases|selecci[oó]n|oposici|proceso selectivo"),
]
TIPO_REGRAS = [(t, re.compile(p, I)) for t, p in TIPO_REGRAS]

# --------------------------------------------------------------- categorías
CAT_REGRAS = [
    ("Forzas armadas", r"forzas armadas|fuerzas armadas|ej[eé]rcito|armada|militar|tropa y marinería|guardia real"),
    ("Policía e seguridade", r"polic[ií]a|guardia civil|garda civil|vixilante|vigilante|seguridade cidad|seguridad ciudad|agentes? de mobilidade|instituciones penitenciarias|penitenciari"),
    ("Bombeiros e emerxencias", r"bomb[eé]i?r|extinci[oó]n de incendios|emerxenc|emergenc|protecci[oó]n civil|salvamento|brigadas? forest|bombeiros forestais"),
    ("Xustiza", r"xustiza|justicia|xulgado|juzgado|tramitaci[oó]n procesal|gesti[oó]n procesal|auxilio judicial|letrad[oa] de la administraci[oó]n de justicia|fiscal(es)?\b|notar|registrador|judicial|forense"),
    ("Servizos sociais", r"traballador\S* social|trabajador\S* social|educador\S* social|servizos sociais|servicios sociales|axuda (no|a) fogar|ayuda a domicilio|auxiliar de axuda|xerontolog|gerontolog|integraci[oó]n social|animador\S* sociocultural|igualdade|igualdad"),
    ("Sanidade", r"sanitari|sanidade|sanidad|sergas|enfermer|m[eé]dic|facultativ|t[eé]cnic[oa] en coidados|cuidados auxiliares|celador|fisioterap|matr[oó]n|farmac|odont|hospital|xerencia de xesti[oó]n integrada|servicio de salud|servizo galego de sa[uú]de|veterinari|forense|psic[oó]log|logoped|terapeuta"),
    ("Educación e docencia", r"docente|profesor(ado)?|maestr|mestr|ensinanza|ensino|enseñanza|educaci[oó]n infantil|escola infantil|educador|conservatorio|escola oficial de idiomas|formaci[oó]n profesional|orientador"),
    ("Universidade e investigación", r"universid|catedr[aá]tic|profesor (titular|contratado|axudante|ayudante|asociado)|investigador|investigaci[oó]n|\bCSIC\b|PDI\b|personal docente e investigador|PAS\b"),
    ("Informática e telecomunicacións", r"inform[aá]tic|sistemas e tecnolox|tecnolog[ií]as de la informaci[oó]n|telecomunicaci|programador|analista|\bTIC\b|ciberseguridad|ciberseguridade|desenvolvemento de software"),
    ("Enxeñaría, arquitectura e técnicos", r"enxe[ñn]|ingenier|arquitect|aparellador|aparejador|delineante|topógraf|t[eé]cnic[oa] (de|en) (obras|urbanismo|medio)|urbanism|industrial|caminos|obras p[uú]blicas|minas|agr[oó]nom|montes"),
    ("Economía, facenda e xurídico", r"interventor|intervenci[oó]n|tesour|tesorer|secretar[ií]a[- ]intervenci|secretari[oa] (municipal|xeral|general)|facenda|hacienda|inspector\w* de (facenda|hacienda|trabajo|traballo)|econom|contab|auditor|xur[ií]dic|jur[ií]dic|letrad|abogad|avogad|técnico de xesti[oó]n tributaria|estat[ií]stic"),
    ("Oficios, mantemento e limpeza", r"pe[oó]n|oficial (de )?(1|2|primeira|primera|segunda)|operari|condutor|conductor|chofer|limpador|limpiador|limpeza|limpieza|electricist|fontaner|carpinter|xardiner|jardiner|mantemento|mantenimiento|conserxe|conserje|ordenanza|subalterno|cociñeir|cociner|albanel|alba[ñn]il|mec[aá]nic|soldador|pintor|auxiliar de servizos|auxiliar de servicios"),
    ("Medio ambiente, agro e mar", r"medio ambiente|medioambient|forestal|montes|agrar|agr[ií]col|gandar|ganader|pesca|mari[ñn]|mar[ií]tim|naval|augas de galicia|axente\w* ambiental|agente\w* medioambiental|celador forestal"),
    ("Cultura, deporte e turismo", r"cultur|bibliotec|arquiv|archiv|museo|deport|monitor\w* deportiv|socorrista|piscina|turism|m[uú]sic|banda de m[uú]sica|patrimonio|xuventude|juventud|animaci[oó]n"),
    ("Administración xeral", r"administrativ|auxiliar administrativ|administraci[oó]n xeral|administraci[oó]n general|xesti[oó]n|gesti[oó]n|t[eé]cnic[oa] (superior|de administraci)|subalterno|rexistro|registro|cuerpo general|corpo xeral|escala xeral|escala general|axente de emprego|agente de empleo|desenvolvemento local|desarrollo local|recursos humanos"),
]
CAT_REGRAS = [(c, re.compile(p, I)) for c, p in CAT_REGRAS]

GRUPO = re.compile(r"\b(?:sub)?grupo\s+(?:profesional\s+)?(A1|A2|B|C1|C2|E|AP)\b", I)
PRAZAS = re.compile(r"\b(\d{1,4}|unha|una|un|dúas|dos|tres|catro|cuatro|cinco)\s+(?:\w+\s+){0,2}?(praza|plaza|posto|puesto)s?\b", I)
PRAZO = re.compile(
    r"(?:prazo|plazo)[^.]{0,60}?(?:presentaci[oó]n|solicitude|solicitud|instancia)[^.]{0,80}?"
    r"(\d+|vinte|veinte|dez|diez|quince|trinta|treinta)\s*(?:\(\d+\)\s*)?d[ií]as\s*(h[aá]biles|naturais|naturales)?",
    I)
NUMEROS = {"unha": 1, "una": 1, "un": 1, "dunha": 1, "dúas": 2, "dos": 2, "tres": 3, "catro": 4, "cuatro": 4, "cinco": 5}


def _num(s: str) -> str:
    s = s.lower()
    return str(NUMEROS.get(s, s))


def clasificar(a: dict, texto: str = "") -> dict:
    """Engade os campos de clasificación ao anuncio `a` (modifícao e devólveo)."""
    base = f"{a['titulo']} {a.get('organismo', '')}"
    todo = f"{base} {texto}"
    seccion = a.get("seccion", "")

    sec_emprego = bool(re.search(r"oposici|B\. Oposiciones", seccion, I))
    emprego = sec_emprego or (bool(EMPREGO.search(a["titulo"])) and
                              (not EXCLUIR.search(a["titulo"]) or bool(FORTE.search(a["titulo"]))))
    a["emprego"] = emprego
    a["discapacidade"] = bool(DISCAPACIDADE.search(base)) or (emprego and bool(RESERVA_DISC.search(texto)))

    a["tipo"] = next((t for t, rx in TIPO_REGRAS if rx.search(a["titulo"])), "Outros") if emprego else ""
    a["categoria"] = next((c for c, rx in CAT_REGRAS if rx.search(base)), None) \
        or next((c for c, rx in CAT_REGRAS if rx.search(texto[:3000])), "Outros")
    if not emprego and not a["discapacidade"]:
        a["categoria"] = ""

    m = PRAZAS.search(a["titulo"]) or (PRAZAS.search(texto[:4000]) if emprego else None)
    a["prazas"] = _num(m.group(1)) if m and emprego else ""
    m = NUM_RESERVA.search(a["titulo"]) or NUM_RESERVA.search(texto)
    a["prazas_disc"] = _num(m.group(1)) if m and emprego else (
        "Si (ver bases)" if emprego and RESERVA_DISC.search(f"{a['titulo']} {texto}") else "")
    if a["prazas_disc"]:
        a["discapacidade"] = True
    m = PRAZO.search(texto)
    a["prazo"] = f"{_num(m.group(1))} días {m.group(2) or ''}".strip() if m else ""
    m = GRUPO.search(todo)
    a["grupo"] = m.group(1).upper() if m else ""
    a.setdefault("resumo", "")
    a["ia"] = False
    return a
