"""Alertas por correo electrónico e Telegram cos anuncios novos que coinciden cos teus filtros."""
from __future__ import annotations

import html
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import requests


def _lista(valor: str) -> list[str]:
    return [x.strip().lower() for x in (valor or "").split(",") if x.strip()]


def filtrar(anuncios: list[dict], cfg) -> list[dict]:
    """Aplica os filtros da sección [alertas] do config.ini."""
    f = cfg["alertas"]
    cats, tipos, ambitos = _lista(f.get("categorias")), _lista(f.get("tipos")), _lista(f.get("ambitos"))
    claves = _lista(f.get("palabras_clave"))
    so_disc = f.getboolean("so_discapacidade", fallback=False)
    incluir_disc = f.getboolean("incluir_discapacidade_non_emprego", fallback=True)
    out = []
    for a in anuncios:
        if a["emprego"]:
            if cats and (a["categoria"] or "").lower() not in cats:
                continue
            if tipos and (a["tipo"] or "").lower() not in tipos:
                continue
        elif not (a["discapacidade"] and incluir_disc):
            continue
        if so_disc and not a["discapacidade"]:
            continue
        if ambitos and a["ambito"].lower() not in ambitos:
            continue
        texto = f"{a['titulo']} {a['organismo']} {a['resumo']}".lower()
        if claves and not any(k in texto for k in claves):
            continue
        out.append(a)
    return out


def _liña_texto(a: dict) -> str:
    extra = " · ".join(x for x in [a["tipo"], a["categoria"],
                                   f"{a['prazas']} prazas" if a["prazas"] else "",
                                   f"♿ reserva: {a['prazas_disc']}" if a["prazas_disc"] else "",
                                   f"prazo: {a['prazo']}" if a["prazo"] else ""] if x)
    return extra


def enviar_telegram(anuncios: list[dict], cfg) -> bool:
    t = cfg["telegram"]
    token, chat = t.get("token", "").strip(), t.get("chat_id", "").strip()
    if not token or not chat:
        print("  [Telegram] Falta token ou chat_id no config.ini")
        return False
    bloques, actual = [], f"<b>📰 {len(anuncios)} anuncios novos nos boletíns</b>\n"
    for a in anuncios:
        disc = "♿ " if a["discapacidade"] else ""
        item = (f"\n{disc}<b>[{html.escape(a['boletin'])}]</b> {html.escape((a.get('titular') or a['titulo'])[:220])}\n"
                f"<i>{html.escape(_liña_texto(a))}</i>\n"
                + (f"{html.escape(a['resumo'][:300])}\n" if a["resumo"] else "")
                + f"<a href=\"{html.escape(a['url_pdf'] or a['url'])}\">Ver anuncio</a>\n")
        if len(actual) + len(item) > 3900:
            bloques.append(actual)
            actual = ""
        actual += item
    bloques.append(actual)
    ok = True
    for b in bloques:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", timeout=30,
                          data={"chat_id": chat, "text": b, "parse_mode": "HTML", "disable_web_page_preview": "true"})
        if not r.ok:
            print(f"  [Telegram] Erro {r.status_code}: {r.text[:200]}")
            ok = False
    return ok


def enviar_correo(anuncios: list[dict], cfg, resumo: str = "") -> bool:
    c = cfg["correo"]
    usuario, contrasinal, para = c.get("usuario", ""), c.get("contrasinal", ""), c.get("para", "")
    if not (usuario and contrasinal and para):
        print("  [Correo] Falta usuario, contrasinal ou destinatario no config.ini")
        return False
    filas = []
    for a in anuncios:
        disc = '<span style="background:#e8f0fe;color:#1a56db;padding:1px 6px;border-radius:8px">♿ Discapacidade</span> ' if a["discapacidade"] else ""
        filas.append(
            f'<tr><td style="padding:10px;border-bottom:1px solid #eee">'
            f'<div style="font-size:12px;color:#666">{html.escape(a["boletin"])} · {html.escape(a["data"])} · {html.escape(a["organismo"][:80])}</div>'
            f'<div style="font-weight:600;margin:4px 0">{disc}{html.escape(a.get("titular") or a["titulo"])}</div>'
            f'<div style="font-size:13px;color:#444">{html.escape(_liña_texto(a))}</div>'
            + (f'<div style="font-size:13px;margin-top:4px">{html.escape(a["resumo"])}</div>' if a["resumo"] else "")
            + f'<a href="{html.escape(a["url_pdf"] or a["url"])}" style="font-size:13px">Ver anuncio</a></td></tr>')
    corpo = (f'<div style="font-family:Arial,sans-serif;max-width:720px">'
             f'<h2 style="color:#1f3a5f">Boletíns: {len(anuncios)} anuncios novos</h2>'
             + (f'<p style="background:#f5f7fa;padding:12px;border-radius:8px">{html.escape(resumo)}</p>' if resumo else "")
             + f'<table style="border-collapse:collapse;width:100%">{"".join(filas)}</table></div>')
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"Boletíns: {len(anuncios)} anuncios de emprego público/discapacidade"
    msg["From"], msg["To"] = usuario, para
    msg.attach(MIMEText(corpo, "html", "utf-8"))
    try:
        with smtplib.SMTP_SSL(c.get("servidor", "smtp.gmail.com"), c.getint("porto", 465), timeout=30) as s:
            s.login(usuario, contrasinal)
            s.sendmail(usuario, [x.strip() for x in para.split(",")], msg.as_string())
        return True
    except Exception as e:
        print(f"  [Correo] Erro: {e}")
        return False
