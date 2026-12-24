"""Une os anuncios dun mesmo proceso (BOP -> DOG -> BOE -> listas -> exame) e deduce cando se pode presentar un.

As bases adoitan saír no BOP, pero o prazo conta desde outro anuncio posterior, case sempre no BOE.
O BOE cita o número e a data do BOP e do DOG, así que esa unión é segura; sen cita, compárase entidade e posto,
e ante a dúbida non se une nada.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

from presentacion import PRESENTARSE, data_limite
from territorio import clave_entidade, clave_posto, parecido

I = re.IGNORECASE
_MES = {m: i for i, ms in enumerate(("xaneiro enero", "febreiro febrero", "marzo", "abril", "maio mayo", "xuño junio", "xullo julio",
                                     "agosto", "setembro septiembre", "outubro octubre", "novembro noviembre", "decembro diciembre"), 1) for m in ms.split()}
_CITA = re.compile(r"(Bolet[ií]n Oficial (?:da|de la) provincia (?:da|de)\s*(?:A |La )?(Coruña|Lugo|Ourense|Orense|Pontevedra)|Diario Oficial de Galicia)[»”\"]?\s*"
                   r"\(?(?:BOPPO|BOP|DOG)?\)?,?\s*(?:n[úu]mero|n[úu]m\.?|n\.?º)\s*(\d+),?\s*(?:de fecha|con data)?\s*(?:do d[ií]a|do|de|del)?\s*(\d{1,2}) de (\w+)(?: de (\d{4}))?", I)


def citas(texto: str, publicado: str) -> list[tuple[str, str]]:
    """[(boletín, data)] dos boletíns galegos que cita un anuncio."""
    out = []
    for m in _CITA.finditer(texto or ""):
        mes = _MES.get(m[5].lower())
        if not mes:
            continue
        ano = int(m[6] or publicado[:4])
        try:
            d = date(ano, mes, int(m[4]))
        except ValueError:
            continue
        if not m[6] and d.isoformat() > publicado:
            d = d.replace(year=ano - 1)
        bol = "DOG" if m[1].lower().startswith("diario") else "BOP " + {"coruña": "A Coruña", "orense": "Ourense"}.get(m[2].lower(), m[2].title())
        out.append((bol, d.isoformat()))
    return list(dict.fromkeys(out))


def casa(a: dict, b: dict) -> float:
    """Canto se parecen os postos de dous anuncios (0 a 1)."""
    return max((parecido(p["p"], q["p"]) for p in a["postos"] for q in b["postos"]), default=0.0)


def nomea(texto: str, a: dict) -> bool:
    t = clave_posto(texto[:6000])
    return any(clave_posto(p["p"]) in t for p in a["postos"])


_XENERICO = {"tecnico", "oficial", "auxiliar", "peon", "especialista", "operario", "administrativo", "funcionario", "profesorado"}


def _nomeado(proceso: dict, tramite: dict) -> bool:
    """O trámite (lista, exame, resultado...) fala dun posto deste proceso?"""
    t = f" {clave_posto(tramite['titulo'])} "
    for p in proceso["postos"]:
        c = clave_posto(p["p"])
        if len(c) > 5 and c not in _XENERICO and f" {c} " in t:
            return True
        if c == "administrativo" and re.search(r"(?<!auxiliar) administrativo ", t):
            return True
    return parecido(proceso["titular"], tramite.get("oficio") or "") >= 0.88


def enlazar(xs: list[dict]) -> None:
    """Pon en cada anuncio: ata, est (aberta | espera | sen) e fases (os outros anuncios do seu proceso)."""
    por = {a["id"]: a for a in xs}
    pai = {a["id"]: a["id"] for a in xs}

    def raiz(i):
        while pai[i] != i:
            i = pai[i]
        return i

    ent: dict[str, list[dict]] = {}
    for a in xs:
        if a["zona"] == "galicia":
            ent.setdefault(clave_entidade(a["entidade"]), []).append(a)
    for grupo in ent.values():
        grupo.sort(key=lambda a: a["data"])
        convs = [a for a in grupo if a["tipo"] in PRESENTARSE and not a["cambio"]]
        for a in convs:
            cit = set(a["citas"])
            # 1) a cita di o boletín e o día exactos
            exactas = [b for b in convs if b is not a and (b["boletin"], b["data"]) in cit]
            for bol in {b["boletin"] for b in exactas}:
                cs = sorted((b for b in exactas if b["boletin"] == bol), key=lambda b: -casa(a, b))
                if casa(a, cs[0]) >= (0.45 if len(cs) == 1 else 0.7):
                    pai[raiz(a["id"])] = raiz(cs[0]["id"])
            # 2) sen cita: mesma entidade, mesmo posto, outro boletín e datas próximas
            if a["boletin"] in {b["boletin"] for b in exactas}:
                continue
            cs = [b for b in convs if b["boletin"] != a["boletin"] and b["data"] <= a["data"] and raiz(b["id"]) != raiz(a["id"])
                  and date.fromisoformat(a["data"]) - date.fromisoformat(b["data"]) <= timedelta(days=100)
                  and casa(a, b) >= 0.85 and not (a["quenda"] and b["quenda"] and "mixta" not in (a["quenda"], b["quenda"]) and a["quenda"] != b["quenda"])
                  # se xa cita outro día dese boletín, non é este
                  and b["boletin"] not in {c for c, _ in cit}]
            if len({raiz(b["id"]) for b in cs}) == 1:
                pai[raiz(a["id"])] = raiz(cs[0]["id"])
        for t in grupo:  # listas, exames, resultados, correccións
            if t in convs or t["tipo"] in ("Oferta de emprego público (OEP)",):
                continue
            cs = {raiz(a["id"]) for a in convs if a["data"] <= t["data"] and _nomeado(a, t)}
            if len(cs) == 1:
                pai[raiz(t["id"])] = cs.pop()

    procs: dict[str, list[dict]] = {}
    for a in xs:
        procs.setdefault(raiz(a["id"]), []).append(a)
    for ms in procs.values():
        ms.sort(key=lambda a: (a["data"], a["boletin"] == "BOE"))
        _prazo(ms)
        fases = [{"id": a["id"], "d": a["data"], "b": a["boletin"], "t": _fase(a)} for a in ms]
        # o BOE cita o BOP e o DOG onde saíron as bases, aínda que sexan de antes de que empezásemos a gardar
        temos = {(a["boletin"], a["data"]) for a in ms}
        for a in ms:
            if a["boletin"] == "BOE" and a["tipo"] in PRESENTARSE and not a["cambio"]:
                for bol, dia in a["citas"]:
                    if (bol, dia) not in temos:
                        temos.add((bol, dia))
                        fases.append({"id": "", "d": dia, "b": bol, "t": "Convocatoria e bases" if bol != "DOG" else "Anuncio da convocatoria"})
        fases.sort(key=lambda f: f["d"])
        if len(fases) < 2:
            continue
        # na lista de abertas sae un só: o que trae máis datos
        convs = [a for a in ms if a["tipo"] in PRESENTARSE and not a["cambio"]]
        if convs:
            cara = max(convs, key=lambda a: (bool(a["req"]) + bool(a["pro"]), len(a["postos"]), bool(a["prazas"]), a["data"]))
            for a in convs:
                if a is not cara:
                    a["dup"] = cara["id"]
                for c in ("req", "pro", "rk", "pk", "multi"):  # as bases valen para todos
                    a[c] = a[c] or cara[c]
        for a in ms:
            a["fases"] = fases


def _fase(a: dict) -> str:
    if a["tipo"] in PRESENTARSE and not a["cambio"]:
        return "Abre o prazo" if a.get("abre") else "Convocatoria e bases" if a["boletin"].startswith("BOP") else "Anuncio da convocatoria"
    return a["titular"]


def _prazo(ms: list[dict]) -> None:
    """Cada anuncio di en que boletín conta o prazo; búscase ese anuncio dentro do seu proceso."""
    convs = [a for a in ms if a["tipo"] in PRESENTARSE and not a["cambio"]]
    # o que abre o prazo: o que di «desde esta publicación»
    abre = next((a for a in reversed(convs) if a["ata"]), None)
    if not abre:
        for a in convs:
            en = a["conta_desde"]
            b = next((b for b in convs if en in ("BOE", "DOG") and b["boletin"] == en and b["data"] >= a["data"]), None)
            if b:
                b["prazo"] = b["prazo"] or a["prazo"]
                b["ata"] = data_limite(b["data"], b["prazo"])
                abre = b if b["ata"] else None
                break
    if abre:
        abre["abre"] = True
    for a in convs:
        if abre:
            a["ata"], a["prazo"], a["est"] = abre["ata"], abre["prazo"], "aberta"
            a["desde"] = [abre["boletin"], abre["data"]]
        else:
            a["est"] = "espera" if a["conta_desde"] in ("BOE", "DOG") and a["conta_desde"] != a["boletin"] else "sen"
