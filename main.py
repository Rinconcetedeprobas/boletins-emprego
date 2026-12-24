"""Boletíns · Emprego público

Uso:
    python main.py                    # analiza os boletíns de hoxe
    python main.py --data 2026-12-14  # outro día (o DOG só está dispoñible para hoxe)
    python main.py --sen-ia           # só palabras clave (gratis)
    python main.py --sen-alertas      # non envía correo nin Telegram
    python main.py --so-web           # só rexenera a páxina co que xa está gardado
"""
from __future__ import annotations

import argparse
import configparser
import json
import os
import re
import shutil
import sys
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

import alertas
import bases
import db
import fontes
import ia
import seguimento
from clasificar import clasificar, tipo_de
from presentacion import PRESENTARSE, preparar
from territorio import COMARCAS, clave_entidade

DIR = Path(__file__).resolve().parent


# Variables de contorna (p. ex. secrets de GitHub Actions) -> (sección, clave)
VARIABLES = {
    "TELEGRAM_TOKEN": ("telegram", "token"),
    "TELEGRAM_CHAT_ID": ("telegram", "chat_id"),
    "CORREO_USUARIO": ("correo", "usuario"),
    "CORREO_CONTRASINAL": ("correo", "contrasinal"),
    "CORREO_PARA": ("correo", "para"),
    "IA_MODELO": ("ia", "modelo"),
    "IA_PROVEDOR": ("ia", "provedor"),
}


def ler_config() -> configparser.ConfigParser:
    """config.exemplo.ini como base; config.ini (local, non se sube) e variables de contorna por riba."""
    cfg = configparser.ConfigParser(inline_comment_prefixes=(";",))
    cfg.BOOLEAN_STATES = {**cfg.BOOLEAN_STATES, "si": True, "sí": True, "non": False}
    cfg.read([DIR / "config.exemplo.ini", DIR / "config.ini"], encoding="utf-8")
    for var, (seccion, clave) in VARIABLES.items():
        if os.environ.get(var, "").strip():
            if not cfg.has_section(seccion):
                cfg.add_section(seccion)
            cfg[seccion][clave] = os.environ[var].strip()
    # se hai credenciais nas variables, activa esa alerta
    if os.environ.get("TELEGRAM_TOKEN", "").strip() and os.environ.get("TELEGRAM_CHAT_ID", "").strip():
        cfg["telegram"]["activar"] = "si"
    if all(os.environ.get(v, "").strip() for v in ("CORREO_USUARIO", "CORREO_CONTRASINAL", "CORREO_PARA")):
        cfg["correo"]["activar"] = "si"
    return cfg


def _sen_baleiros(x):
    """Quita o que non leva dato: a páxina xa sabe que valor poñer."""
    if isinstance(x, dict):
        return {k: _sen_baleiros(v) for k, v in x.items() if v not in ("", None, False, [], {})}
    return [_sen_baleiros(v) for v in x] if isinstance(x, list) else x


def xerar_web(con, cfg) -> Path:
    """index.html leva só o que se ve ao entrar; o resto vai por meses en datos/ e cárgase cando fai falta."""
    filas, resumos, fallos = db.ultimos(con, cfg.getint("xeral", "dias_web", fallback=90))
    todos = []
    for f in filas:
        a = preparar(f)
        a["citas"] = seguimento.citas(f.get("extracto") or "", f["data"])
        todos.append(a)
    seguimento.enlazar(todos)
    # o texto longo e os campos internos non fan falta na páxina
    fora = {"extracto", "notificado", "creado", "ambito", "seccion", "detalle", "discapacidade", "prazas_disc", "citas", "oficio",
            "emprego", "ia", "titular_ia", "grupo", "categoria"}
    hoxe = date.today().isoformat()
    # páxina de entrada: convocatorias de Galicia abertas, por abrir ou sen data clara, e os pasos do seu proceso
    ver = {a["id"] for a in todos if a["zona"] == "galicia" and a["tipo"] in PRESENTARSE and not a["cambio"]
           and (a["ata"] >= hoxe if a["ata"] else True)}
    ver |= {f["id"] for a in todos if a["id"] in ver for f in a.get("fases", [])}
    limpos = [_sen_baleiros({k: v for k, v in a.items() if k not in fora}) for a in todos]
    # o calendario empeza no primeiro día lido enteiro
    completos = [a["data"] for a in todos if a["boletin"] == "DOG"]
    dias: dict[str, int] = {}
    for a in todos:
        if completos and a["data"] >= min(completos):
            dias[a["data"]] = dias.get(a["data"], 0) + 1
    meses = sorted({a["data"][:7] for a in todos}, reverse=True)

    saida = DIR / "web" / "index.html"
    datos = saida.parent / "datos"
    datos.mkdir(parents=True, exist_ok=True)
    for vello in datos.glob("*.js"):
        vello.unlink()
    js = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    for m in meses:
        (datos / f"{m}.js").write_text(f"cargaMes({js(m)},{js([a for a in limpos if a['data'][:7] == m])})", encoding="utf-8")
    for f in (DIR / "estatico").iterdir():
        shutil.copy(f, saida.parent / f.name)
    entrada = {"xerado": datetime.now().strftime("%Y-%m-%d %H:%M"), "anuncios": [a for a in limpos if a["id"] in ver], "meses": meses,
               "dias": dias, "resumos": resumos, "fallos": fallos, "comarcas": {p: list(cs) for p, cs in COMARCAS.items()}}
    html = (DIR / "plantilla.html").read_text(encoding="utf-8").replace("/*__DATOS__*/null", js(entrada))
    saida.write_text(html, encoding="utf-8")
    return saida


