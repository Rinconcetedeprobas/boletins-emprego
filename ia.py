"""Capa opcional de IA (Claude): resumo, categoría e detección fina de discapacidade.

Se non hai credenciais ou falla a chamada, o programa segue coa clasificación
por palabras clave. Credenciais: `ant auth login` ou a variable ANTHROPIC_API_KEY.
"""
from __future__ import annotations

import json

from clasificar import CATEGORIAS, TIPOS

SISTEMA = """Es un asistente que analiza anuncios de boletíns oficiais españois (BOE, DOG e BOP galegos)
para unha persoa que busca emprego público e que ten especial interese na discapacidade.
Para cada anuncio recibes título, organismo, sección e un extracto do texto.
Responde sempre en galego. Sé concreto: o resumo debe dicir que posto(s), cantas prazas,
que sistema (oposición, concurso-oposición, concurso, bolsa), requisitos clave e o prazo, se aparecen.
- relevante_emprego: true se ten que ver con acceso a emprego público (convocatorias, bases, bolsas,
  listas de admitidos, tribunais, exames, resultados, nomeamentos, traslados, OEP). false para
  subvencións, contratos de obras/servizos, ordenanzas, orzamentos, etc.
- relevante_discapacidade: true se o anuncio trata de discapacidade (prazas reservadas, axudas,
  servizos, accesibilidade, dependencia ligada a discapacidade...).
- prazas_discapacidade: número de prazas reservadas a persoas con discapacidade, "Si (sen número)"
  se se menciona reserva sen cifra, ou "" se non hai.
- Usa "" cando un dato non apareza. Non inventes datos."""

ESQUEMA = {
    "type": "object",
    "properties": {
        "anuncios": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "relevante_emprego": {"type": "boolean"},
                    "relevante_discapacidade": {"type": "boolean"},
                    "tipo": {"type": "string", "enum": TIPOS + [""]},
                    "categoria": {"type": "string", "enum": CATEGORIAS + [""]},
                    "resumo": {"type": "string"},
                    "prazas": {"type": "string"},
                    "prazas_discapacidade": {"type": "string"},
                    "prazo": {"type": "string"},
                    "grupo": {"type": "string"},
                },
                "required": ["id", "relevante_emprego", "relevante_discapacidade", "tipo", "categoria",
                             "resumo", "prazas", "prazas_discapacidade", "prazo", "grupo"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["anuncios"],
    "additionalProperties": False,
}


class IA:
    def __init__(self, modelo: str):
        import anthropic  # importación aquí para que o resto funcione sen o paquete
        self.anthropic = anthropic
        self.cliente = anthropic.Anthropic()
        self.modelo = modelo
        self.activa = True

    def _pedir(self, mensaxe: str, esquema: dict | None, max_tokens: int = 16000) -> str | None:
        """Unha chamada a Claude. Devolve o texto ou None se non se puido."""
        oc = {"effort": "low"}
        if esquema:
            oc["format"] = {"type": "json_schema", "schema": esquema}
        args = dict(model=self.modelo, max_tokens=max_tokens, system=SISTEMA,
                    messages=[{"role": "user", "content": mensaxe}], output_config=oc)
        try:
            try:
                # Se un filtro de seguridade rexeita a petición, o servidor reintenta noutro modelo.
                r = self.cliente.beta.messages.create(
                    betas=["server-side-fallback-2026-07-01"], fallbacks="default", **args)
            except self.anthropic.BadRequestError:
                r = self.cliente.messages.create(**args)  # modelo sen soporte de fallbacks
        except self.anthropic.AuthenticationError:
            print("  [IA] Sen credenciais válidas: sigo só con palabras clave.")
            self.activa = False
            return None
        except self.anthropic.APIError as e:
            print(f"  [IA] Erro da API ({type(e).__name__}): sigo só con palabras clave.")
            return None
        if r.stop_reason in ("refusal", "max_tokens"):
            print(f"  [IA] Resposta incompleta ({r.stop_reason}).")
            return None
        return next((b.text for b in r.content if b.type == "text"), None)

    def analizar(self, anuncios: list[dict], textos: dict[str, str], lote: int = 8) -> None:
        """Completa/corrixe a clasificación dos anuncios (modifícaos no sitio)."""
        for i in range(0, len(anuncios), lote):
            if not self.activa:
                return
            grupo = anuncios[i:i + lote]
            bloques = []
            for a in grupo:
                bloques.append(
                    f"### id: {a['id']}\nBoletín: {a['boletin']} ({a['ambito']})\nSección: {a['seccion']}\n"
                    f"Organismo: {a['organismo']}\nTítulo: {a['titulo']}\n"
                    f"Extracto: {textos.get(a['id'], '')[:5000] or '(sen texto)'}")
            txt = self._pedir("Analiza estes anuncios:\n\n" + "\n\n".join(bloques), ESQUEMA)
            if not txt:
                continue
            try:
                res = {x["id"]: x for x in json.loads(txt)["anuncios"]}
            except (ValueError, KeyError):
                continue
            for a in grupo:
                x = res.get(a["id"])
                if not x:
                    continue
                a["emprego"] = x["relevante_emprego"]
                a["discapacidade"] = x["relevante_discapacidade"]
                for campo, clave in [("tipo", "tipo"), ("categoria", "categoria"), ("resumo", "resumo"),
                                     ("prazas", "prazas"), ("prazas_disc", "prazas_discapacidade"),
                                     ("prazo", "prazo"), ("grupo", "grupo")]:
                    if x[clave] or campo in ("prazas_disc",):
                        a[campo] = x[clave]
                if a["prazas_disc"]:
                    a["discapacidade"] = True
                a["ia"] = True
            print(f"  [IA] {min(i + lote, len(anuncios))}/{len(anuncios)} analizados")

    def resumo_do_dia(self, anuncios: list[dict], data: str) -> str:
        if not self.activa or not anuncios:
            return ""
        liñas = [f"- [{a['boletin']}] {a['categoria']} | {a['tipo']} | {a['titulo'][:200]}"
                 + (f" | Discapacidade: {a['prazas_disc']}" if a.get("prazas_disc") else "")
                 for a in anuncios[:150]]
        p = (f"Estes son os anuncios de emprego público e discapacidade publicados o {data}.\n"
             "Escribe un resumo do día en galego (máximo 180 palabras): o máis destacado primeiro "
             "(convocatorias novas con máis prazas), despois por categorías, e un parágrafo final só "
             "para o relacionado coa discapacidade. Texto plano, sen markdown.\n\n" + "\n".join(liñas))
        return self._pedir(p, None, max_tokens=4000) or ""
