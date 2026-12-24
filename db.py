"""Base de datos local (SQLite) co histórico de anuncios e resumos diarios."""
from __future__ import annotations

import json
import sqlite3
from datetime import date, timedelta
from pathlib import Path

CAMPOS = ["id", "boletin", "ambito", "data", "titulo", "organismo", "seccion", "url", "url_pdf",
          "emprego", "tipo", "categoria", "resumo", "prazas",
          "prazo", "grupo", "ia", "extracto"]


def abrir(ruta: Path) -> sqlite3.Connection:
    con = sqlite3.connect(ruta)
    con.row_factory = sqlite3.Row
    con.executescript("""
        CREATE TABLE IF NOT EXISTS anuncios (
            id TEXT PRIMARY KEY, boletin TEXT, ambito TEXT, data TEXT, titulo TEXT, organismo TEXT,
            seccion TEXT, url TEXT, url_pdf TEXT, emprego INTEGER, tipo TEXT,
            categoria TEXT, resumo TEXT, prazas TEXT, prazo TEXT, grupo TEXT,
            ia INTEGER, notificado INTEGER DEFAULT 0, creado TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE INDEX IF NOT EXISTS ix_data ON anuncios(data);
        CREATE TABLE IF NOT EXISTS resumos (data TEXT PRIMARY KEY, texto TEXT);
        CREATE TABLE IF NOT EXISTS feito (clave TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS fallos (data TEXT, boletin TEXT, PRIMARY KEY (data, boletin));
    """)
    # bases de datos creadas con versións anteriores
    for taboa, novas in {"anuncios": ("extracto", "titular", "quenda", "conta_desde", "postos", "detalle"), "resumos": ("destacados",)}.items():
        columnas = {f["name"] for f in con.execute(f"PRAGMA table_info({taboa})")}
        for c in novas:
            if c not in columnas:
                con.execute(f"ALTER TABLE {taboa} ADD COLUMN {c} TEXT")
    return con


TIPOS_A_RESUMIR = ("Convocatoria / bases", "Bolsa de emprego", "Oferta de emprego público (OEP)")


def para_resumir(con, data: str, todos: bool = False) -> list[dict]:
    """Anuncios dun día que aínda non teñen resumo (por defecto só convocatorias, bolsas e OEP)."""
    sql = "SELECT id, boletin, organismo, titulo, tipo, categoria, prazas, prazo, extracto " \
          "FROM anuncios WHERE data=? AND (resumo IS NULL OR resumo='')"
    filas = [dict(f) for f in con.execute(sql, (data,))]
    return filas if todos else [f for f in filas if f["tipo"] in TIPOS_A_RESUMIR]


def poñer_resumos(con, resumos: dict[str, str]) -> int:
    n = 0
    for id_, txt in resumos.items():
        if txt.strip():
            n += con.execute("UPDATE anuncios SET resumo=?, ia=1 WHERE id=?", (txt.strip(), id_)).rowcount
    con.commit()
    return n


def gardar(con: sqlite3.Connection, anuncios: list[dict]) -> int:
    """Garda só os anuncios de emprego. Devolve cantos son novos."""
    novos = 0
    for a in anuncios:
        if not a.get("emprego"):
            continue
        existe = con.execute("SELECT ia FROM anuncios WHERE id=?", (a["id"],)).fetchone()
        if existe and existe["ia"] and not a.get("ia"):
            continue  # non pisar unha análise con IA por unha só de palabras clave
        vals = [int(a[c]) if c in ("emprego", "ia") else a.get(c, "") for c in CAMPOS]
        if existe:
            con.execute(f"UPDATE anuncios SET {', '.join(c + '=?' for c in CAMPOS[1:])} WHERE id=?",
                        vals[1:] + [a["id"]])
        else:
            con.execute(f"INSERT INTO anuncios ({', '.join(CAMPOS)}) VALUES ({', '.join('?' * len(CAMPOS))})", vals)
            novos += 1
    con.commit()
    return novos


def gardar_resumo(con, data: str, texto: str, destacados: list | None = None) -> None:
    if texto:
        con.execute("INSERT OR REPLACE INTO resumos (data, texto, destacados) VALUES (?, ?, ?)",
                    (data, texto, json.dumps(destacados or [], ensure_ascii=False)))
        con.commit()


def gardar_fallo(con, data: str, boletin: str, fallou: bool) -> None:
    """Lembra que boletíns non se puideron ler, para dicilo na páxina."""
    con.execute("INSERT OR IGNORE INTO fallos VALUES (?, ?)" if fallou else
                "DELETE FROM fallos WHERE data=? AND boletin=?", (data, boletin))
    con.commit()


def fallos_recentes(con, data: str, dias: int = 7) -> list[tuple[str, str]]:
    desde = (date.fromisoformat(data) - timedelta(days=dias)).isoformat()
    return [tuple(f) for f in con.execute(
        "SELECT data, boletin FROM fallos WHERE data >= ? AND data < ? ORDER BY data", (desde, data))]


def do_dia(con, data: str) -> list[dict]:
    return [dict(f) for f in con.execute(
        "SELECT * FROM anuncios WHERE data=? AND emprego=1", (data,))]


