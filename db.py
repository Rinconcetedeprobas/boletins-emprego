"""Base de datos local (SQLite) co histórico de anuncios e resumos diarios."""
from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from pathlib import Path

CAMPOS = ["id", "boletin", "ambito", "data", "titulo", "organismo", "seccion", "url", "url_pdf",
          "emprego", "discapacidade", "tipo", "categoria", "resumo", "prazas", "prazas_disc",
          "prazo", "grupo", "ia", "extracto"]


def abrir(ruta: Path) -> sqlite3.Connection:
    con = sqlite3.connect(ruta)
    con.row_factory = sqlite3.Row
    con.executescript("""
        CREATE TABLE IF NOT EXISTS anuncios (
            id TEXT PRIMARY KEY, boletin TEXT, ambito TEXT, data TEXT, titulo TEXT, organismo TEXT,
            seccion TEXT, url TEXT, url_pdf TEXT, emprego INTEGER, discapacidade INTEGER, tipo TEXT,
            categoria TEXT, resumo TEXT, prazas TEXT, prazas_disc TEXT, prazo TEXT, grupo TEXT,
            ia INTEGER, notificado INTEGER DEFAULT 0, creado TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE INDEX IF NOT EXISTS ix_data ON anuncios(data);
        CREATE TABLE IF NOT EXISTS resumos (data TEXT PRIMARY KEY, texto TEXT);
    """)
    columnas = {f["name"] for f in con.execute("PRAGMA table_info(anuncios)")}
    if "extracto" not in columnas:  # bases de datos creadas con versións anteriores
        con.execute("ALTER TABLE anuncios ADD COLUMN extracto TEXT")
    return con


TIPOS_A_RESUMIR = ("Convocatoria / bases", "Bolsa de emprego", "Oferta de emprego público (OEP)")


def para_resumir(con, data: str, todos: bool = False) -> list[dict]:
    """Anuncios dun día que aínda non teñen resumo (por defecto só convocatorias, bolsas e OEP)."""
    sql = "SELECT id, boletin, organismo, titulo, tipo, categoria, prazas, prazas_disc, prazo, extracto " \
          "FROM anuncios WHERE data=? AND (resumo IS NULL OR resumo='')"
    filas = [dict(f) for f in con.execute(sql, (data,))]
    return filas if todos else [f for f in filas if f["tipo"] in TIPOS_A_RESUMIR or (f["prazas_disc"] and f["tipo"])]


def poñer_resumos(con, resumos: dict[str, str]) -> int:
    n = 0
    for id_, txt in resumos.items():
        if txt.strip():
            n += con.execute("UPDATE anuncios SET resumo=?, ia=1 WHERE id=?", (txt.strip(), id_)).rowcount
    con.commit()
    return n


def gardar(con: sqlite3.Connection, anuncios: list[dict]) -> int:
    """Garda só os anuncios de emprego ou discapacidade. Devolve cantos son novos."""
    novos = 0
    for a in anuncios:
        if not (a.get("emprego") or a.get("discapacidade")):
            continue
        existe = con.execute("SELECT ia FROM anuncios WHERE id=?", (a["id"],)).fetchone()
        if existe and existe["ia"] and not a.get("ia"):
            continue  # non pisar unha análise con IA por unha só de palabras clave
        vals = [int(a[c]) if c in ("emprego", "discapacidade", "ia") else a.get(c, "") for c in CAMPOS]
        if existe:
            con.execute(f"UPDATE anuncios SET {', '.join(c + '=?' for c in CAMPOS[1:])} WHERE id=?",
                        vals[1:] + [a["id"]])
        else:
            con.execute(f"INSERT INTO anuncios ({', '.join(CAMPOS)}) VALUES ({', '.join('?' * len(CAMPOS))})", vals)
            novos += 1
    con.commit()
    return novos


def gardar_resumo(con, data: str, texto: str) -> None:
    if texto:
        con.execute("INSERT OR REPLACE INTO resumos VALUES (?, ?)", (data, texto))
        con.commit()


def ultimos(con, dias: int) -> tuple[list[dict], dict[str, str]]:
    desde = (date.today() - timedelta(days=dias)).isoformat()
    filas = [dict(f) for f in con.execute(
        "SELECT * FROM anuncios WHERE data >= ? ORDER BY data DESC, boletin, id", (desde,))]
    resumos = {f["data"]: f["texto"] for f in con.execute("SELECT * FROM resumos WHERE data >= ?", (desde,))}
    return filas, resumos


def pendentes_aviso(con) -> list[dict]:
    return [dict(f) for f in con.execute("SELECT * FROM anuncios WHERE notificado=0 ORDER BY data, boletin")]


def marcar_avisados(con, ids: list[str]) -> None:
    con.executemany("UPDATE anuncios SET notificado=1 WHERE id=?", [(i,) for i in ids])
    con.commit()
