"""Provincias, comarcas e concellos de Galicia (decreto 65/1997), e como atopalos nun anuncio."""
from __future__ import annotations

import re
import unicodedata

COMARCAS = {
    "A Coruña": {
        "A Coruña": "Abegondo, Arteixo, Bergondo, Cambre, Carral, A Coruña, Culleredo, Oleiros, Sada",
        "Santiago": "Ames, Boqueixón, Brión, Santiago de Compostela, Teo, Val do Dubra, Vedra",
        "Ferrol": "Ares, Cedeira, Fene, Ferrol, Moeche, Mugardos, Narón, Neda, San Sadurniño, As Somozas, Valdoviño",
        "Bergantiños": "Cabana de Bergantiños, Carballo, Coristanco, A Laracha, Laxe, Malpica de Bergantiños, Ponteceso",
        "A Barbanza": "Boiro, A Pobra do Caramiñal, Rianxo, Ribeira",
        "Betanzos": "Aranga, Betanzos, Coirós, Curtis, Irixoa, Miño, Oza Cesuras, Paderne, Vilarmaior, Vilasantar",
        "Ordes": "Cerceda, Frades, Mesía, Ordes, Oroso, Tordoia, Trazo",
        "Noia": "Lousame, Noia, Outes, O Porto do Son",
        "O Eume": "A Capela, As Pontes de García Rodríguez, Cabanas, Pontedeume, Monfero",
        "Fisterra": "Cee, Corcubión, Dumbría, Fisterra, Muxía",
        "A Terra de Soneira": "Camariñas, Vimianzo, Zas",
        "Arzúa": "Arzúa, Boimorto, O Pino, Touro",
        "O Sar": "Dodro, Padrón, Rois",
        "O Xallas": "Mazaricos, Santa Comba",
        "Muros": "Carnota, Muros",
        "Ortegal": "Cariño, Cerdido, Mañón, Ortigueira",
        "A Terra de Melide": "Melide, Santiso, Sobrado, Toques",
        "A Barcala": "A Baña, Negreira",
    },
    "Lugo": {
        "Lugo": "Castroverde, O Corgo, Friol, Guntín, Lugo, Outeiro de Rei, Portomarín, Rábade",
        "A Terra Chá": "Abadín, Begonte, Castro de Rei, Cospeito, Guitiriz, Muras, Pastoriza, Vilalba, Xermade",
        "Terra de Lemos": "Bóveda, Monforte de Lemos, Pantón, A Pobra do Brollón, O Saviñao, Sober",
        "A Mariña Central": "Alfoz do Castrodouro, Burela, Foz, Lourenzá, Mondoñedo, O Valadouro",
        "A Mariña Occidental": "Cervo, Ourol, O Vicedo, Viveiro, Xove",
        "Sarria": "O Incio, Láncara, Paradela, O Páramo, Samos, Sarria, Triacastela",
        "A Mariña Oriental": "Barreiros, A Pontenova, Ribadeo, Trabada",
        "Chantada": "Carballedo, Chantada, Taboada",
        "Os Ancares": "Becerreá, As Nogais, Baralla, Cervantes, Navia de Suarna, Pedrafita do Cebreiro",
        "A Ulloa": "Antas de Ulla, Monterroso, Palas de Rei",
        "Meira": "Meira, Pol, A Ribeira de Piquín, Riotorto",
        "Quiroga": "Folgoso do Courel, Quiroga, Ribas de Sil",
        "A Fonsagrada": "Baleira, A Fonsagrada, Negueira de Muñiz",
    },
    "Ourense": {
        "Ourense": "Amoeiro, Barbadás, Coles, Esgos, Nogueira de Ramuín, Ourense, O Pereiro de Aguiar, A Peroxa, San Cibrao das Viñas, Taboadela, Toén, Vilamarín",
        "O Carballiño": "Beariz, Boborás, O Carballiño, O Irixo, Maside, Piñor, Punxín, San Amaro, San Cristovo de Cea",
        "Valdeorras": "O Barco de Valdeorras, O Bolo, Carballeda de Valdeorras, Larouco, Petín, A Rúa, Rubiá, A Veiga, Vilamartín de Valdeorras",
        "Verín": "Castrelo do Val, Cualedro, Laza, Monterrei, Oímbra, O Riós, Verín, Vilardevós",
        "A Limia": "Baltar, Os Blancos, Calvos de Randín, Porqueira, Rairiz de Veiga, Sandiás, Sarreaus, Trasmiras, Vilar de Barrio, Vilar de Santos, Xinzo de Limia",
        "A Terra de Celanova": "A Bola, Cartelle, Celanova, Gomesende, A Merca, Padrenda, Pontedeva, Quintela de Leirado, Ramirás, Verea",
        "O Ribeiro": "A Arnoia, Avión, Beade, Carballeda de Avia, Castrelo de Miño, Cenlle, Cortegada, Leiro, Melón, Ribadavia",
        "Allariz - Maceda": "Allariz, Baños de Molgas, Maceda, Paderne de Allariz, Xunqueira de Ambía, Xunqueira de Espadanedo",
        "A Baixa Limia": "Bande, Entrimo, Lobeira, Lobios, Muíños",
        "Viana": "A Gudiña, A Mezquita, Viana do Bolo, Vilariño de Conso",
        "A Terra de Trives": "Chandrexa de Queixa, Manzaneda, A Pobra de Trives, San Xoán de Río",
        "A Terra de Caldelas": "O Castro de Caldelas, Montederramo, Parada de Sil, A Teixeira",
    },
    "Pontevedra": {
        "Vigo": "Baiona, Fornelos de Montes, Gondomar, Mos, Nigrán, Pazos de Borbén, O Porriño, Redondela, Salceda de Caselas, Soutomaior, Vigo",
        "Pontevedra": "Barro, O Campo Lameiro, Cerdedo Cotobade, A Lama, Poio, Ponte Caldelas, Pontevedra, Vilaboa",
        "O Salnés": "Cambados, O Grove, A Illa de Arousa, Meaño, Meis, Ribadumia, Sanxenxo, Vilagarcía de Arousa, Vilanova de Arousa",
        "O Morrazo": "Bueu, Cangas de Morrazo, Marín, Moaña",
        "O Baixo Miño": "A Guarda, Oia, O Rosal, Tomiño, Tui",
        "O Condado": "Mondariz, Mondariz Balneario, As Neves, Ponteareas, Salvaterra de Miño",
        "Deza": "Agolada, Dozón, Lalín, Rodeiro, Silleda, Vila de Cruces",
        "Caldas": "Caldas de Reis, Catoira, Cuntis, Moraña, Pontecesures, Portas, Valga",
        "Tabeirós - Terra de Montes": "A Estrada, Forcarei",
        "A Paradanta": "Arbo, A Cañiza, Covelo, Crecente",
    },
}


