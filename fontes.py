"""Descarga dos sumarios diarios: BOE, DOG e os catro BOP galegos.

Cada función devolve unha lista de anuncios (dicionarios) co mesmo formato:
    id, boletin, ambito, data, titulo, organismo, seccion, url, url_pdf, fonte_texto
`fonte_texto` di de onde sacar o texto completo se fai falta:
    ("html", url) | ("xml", url) | ("pdf", url, paxina_inicial)
"""
from __future__ import annotations

import html
import json
import re
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

import requests

SESSION = requests.Session()
SESSION.headers["User-Agent"] = "Mozilla/5.0 (BoletinsEmprego/1.0; uso persoal)"

MESES_GL = ["xaneiro", "febreiro", "marzo", "abril", "maio", "xuño", "xullo",
            "agosto", "setembro", "outubro", "novembro", "decembro"]


def http_get(url: str, **kw) -> requests.Response:
    r = SESSION.get(url, timeout=(12, 40), **kw)
    r.raise_for_status()
    if "charset" not in r.headers.get("Content-Type", "").lower():
        r.encoding = r.apparent_encoding
    return r


def limpar(txt: str) -> str:
    """Quita etiquetas HTML, entidades e espazos de sobra."""
    txt = re.sub(r"(?s)<(script|style).*?</\1>", " ", txt or "")
    txt = re.sub(r"<[^>]+>", " ", txt)
    return re.sub(r"\s+", " ", html.unescape(txt)).strip()