def bases_citadas(a: dict, detalle: dict) -> dict:
    """O BOE e o DOG só resumen: as bases enteiras están no BOP que citan. Búscaas alí."""
    p = preparar(a)
    cit = [c for c in seguimento.citas(a["extracto"], a["data"]) if c[0] != "DOG"]
    rematou = p["ata"] and p["ata"] < date.today().isoformat()
    if p["zona"] != "galicia" or not cit or p["cambio"] or rematou:
        return detalle
    try:
        for nome, dia in cit:
            cs = [preparar({**c, "extracto": "", "resumo": "", "tipo": "Convocatoria / bases", "categoria": "", "prazas": "", "prazo": "", "grupo": ""})
                  for c in fontes.boletin_do_dia(nome, dia)]
            cs = sorted((c for c in cs if clave_entidade(c["entidade"]) == clave_entidade(p["entidade"])
                         and re.search(r"bases|convoca|selec|praza", c["titulo"], re.I)), key=lambda c: -seguimento.casa(p, c))
            if cs and (seguimento.casa(p, cs[0]) >= 0.7 or len(cs) == 1):
                texto = fontes.texto_bases(cs[0])
                # se o título do BOP non nomea o posto, ten que saír no texto das bases
                if seguimento.casa(p, cs[0]) >= 0.7 or seguimento.nomea(texto, p):
                    b = bases.extraer(texto)
                    return {**b, "postos": detalle["postos"] or b["postos"], "prazo": detalle["prazo"] or b["prazo"], "fonte": cs[0]["url_pdf"] or cs[0]["url"]}
    except Exception as e:
        print(f"  [Bases] {a['id']}: {type(e).__name__}")
        return {**detalle, "falta": True}
    return detalle


def ler_bases(con) -> dict[str, str]:
    """Le enteiras as bases das convocatorias e saca postos, requisitos, probas e prazo. O que falle queda para a próxima vez."""
    pendentes = db.pendentes_bases(con)

    traidos = fontes.traido()["detalles"]

    def ler(a) -> tuple[dict, str] | None:
        if a["id"] in traidos:
            return traidos[a["id"]], ""
        # Un extracto que non chega ao tope xa é o anuncio enteiro (as versións anteriores cortaban a 1500 caracteres)
        n = len(a["extracto"] or "")
        try:
            if a["boletin"] == "BOP Lugo" or not 0 < n < 4000 or n == 1500:
                t = fontes.texto_bases(a)
                return bases.extraer(t), t
            detalle = bases.extraer(a["extracto"])
            fora = fontes.bases_na_xunta(a) if a["boletin"] == "DOG" and not detalle["postos"] else None
        except Exception as e:
            print(f"  [Bases] {a['id']}: {type(e).__name__}")
            return None
        if fora:
            return {**bases.extraer(fora[0]), "fonte": fora[1]}, ""
        return bases_citadas(a, detalle), ""

    textos = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        for a, r in zip(pendentes, ex.map(ler, pendentes)):
            if r:
                db.poñer_detalle(con, a["id"], r[0])
                textos[a["id"]] = r[1]
    if pendentes:
        print(f"  Bases lidas: {len(textos)} de {len(pendentes)}")
    return {i: t for i, t in textos.items() if t}


