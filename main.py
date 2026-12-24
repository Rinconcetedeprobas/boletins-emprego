"""Boletíns · Emprego público e discapacidade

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
import sys
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path

import alertas
import db
import fontes
import ia
from clasificar import clasificar
from presentacion import preparar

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


def xerar_web(con, cfg) -> Path:
    filas, resumos, fallos = db.ultimos(con, cfg.getint("xeral", "dias_web", fallback=90))
    # o texto longo e os campos internos non fan falta na páxina
    fora = {"extracto", "notificado", "creado", "ambito", "seccion"}
    anuncios = [{k: v for k, v in preparar(a).items() if k not in fora} for a in filas]
    datos = {"xerado": datetime.now().strftime("%Y-%m-%d %H:%M"), "anuncios": anuncios, "resumos": resumos, "fallos": fallos}
    js = json.dumps(datos, ensure_ascii=False).replace("</", "<\\/")
    html = (DIR / "plantilla.html").read_text(encoding="utf-8").replace("/*__DATOS__*/null", js)
    saida = DIR / "web" / "index.html"
    saida.parent.mkdir(exist_ok=True)
    saida.write_text(html, encoding="utf-8")
    return saida


def pasar_ia(con, cfg, textos: dict[str, str]) -> None:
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
        for nome, funcion in fontes.FONTES.items():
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
            if nome in caidas or nome not in fontes.FONTES or nome == "DOG":  # o DOG só ofrece o día actual
                continue
            try:
                xs = fontes.FONTES[nome](date.fromisoformat(dia))
                print(f"  {nome:15} {len(xs):4} anuncios recuperados do {dia}")
                anuncios += xs
                db.gardar_fallo(con, dia, nome, False)
            except Exception as e:
                caidas.add(nome)
                print(f"  {nome:15} segue sen responder para o {dia}: {type(e).__name__}")

        # 1) primeira criba por título
        for a in anuncios:
            clasificar(a)
        candidatos = [a for a in anuncios if a["emprego"] or a["discapacidade"]]
        print(f"  -> {len(candidatos)} candidatos (emprego/discapacidade). Descargando texto completo...")

        # 2) texto completo dos candidatos e reclasificación máis fina
        with ThreadPoolExecutor(max_workers=5) as ex:
            textos = dict(zip([a["id"] for a in candidatos], ex.map(fontes.texto_completo, candidatos)))
        for a in candidatos:  # segunda oportunidade, dunha en unha, para as descargas que fallaron
            if not textos[a["id"]]:
                textos[a["id"]] = fontes.texto_completo(a)
        for a in db.sen_texto(con):
            t = fontes.texto_completo({"fonte_texto": ("xml", f"https://www.boe.es/diario_boe/xml.php?id={a['id']}")})
            if t:
                db.poñer_texto(con, a["id"], t[:1500])
        for a in candidatos:
            clasificar(a, textos.get(a["id"], ""))
            a["extracto"] = textos.get(a["id"], "")[:1500]

        novos = db.gardar(con, candidatos)

        # 3) IA opcional: mellora o que xa está gardado
        if not args.sen_ia and cfg.getboolean("ia", "activar", fallback=True):
            pasar_ia(con, cfg, textos)
        f = con.execute("SELECT texto FROM resumos WHERE data=?", (d.isoformat(),)).fetchone()
        resumo = f["texto"] if f else ""

        emp = sum(a["emprego"] for a in candidatos)
        disc = sum(a["discapacidade"] for a in candidatos)
        print(f"  Gardados: {emp} de emprego, {disc} de discapacidade ({novos} novos)")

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
