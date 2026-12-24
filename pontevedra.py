"""Le o BOP de Pontevedra desde un PC e gárdao en pontevedra.json, porque esa web non responde a GitHub.

Non toca boletins.db: GitHub é quen o actualiza. Chámao pontevedra.ps1.
"""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

import bases
import db
import fontes
import main
import seguimento
from clasificar import clasificar

DIAS = 12


def executar() -> bool:
    antes = fontes.traido()
    hoxe = date.today()
    desde = (hoxe - timedelta(days=DIAS)).isoformat()
    dias = {d: xs for d, xs in antes["dias"].items() if d >= desde}
    detalles = {}
    for n in range(DIAS + 1):
        d = hoxe - timedelta(days=n)
        if d.isoformat() in dias and n or d.weekday() == 6:
            continue
        xs = fontes.bop_pontevedra(d)
        for a in xs:
            clasificar(a)
        xs = [a for a in xs if a["emprego"]]
        for a in xs:
            a["texto"] = fontes.texto_completo(a)[:4000]
            detalles[a["id"]] = bases.extraer(fontes.texto_bases(a))
        # hoxe pode estar aínda sen publicar: só se dá por lido se trae algo
        if xs or n:
            dias[d.isoformat()] = xs
    vivos = {a["id"] for xs in dias.values() for a in xs}
    # bases de Pontevedra que citan o BOE e o DOG e que GitHub non puido abrir
    con = db.abrir(Path(__file__).with_name("boletins.db"))
    for a in db.pendentes_bases(con):
        if a["id"] in antes["detalles"]:
            detalles[a["id"]] = antes["detalles"][a["id"]]
        elif any(b == "BOP Pontevedra" for b, _ in seguimento.citas(a["extracto"], a["data"])):
            r = main.bases_citadas(a, bases.extraer(a["extracto"]))
            if not r.get("falta"):
                detalles[a["id"]] = r
    con.close()
    detalles = {**{i: x for i, x in antes["detalles"].items() if i in vivos}, **detalles}
    novo = {"dias": dict(sorted(dias.items())), "detalles": dict(sorted(detalles.items()))}
    print(f"BOP Pontevedra: {len(dias)} días, {len(vivos)} anuncios de emprego, {len(detalles)} bases lidas")
    if novo == antes:
        return False
    fontes._TRAIDO.write_text(json.dumps(novo, ensure_ascii=False, indent=0), encoding="utf-8", newline="\n")
    return True


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print("Hai cambios" if executar() else "Sen cambios")