def pasar_ia(con, cfg, textos: dict[str, str], textos_bases: dict[str, str]) -> None:
    """Analiza o que falte (hoxe e días atrasados) ata esgotar a cota; garda lote a lote."""
    try:
        motor = ia.crear(cfg)
    except Exception as e:
        print(f"  [IA] Desactivada ({e}). Sigo con palabras clave.")
        return
    pendentes = db.pendentes_ia(con)[:cfg.getint("ia", "max_anuncios", fallback=160)]
    print(f"  [IA] {motor.nome} ({motor.modelo}): {len(pendentes)} anuncios por analizar")
    feitos, dias = 0, set()
    try:
        for i in range(0, len(pendentes), 8):
            lote = pendentes[i:i + 8]
            filas = ia.analizar_lote(motor, lote, textos)
            db.aplicar_ia(con, filas)
            feitos += len(filas)
            dias |= {a["data"] for a in lote if a["id"] in {f["id"] for f in filas}}
        for dia in sorted(dias, reverse=True):
            r = ia.resumo_do_dia(motor, db.do_dia(con, dia), dia)
            if r:
                db.gardar_resumo(con, dia, r["texto"], r["destacados"])
        for a in [a for a in db.bases_sen_ia(con) if preparar(a)["zona"] == "galicia"][:cfg.getint("ia", "max_bases", fallback=12)]:
            try:
                texto = textos_bases.get(a["id"]) or fontes.texto_bases(a)
            except Exception as e:
                print(f"  [Bases] {a['id']}: {type(e).__name__}")
                continue
            d = ia.analizar_bases(motor, a, bases.limpar_bases(texto))
            if d:
                v = bases.validar(d, texto)
                regras = json.loads(a["detalle"])
                # se a IA non trae nada comprobable, queda o das regras
                db.poñer_detalle(con, a["id"], {**regras, "req": v["req"] or regras["req"], "pro": v["pro"] or regras["pro"], "ia": True})
    except ia.ErroIA as e:
        print(f"  [IA] Paro aquí: {e}")
    print(f"  [IA] {feitos} de {len(pendentes)} analizados")