def _lista(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def _anuncio(**kw) -> dict:
    base = dict(id="", boletin="", ambito="", data="", titulo="", organismo="",
                seccion="", url="", url_pdf="", fonte_texto=None)
    base.update(kw)
    return base


# --------------------------------------------------------------------- BOE
# Seccións que interesan: I (disposicións xerais), II.B (oposicións e concursos)
# e III (outras disposicións: axudas, discapacidade...). Saltamos nomeamentos
# individuais (II.A), xustiza (IV) e anuncios/contratos (V).
BOE_SECCIONS = {"1", "2B", "3"}


def boe(d: date) -> list[dict]:
    url = f"https://www.boe.es/datosabiertos/api/boe/sumario/{d:%Y%m%d}"
    r = SESSION.get(url, headers={"Accept": "application/json"}, timeout=40)
    if r.status_code == 404:  # domingos non hai BOE
        return []
    r.raise_for_status()
    out = []
    for diario in _lista(r.json()["data"]["sumario"]["diario"]):
        for sec in _lista(diario.get("seccion")):
            if sec.get("codigo") not in BOE_SECCIONS:
                continue
            for dep in _lista(sec.get("departamento")):
                grupos = [(e.get("nombre", ""), _lista(e.get("item"))) for e in _lista(dep.get("epigrafe"))]
                grupos.append(("", _lista(dep.get("item"))))
                for epigrafe, items in grupos:
                    for it in items:
                        pdf = it.get("url_pdf") or {}
                        out.append(_anuncio(
                            id=it["identificador"], boletin="BOE", ambito="Estatal",
                            data=d.isoformat(), titulo=it.get("titulo", ""),
                            organismo=dep.get("nombre", "") + (f" · {epigrafe}" if epigrafe else ""),
                            seccion=sec.get("nombre", ""),
                            url=it.get("url_html", ""),
                            url_pdf=pdf.get("texto", "") if isinstance(pdf, dict) else str(pdf),
                            fonte_texto=("xml", it.get("url_xml")) if it.get("url_xml") else None,
                        ))
    return out


# --------------------------------------------------------------------- DOG
def dog(d: date) -> list[dict]:
    """O RSS do DOG só trae o número do día, así que só serve para hoxe."""
    r = http_get("https://www.xunta.gal/diario-oficial-galicia/rss/Sumario_gl.rss")
    root = ET.fromstring(r.content)
    out = []
    for it in root.iter("item"):
        link = it.findtext("link") or ""
        m = re.search(r"/Publicados/\d{4}/(\d{8})/", link)
        if not m or m.group(1) != f"{d:%Y%m%d}":
            continue
        partes = [limpar(p) for p in re.split(r"</?br\s*/?>", it.findtext("description") or "")]
        out.append(_anuncio(
            id="DOG-" + link.rsplit("/", 1)[-1].replace("_gl.html", ""),
            boletin="DOG", ambito="Galicia", data=d.isoformat(),
            titulo=limpar(it.findtext("title")),
            seccion=partes[0] if partes else "",
            organismo=partes[1] if len(partes) > 1 else "",
            url=link, url_pdf="", fonte_texto=("html", link),
        ))
    return out


# --------------------------------------------------------------- BOP Coruña
def bop_coruna(d: date) -> list[dict]:
    r = http_get(f"https://bop.dacoruna.gal/bopportal/cambioBoletin?fechaInput={d:%d}%2f{d:%m}%2f{d:%Y}")
    t = r.text
    info = re.search(r'id\s*=\s*"infoBoletin".*?>(.*?)</a>', t, re.S)
    cab = limpar(info.group(1)).lower() if info else ""
    if f"{d.day} de {MESES_GL[d.month - 1]} de {d.year}" not in cab:
        return []  # ese día non houbo boletín
    base = f"https://bop.dacoruna.gal/bopportal/publicado/{d:%Y}/{d:%m}/{d:%d}/"
    out = []
    for bloque in re.findall(r'class\s*=\s*"bloqueAnuncio"(.*?)</div>', t, re.S):
        h3 = re.findall(r"<h[34][^>]*>(.*?)</h[34]>", bloque, re.S)
        ligs = re.findall(r'<a\s+href\s*=\s*"([^"]+)"[^>]*>(.*?)</a>', bloque, re.S)
        if len(ligs) < 2:
            continue
        num = limpar(ligs[0][1])
        pdf = ligs[0][0]
        html_v = next((h for h, _ in ligs if h.endswith(".html")), "")
        out.append(_anuncio(
            id=f"BOPC-{num}", boletin="BOP A Coruña", ambito="A Coruña", data=d.isoformat(),
            titulo=limpar(ligs[1][1]), organismo=" · ".join(limpar(h) for h in h3),
            seccion="", url=base + (html_v or pdf), url_pdf=base + pdf,
            fonte_texto=("html", base + html_v) if html_v else ("pdf", base + pdf, 1),
        ))
    return out


# ----------------------------------------------------------- BOP Pontevedra
def bop_pontevedra(d: date) -> list[dict]:
    r = http_get(f"https://boppo.depo.gal/detalle/-/boppo/{d:%Y}/{d:%m}/{d:%d}")
    raiz = "https://boppo.depo.gal"
    patron = re.compile(
        r'<li[^>]*>\s*<span class="pub">(.*?)</span>\s*<a class="botDescPDF" href="([^"]+)"[^>]*>.*?</a>'
        r'\s*<p class="sumario"><a href="([^"]+)">(.*?)</a>', re.S)
    marca = f"/{d:%Y}/{d:%m}/{d:%d}/"
    out = []
    for org, pdf, det, tit in patron.findall(r.text):
        if marca not in pdf:
            continue
        num = det.rstrip("/").rsplit("/", 1)[-1]
        out.append(_anuncio(
            id=f"BOPPO-{num}", boletin="BOP Pontevedra", ambito="Pontevedra", data=d.isoformat(),
            titulo=limpar(tit), organismo=limpar(org), url=raiz + det, url_pdf=raiz + pdf,
            fonte_texto=("pdf", raiz + pdf, 1),
        ))
    return out


# ----------------------------------------------------------------- BOP Lugo
def bop_lugo(d: date) -> list[dict]:
    r = http_get("https://www.deputacionlugo.gal/boletin-oficial-da-provincia-de-lugo/bop/feed.xml")
    root = ET.fromstring(r.content)
    raiz = "https://www.deputacionlugo.gal"
    out = []
    for it in root.iter("item"):
        if f"{d:%d/%m/%Y}" not in (it.findtext("title") or ""):
            continue
        desc = it.findtext("description") or ""
        organismo = ""
        for m in re.finditer(r"<strong>(.*?)</strong>|<a [^>]*href=\"([^\"]+)\"[^>]*>(.*?)</a>", desc, re.S):
            if m.group(1) is not None:
                organismo = limpar(m.group(1))
                continue
            href, tit = m.group(2), limpar(m.group(3))
            rexistro = re.search(r"R\.\s*(\d+)\)", tit)
            if not rexistro:
                continue  # é a ligazón ao PDF completo, non un anuncio
            pax = re.search(r"#page=(\d+)", href)
            pdf = (raiz + href if href.startswith("/") else href).split("#")[0]
            out.append(_anuncio(
                id=f"BOPLU-{d.year}-{rexistro.group(1)}", boletin="BOP Lugo", ambito="Lugo",
                data=d.isoformat(), titulo=re.sub(r"\s*\(P[ÁA]X\..*?\)\s*$", "", tit),
                organismo=organismo, url=raiz + href if href.startswith("/") else href,
                url_pdf=pdf, fonte_texto=("pdf", pdf, int(pax.group(1)) if pax else 1),
            ))
    return out


# -------------------------------------------------------------- BOP Ourense
def bop_ourense(d: date) -> list[dict]:
    api = "https://bop.depourense.es/portalapi/api"
    r = SESSION.get(f"{api}/boletin/getFecha/{d:%Y%m%d}", headers={"Accept": "application/json"}, timeout=40)
    if r.status_code >= 400:
        return []
    r.encoding = "utf-8"
    out = []
    for bloque in _lista(r.json()):
        for e in _lista((bloque.get("boletin") or {}).get("edictos")):
            pdf = f"{api}/edicto/descargar/pdf/{e['id']}/idioma/gl"
            remitente = e.get("sumarioRemGal") or e.get("sumario") or ""
            out.append(_anuncio(
                id=f"BOPOU-{e['id']}", boletin="BOP Ourense", ambito="Ourense", data=d.isoformat(),
                titulo=limpar(e.get("sumarioGal") or e.get("sumarioCas") or remitente),
                organismo="", seccion=((e.get("seccion") or {}).get("nombreGal") or ""),
                url="https://bop.depourense.es/portal/", url_pdf=pdf,
                fonte_texto=("pdf", pdf, 1),
            ))
    return out


# O BOP de Pontevedra non responde a GitHub: pontevedra.py lévao desde un PC neste ficheiro
_TRAIDO = Path(__file__).with_name("pontevedra.json")


def traido() -> dict:
    """{"dias": {data: [anuncios con texto]}, "detalles": {id: bases lidas}}"""
    try:
        return json.loads(_TRAIDO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"dias": {}, "detalles": {}}


def pontevedra(d: date) -> list[dict]:
    dias = traido()["dias"]
    return dias[d.isoformat()] if d.isoformat() in dias else bop_pontevedra(d)


FONTES = {
    "BOE": boe,
    "DOG": dog,
    "BOP A Coruña": bop_coruna,
    "BOP Pontevedra": pontevedra,
    "BOP Lugo": bop_lugo,
    "BOP Ourense": bop_ourense,
}


# ------------------------------------------------------------ texto completo
_pdf_cache: dict[str, bytes] = {}


def _corpo_html(t: str) -> str:
    m = (re.search(r'(?s)id="contenido"[^>]*>(.*?)<div id="pie"', t)  # BOP Coruña
         or re.search(r'(?s)<div[^>]+(?:class|id)="[^"]*(?:story|contido|texto|content)[^"]*"[^>]*>(.*)', t))
    return m.group(1) if m else t


def texto_bases(a: dict) -> str:
    """O anuncio enteiro (requisitos e probas van moi abaixo). Lanza unha excepción se non se pode descargar."""
    if a["boletin"] == "BOE":
        m = re.search(r"(?s)<texto>(.*)</texto>", http_get(f"https://www.boe.es/diario_boe/xml.php?id={a['id']}").text)
        if not m:
            raise ValueError("resposta do BOE sen texto")
        return limpar(m.group(1))
    if not a["url"].split("#")[0].endswith(".pdf") and a["boletin"] in ("DOG", "BOP A Coruña"):
        return limpar(_corpo_html(http_get(a["url"]).text))
    from io import BytesIO
    from pypdf import PdfReader
    pdf = a["url_pdf"] or a["url"]
    if pdf not in _pdf_cache:
        _pdf_cache[pdf] = http_get(pdf).content
    paxinas = PdfReader(BytesIO(_pdf_cache[pdf])).pages
    if a["boletin"] != "BOP Lugo":
        return re.sub(r"\s+", " ", " ".join(p.extract_text() or "" for p in paxinas[:60])).strip()
    # o PDF de Lugo trae todo o boletín: cada anuncio remata coa súa marca de rexistro, "R. 3469"
    pax, rexistro, t = re.search(r"#page=(\d+)", a["url"]), a["id"].rsplit("-", 1)[-1], ""
    fin = re.compile(rf"\bR\.\s?{rexistro}\b")
    for p in paxinas[int(pax[1]) - 1 if pax else 0:][:60]:
        t += " " + re.sub(r"\s+", " ", p.extract_text() or "")
        m = fin.search(t)
        if m:
            return re.split(r"\bR\.\s?\d{3,5}\b", t[:m.start()])[-1].strip()
    return ""


def boe_local_galicia(desde: date, ata: date) -> list[dict]:
    """Convocatorias municipais galegas do BOE entre dúas datas (para saber que prazos seguen abertos)."""
    from concurrent.futures import ThreadPoolExecutor
    from datetime import timedelta
    dias = [desde + timedelta(days=i) for i in range((ata - desde).days + 1)]
    with ThreadPoolExecutor(4) as ex:
        xs = [a for l in ex.map(boe, [d for d in dias if d.weekday() < 6]) for a in l
              if a["organismo"].startswith("ADMINISTRACIÓN LOCAL") and re.search(r"\((?:A |La )?Coruña\)|\(Lugo\)|\(Ourense\)|\(Orense\)|\(Pontevedra\)", a["titulo"])]
        for a, t in zip(xs, ex.map(texto_completo, xs)):
            a["texto"] = t
    return xs


_dias: dict[tuple[str, str], list[dict] | None] = {}


def boletin_do_dia(nome: str, dia: str) -> list[dict]:
    """Os anuncios dun BOP nun día concreto. Se ese BOP non responde, non o volve intentar nesta execución."""
    if (nome, "caido") in _dias:
        raise ConnectionError(f"{nome} non responde")
    if (nome, dia) not in _dias:
        try:
            _dias[nome, dia] = FONTES[nome](date.fromisoformat(dia))
        except (requests.ConnectionError, requests.Timeout):
            _dias[nome, "caido"] = None
            raise
    return _dias[nome, dia]


def bases_na_xunta(a: dict) -> tuple[str, str] | None:
    """Moitas convocatorias do DOG só din «as bases constan na web da consellería», sen ligazón directa.
    Búscaas na portada desa web polo título. Só segue enderezos de xunta.gal. Devolve (texto, enderezo do PDF)."""
    m = re.search(r"https?://((?:[\w-]+\.)+xunta\.gal)/?(?=[\s),;]|\.\s|\.?$)", a.get("extracto") or "")
    if not m or not re.search(r"\bbases\b", a["extracto"], re.I):
        return None
    from io import BytesIO
    from urllib.parse import urljoin, urlsplit
    from pypdf import PdfReader
    interna = lambda u: (urlsplit(u).hostname or "").endswith(".xunta.gal")
    palabras = lambda s: set(re.findall(r"[^\W\d_]{4,}", s.lower()))
    r = http_get(f"https://{m.group(1)}/")
    titulo, mellor = palabras(a["titulo"]), None
    for href, txt in re.findall(r'(?s)<a\s[^>]*?href="([^"]+)"[^>]*>(.*?)</a>', r.text):
        p = palabras(limpar(txt))
        comuns = len(p & titulo)
        if comuns >= 7 and comuns >= 0.7 * len(p) and (not mellor or comuns > mellor[0]):
            mellor = (comuns, urljoin(r.url, href))
    if not mellor or not interna(mellor[1]):
        return None
    pdf = mellor[1]
    if not pdf.lower().endswith(".pdf"):
        ligs = [urljoin(pdf, h) for h in re.findall(r'href="([^"]+\.pdf)"', http_get(pdf).text, re.I)]
        ligs = [h for h in ligs if interna(h)]
        pdf = next((h for h in ligs if "bases" in h.lower()), None)
        if not pdf:
            return None
    paxinas = PdfReader(BytesIO(http_get(pdf).content)).pages
    return re.sub(r"\s+", " ", " ".join(p.extract_text() or "" for p in paxinas[:60])).strip(), pdf


def texto_completo(anuncio: dict, max_chars: int = 9000) -> str:
    """Descarga o texto do anuncio (HTML, XML ou PDF). Devolve "" se falla."""
    if anuncio.get("texto"):
        return anuncio["texto"]
    fonte = anuncio.get("fonte_texto")
    if not fonte:
        return ""
    try:
        tipo, url = fonte[0], fonte[1]
        if tipo in ("html", "xml"):
            r = http_get(url)
            t = r.text
            if tipo == "xml":
                m = re.search(r"(?s)<texto>(.*)</texto>", t)
                t = m.group(1) if m else t
            else:
                t = _corpo_html(t)
            return limpar(t)[:max_chars]
        if tipo == "pdf":
            from io import BytesIO
            from pypdf import PdfReader
            if url not in _pdf_cache:
                _pdf_cache[url] = http_get(url).content
            lector = PdfReader(BytesIO(_pdf_cache[url]))
            inicio = max(0, int(fonte[2]) - 1)
            paxinas = lector.pages[inicio:inicio + 4]
            t = " ".join((p.extract_text() or "") for p in paxinas)
            return re.sub(r"\s+", " ", t).strip()[:max_chars]
    except Exception:
        return ""
    return ""