def plano(s: str) -> str:
    s = "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _sen_artigo(s: str) -> str:
    return re.sub(r"^(a|o|as|os|la|el) ", "", plano(s))


# nome sen acentos nin artigo -> (provincia, comarca)
CONCELLOS = {_sen_artigo(x): (p, c) for p, cs in COMARCAS.items() for c, l in cs.items() for x in l.split(", ")}
_CURTOS = {"cangas": "cangas de morrazo", "pontes": "pontes de garcia rodriguez", "santiago": "santiago de compostela",
           "ribeira de piquin": "ribeira de piquin", "alfoz": "alfoz do castrodouro", "monforte": "monforte de lemos",
           "barco": "barco de valdeorras", "cedeira": "cedeira", "orense": "ourense", "vilagarcia": "vilagarcia de arousa"}
_PREFIXO = re.compile(r"^(?:excmo )?(?:concello|ayuntamiento|axuntamento) (?:de |do |da |dos |das |del )?")
_SITIOS = re.compile(r"\b(" + "|".join(sorted(map(re.escape, CONCELLOS), key=len, reverse=True)) + r")\b")


def concello(entidade: str) -> str:
    """'Concello da Guarda', 'Ayuntamiento de A Guarda' -> 'guarda'. Baleiro se non é un concello galego."""
    n = _sen_artigo(_PREFIXO.sub("", plano(re.sub(r"\(.*?\)", "", entidade))))
    n = _CURTOS.get(n, n)
    return n if n in CONCELLOS else ""


def lugares(entidade: str, texto: str = "") -> list[list[str]]:
    """[[provincia, comarca], ...] do organismo ou, se non é un concello, dos sitios que nomea `texto`."""
    if re.match(r"Provincia d", entidade):
        return []
    c = concello(entidade)
    if c:
        return [list(CONCELLOS[c])]
    n = plano(f"{entidade} {texto}")
    if "universidade da coruna" in n:
        return [["A Coruña", "A Coruña"], ["A Coruña", "Ferrol"]]
    if "universidade de vigo" in n or "universidad de vigo" in n:
        return [["Pontevedra", "Vigo"], ["Pontevedra", "Pontevedra"], ["Ourense", "Ourense"]]
    # nomes curtos ou que tamén son palabras correntes non valen soltos
    achados = dict.fromkeys(m for m in _SITIOS.findall(n) if len(m) > 3 and m not in {"neves", "bolo", "pino", "veiga", "merca", "bola", "portas"})
    return [list(x) for x in dict.fromkeys(CONCELLOS[m] for m in achados)]


# ------------------------------------------------- comparar entidades e postos entre boletíns (galego / castelán)
def clave_entidade(entidade: str) -> str:
    c = concello(entidade)
    if c:
        return "concello " + c
    n = plano(re.sub(r"\(.*?\)", "", entidade))
    n = n.replace("diputacion", "deputacion").replace("universidad ", "universidade ").replace("mancomunidad ", "mancomunidade ").replace("consorcio ", "consorcio ")
    return re.sub(r"\b(de|do|da|dos|das|del|la|el|os|as|a|o|e|y|provincial)\b ?", "", n).strip()


_BALEIRAS = re.compile(r"\b(de|do|da|dos|das|del|la|el|en|a|o|os|as|e|y|unha|una|un|prazas?|plazas?|postos?|bolsa|persoal|personal|municipal|municipais|municipales|laboral|fixo|fijo|mais)\b")


def clave_posto(posto: str) -> str:
    s = re.sub(r"/\w{1,4}\b|\(\w{1,2}\)", "", posto)
    return " ".join(_BALEIRAS.sub(" ", plano(s)).split())


def parecido(a: str, b: str) -> float:
    from difflib import SequenceMatcher
    a, b = clave_posto(a), clave_posto(b)
    return SequenceMatcher(None, a, b, autojunk=False).ratio() if a and b else 0.0