def main() -> None:
    ap = argparse.ArgumentParser(description="Analiza BOE, DOG e BOP galegos")
    ap.add_argument("--data", help="AAAA-MM-DD (por defecto, hoxe)")
    ap.add_argument("--sen-ia", action="store_true")
    ap.add_argument("--sen-alertas", action="store_true")
    ap.add_argument("--so-web", action="store_true")
    ap.add_argument("--abrir", action="store_true", help="abre a páxina no navegador ao rematar")
    ap.add_argument("--exportar-resumos", metavar="FICHEIRO",
                    help="garda en JSON as convocatorias do día sen resumo (para resumilas coa subscrición de Claude)")
    ap.add_argument("--importar-resumos", metavar="FICHEIRO",
                    help='le un JSON {"anuncios": {id: resumo}, "resumo_do_dia": "..."} e actualiza a páxina')
    args = ap.parse_args()

    cfg = ler_config()
    con = db.abrir(DIR / "boletins.db")
    d = date.fromisoformat(args.data) if args.data else date.today()

    if args.exportar_resumos:
        xs = db.para_resumir(con, d.isoformat())
        Path(args.exportar_resumos).write_text(json.dumps(xs, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(xs)} anuncios exportados a {args.exportar_resumos}")
        return
    if args.importar_resumos:
        r = json.loads(Path(args.importar_resumos).read_text(encoding="utf-8"))
        n = db.poñer_resumos(con, r.get("anuncios", {}))
        db.gardar_resumo(con, d.isoformat(), r.get("resumo_do_dia", ""))
        print(f"{n} resumos importados")
        args.so_web = True

    if not args.so_web:
        print(f"== Boletíns do {d:%d/%m/%Y} ==")
        anuncios: list[dict] = []
        caidas: set[str] = set()
        # as webs oficiais fallan a miúdo un momento: o que caia inténtase outra vez ao final
        for volta, (nome, funcion) in [(v, f) for v in (1, 2) for f in fontes.FONTES.items()]:
            if volta == 2 and nome not in caidas:
                continue
            caidas.discard(nome)
            try:
                xs = funcion(d)
                print(f"  {nome:15} {len(xs):4} anuncios")
                anuncios += xs
                db.gardar_fallo(con, d.isoformat(), nome, False)
            except Exception as e:
                db.gardar_fallo(con, d.isoformat(), nome, True)
                caidas.add(nome)
                print(f"  {nome:15} ERRO: {e}")
        # recupera os boletíns doutros días que fallaran, se a súa web hoxe si responde
        for dia, nome in db.fallos_recentes(con, d.isoformat()):
            if nome in caidas and not (nome == "BOP Pontevedra" and dia in fontes.traido()["dias"]) or nome not in fontes.FONTES or nome == "DOG":  # o DOG só ofrece o día actual
                continue
            try:
                xs = fontes.FONTES[nome](date.fromisoformat(dia))
                print(f"  {nome:15} {len(xs):4} anuncios recuperados do {dia}")
                anuncios += xs
                db.gardar_fallo(con, dia, nome, False)
            except Exception as e:
                caidas.add(nome)
                print(f"  {nome:15} segue sen responder para o {dia}: {type(e).__name__}")

        db.reclasificar(con, tipo_de)
        # a primeira vez, colle do BOE as convocatorias galegas anteriores que aínda poden estar en prazo
        if not db.feito(con, "boe_atrasado"):
            try:
                atrasados = fontes.boe_local_galicia(d - timedelta(days=45), d - timedelta(days=1))
                for a in atrasados:
                    clasificar(a, a["texto"])
                    a["extracto"] = a["texto"][:4000]
                xa = {f["id"] for f in con.execute("SELECT id FROM anuncios")}
                n = db.gardar(con, [a for a in atrasados if a["id"] not in xa])
                db.marcar_avisados(con, [a["id"] for a in atrasados if a["id"] not in xa])
                db.feito(con, "boe_atrasado", marcar=True)
                print(f"  BOE de semanas anteriores: {n} convocatorias galegas")
            except Exception as e:
                print(f"  BOE de semanas anteriores: {type(e).__name__}, próbase na seguinte vez")

        # 1) primeira criba por título
        for a in anuncios:
            clasificar(a)
        candidatos = [a for a in anuncios if a["emprego"]]
        print(f"  -> {len(candidatos)} anuncios de emprego. Descargando texto completo...")

        # 2) texto completo dos candidatos e reclasificación máis fina
        with ThreadPoolExecutor(max_workers=5) as ex:
            textos = dict(zip([a["id"] for a in candidatos], ex.map(fontes.texto_completo, candidatos)))
        for a in candidatos:  # segunda oportunidade, dunha en unha, para as descargas que fallaron
            if not textos[a["id"]]:
                textos[a["id"]] = fontes.texto_completo(a)
        for a in db.sen_texto(con):
            t = fontes.texto_completo({"fonte_texto": ("xml", f"https://www.boe.es/diario_boe/xml.php?id={a['id']}")})
            if t:
                db.poñer_texto(con, a["id"], t[:4000])
        for a in candidatos:
            clasificar(a, textos.get(a["id"], ""))
            a["extracto"] = textos.get(a["id"], "")[:4000]

        novos = db.gardar(con, candidatos)
        textos_bases = ler_bases(con)

        # 3) IA opcional: mellora o que xa está gardado
        if not args.sen_ia and cfg.getboolean("ia", "activar", fallback=True):
            pasar_ia(con, cfg, textos, textos_bases)
        f = con.execute("SELECT texto FROM resumos WHERE data=?", (d.isoformat(),)).fetchone()
        resumo = f["texto"] if f else ""

        print(f"  Gardados: {len(candidatos)} anuncios ({novos} novos)")

        # 4) alertas
        if not args.sen_alertas:
            pendentes = db.pendentes_aviso(con)
            escollidos = alertas.filtrar(pendentes, cfg)
            enviado = False
            if escollidos:
                if cfg.getboolean("correo", "activar", fallback=False):
                    enviado |= alertas.enviar_correo(escollidos, cfg, resumo)
                if cfg.getboolean("telegram", "activar", fallback=False):
                    enviado |= alertas.enviar_telegram(escollidos, cfg)
            if enviado or not escollidos:
                db.marcar_avisados(con, [a["id"] for a in pendentes])
            print(f"  Alertas: {len(escollidos)} anuncios coinciden cos teus filtros"
                  + (" (enviados)" if enviado else ""))

    saida = xerar_web(con, cfg)
    print(f"  Páxina: {saida}")
    if args.abrir or cfg.getboolean("xeral", "abrir_web", fallback=False):
        webbrowser.open(saida.as_uri())


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