def pendentes_ia(con, dias: int = 30) -> list[dict]:
    """Anuncios que a IA aínda non analizou, os máis recentes primeiro."""
    desde = (date.today() - timedelta(days=dias)).isoformat()
    return [dict(f) for f in con.execute(
        "SELECT * FROM anuncios WHERE emprego=1 AND (titular IS NULL OR titular='') AND data >= ? "
        "ORDER BY data DESC, ambito='Estatal', id", (desde,))]


def aplicar_ia(con, filas: list[dict]) -> None:
    for f in filas:
        campos = [c for c in f if c != "id"]
        con.execute(f"UPDATE anuncios SET ia=1, {', '.join(c + '=?' for c in campos)} WHERE id=?",
                    [f[c] for c in campos] + [f["id"]])
    con.commit()


def sen_texto(con, dias: int = 30) -> list[dict]:
    """Anuncios do BOE sen texto, ou municipais co texto cortado por versións anteriores (a 1500 caracteres).
    O seu enderezo dedúcese do identificador."""
    desde = (date.today() - timedelta(days=dias)).isoformat()
    return [dict(f) for f in con.execute(
        "SELECT * FROM anuncios WHERE boletin='BOE' AND (extracto IS NULL OR extracto='' "
        "OR (length(extracto)=1500 AND organismo LIKE 'ADMINISTRACIÓN LOCAL%')) AND data >= ?", (desde,))]


def pendentes_bases(con, dias: int = 45) -> list[dict]:
    """Convocatorias e bolsas das que aínda non se leron as bases."""
    desde = (date.today() - timedelta(days=dias)).isoformat()
    return [dict(f) for f in con.execute(
        "SELECT * FROM anuncios WHERE emprego=1 AND tipo IN ('Convocatoria / bases', 'Bolsa de emprego') "
        "AND (detalle IS NULL OR detalle LIKE '%\"falta\": true%' OR detalle NOT LIKE '%\"prazo\"%') AND data >= ? ORDER BY data DESC", (desde,))]


def feito(con, clave: str, marcar: bool = False) -> bool:
    """Tarefas que só se fan unha vez."""
    if marcar:
        con.execute("INSERT OR IGNORE INTO feito VALUES (?)", (clave,))
        con.commit()
    return bool(con.execute("SELECT 1 FROM feito WHERE clave=?", (clave,)).fetchone())


def reclasificar(con, tipo_de) -> None:
    """As regras melloran: aplícaas tamén ao que xa estaba gardado sen IA."""
    for f in con.execute("SELECT id, titulo, tipo FROM anuncios WHERE emprego=1 AND ia=0").fetchall():
        if tipo_de(f["titulo"]) != f["tipo"]:
            con.execute("UPDATE anuncios SET tipo=? WHERE id=?", (tipo_de(f["titulo"]), f["id"]))
    con.commit()


def poñer_detalle(con, id_: str, detalle: dict) -> None:
    con.execute("UPDATE anuncios SET detalle=? WHERE id=?", (json.dumps(detalle, ensure_ascii=False), id_))
    con.commit()


def bases_sen_ia(con, dias: int = 30) -> list[dict]:
    """Bases xa lidas con regras que a IA aínda non repasou."""
    desde = (date.today() - timedelta(days=dias)).isoformat()
    return [f for f in (dict(f) for f in con.execute(
        "SELECT * FROM anuncios WHERE emprego=1 AND detalle IS NOT NULL AND data >= ? ORDER BY data DESC", (desde,)))
        if (d := json.loads(f["detalle"])) and not d["ia"] and (d["req"] or d["pro"])]


def poñer_texto(con, id_: str, texto: str) -> None:
    con.execute("UPDATE anuncios SET extracto=? WHERE id=?", (texto, id_))
    con.commit()


def ultimos(con, dias: int) -> tuple[list[dict], dict[str, dict], dict[str, list]]:
    desde = (date.today() - timedelta(days=dias)).isoformat()
    filas = [dict(f) for f in con.execute(
        "SELECT * FROM anuncios WHERE data >= ? AND emprego=1 ORDER BY data DESC, boletin, id", (desde,))]
    resumos = {f["data"]: {"texto": f["texto"], "destacados": json.loads(f["destacados"] or "[]")}
               for f in con.execute("SELECT * FROM resumos WHERE data >= ?", (desde,))}
    fallos: dict[str, list] = {}
    for f in con.execute("SELECT * FROM fallos WHERE data >= ? ORDER BY boletin", (desde,)):
        fallos.setdefault(f["data"], []).append(f["boletin"])
    return filas, resumos, fallos


def pendentes_aviso(con, dias: int = 3) -> list[dict]:
    """Só os últimos días: ao activar as alertas non debe chegar todo o histórico xunto."""
    desde = (date.today() - timedelta(days=dias)).isoformat()
    return [dict(f) for f in con.execute(
        "SELECT * FROM anuncios WHERE notificado=0 AND data >= ? AND emprego=1 "
        "ORDER BY data, boletin", (desde,))]


def marcar_avisados(con, ids: list[str]) -> None:
    con.executemany("UPDATE anuncios SET notificado=1 WHERE id=?", [(i,) for i in ids])
    con.commit()
