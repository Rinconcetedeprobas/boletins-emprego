# Boletíns · Emprego público

Programa que cada día le o **BOE**, o **DOG** e os **BOP da Coruña, Lugo, Ourense e Pontevedra**,
selecciona todo o relacionado con **oposicións, prazas, bolsas e emprego público**, clasifícao
**por profesión e tipo de anuncio**, saca das bases **que requisitos piden e como son as probas**, e:

- une os anuncios dun mesmo proceso (BOP → DOG → BOE → listas → exame) para saber **ata cando se pode presentar un**;
- xera unha **páxina web interactiva** (`web/`) co que segue aberto, perfil persoal, gardados e filtros;
- envía **alertas por correo e/ou Telegram** só cos anuncios que che interesan;
- garda un **histórico** en `boletins.db`.

## En GitHub (sen PC aceso)

O ficheiro `.github/workflows/diario.yml` fai que GitHub o execute **de luns a sábado ás 08:30 e ás 12:30**
(hora de Galicia no inverno), garde o histórico en `boletins.db` e publique a páxina en
**GitHub Pages**. Para lanzalo á man: pestana **Actions → Boletíns diarios → Run workflow**.

**Configuración**
- Filtros das alertas e opcións: edita `config.exemplo.ini` no repositorio.
- Contrasinais: **Settings → Secrets and variables → Actions → New repository secret**.
  Todos son opcionais:

| Secret | Para que |
|---|---|
| `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID` | Alertas por Telegram |
| `CORREO_USUARIO`, `CORREO_CONTRASINAL`, `CORREO_PARA` | Alertas por correo (Gmail co contrasinal de aplicación) |
| `GEMINI_API_KEY` | Titulares e resumos con Gemini. Sen ela, só regras |
| `ANTHROPIC_API_KEY` | Só se se escolle Claude como provedor (de pago) |

Os secrets non se ven nunca no repositorio nin nos rexistros.

### BOP de Pontevedra

A web da Deputación de Pontevedra non responde aos servidores de GitHub, pero si a un PC normal.
`pontevedra.ps1` leo desde o teu PC, sobe só o ficheiro `pontevedra.json` e volve lanzar o programa en GitHub:

```powershell
.\pontevedra.ps1             # unha vez
.\pontevedra.ps1 -Instalar   # de luns a sábado ás 10:00
```

Precisa `git` e `gh` coa sesión iniciada. Traballa nunha copia propia (`.pontevedra/`) e recupera os últimos 12 días.

## 1. Instalación local (unha vez)

```powershell
pip install -r requirements.txt
Copy-Item config.exemplo.ini config.ini
```

Despois abre `config.ini` e axusta os filtros e as alertas. O que poñas en `config.ini`
substitúe ao de `config.exemplo.ini`; `config.ini` non se sobe nunca a GitHub.

## 2. Uso

```powershell
python main.py --abrir
```

| Opción | Que fai |
|---|---|
| `--data 2026-12-14` | Analiza outro día (o DOG só está dispoñible para o día actual) |
| `--sen-ia` | Só palabras clave (gratis, sen Claude) |
| `--sen-alertas` | Non envía correo nin Telegram |
| `--so-web` | Só rexenera a páxina co que xa está gardado |
| `--abrir` | Abre a páxina no navegador ao rematar |

## 3. Executalo cada día automaticamente

```powershell
.\instalar_tarefa.ps1            # de luns a sábado ás 09:30
.\instalar_tarefa.ps1 -Hora 08:00
```

O PC ten que estar aceso (se estaba apagado, a tarefa execútase ao acendelo).

## 4. IA: Gemini (opcional, recomendable)

Sen IA a páxina xa funciona: o posto, as prazas, a quenda e a data límite sácanse do texto con regras.
Con Gemini cada anuncio leva ademais un titular claro e un **resumo en galego**, afínanse o tipo e
o prazo, repásanse os requisitos e as probas das convocatorias galegas, e cada día ten a súa portada («O día en breve») con destacados.

1. Crea unha clave en https://aistudio.google.com/apikey
2. En GitHub: **Settings → Secrets and variables → Actions → New repository secret**, nome `GEMINI_API_KEY`.
   (No PC: variable de contorna `GEMINI_API_KEY`.)

O nivel gratuíto ten límites por minuto e por día. O programa espacia as peticións e, se se esgota a cota,
garda o feito e segue ao día seguinte, tamén cos anuncios atrasados. O modelo cámbiase en `config.exemplo.ini`.
Tamén se pode usar Claude (de pago): `provedor = claude`, `modelo = claude-opus-5-5` e `ANTHROPIC_API_KEY`.

A clave só se usa no servidor de GitHub: nunca vai na páxina. Por iso o botón «Pregúntalle a Gemini» copia a
pregunta e abre Gemini, en vez de chamar á IA desde o navegador.

## 5. Alertas

**Telegram** (o máis cómodo no móbil):
1. En Telegram fala con **@BotFather** → `/newbot` → copia o *token*.
2. Escríbelle calquera cousa ao teu bot novo.
3. Abre `https://api.telegram.org/bot<TOKEN>/getUpdates` e copia o número `chat` → `id`.
4. Pon `token`, `chat_id` e `activar = si` na sección `[telegram]`.

**Correo (Gmail)**: crea un *contrasinal de aplicación* na túa conta de Google
(Seguridade → Verificación en dous pasos → Contrasinais de aplicacións) e ponno en `[correo]`.

`config.ini` garda estes contrasinais: non o compartas.

## Ficheiros

| Ficheiro | Para que serve |
|---|---|
| `fontes.py` | Descarga de cada boletín (API do BOE, RSS do DOG e de Lugo, web da Coruña e Pontevedra, API de Ourense) |
| `clasificar.py` | Clasificación por palabras clave: emprego, tipo, categoría, prazas, prazo, grupo |
| `bases.py` | Postos, requisitos e probas das bases completas, cada un coa frase oficial da que sae |
| `presentacion.py` | Postos de cada anuncio (con profesión, acceso, estudos, sistema e contrato), entidade, zona e data límite estimada, sen IA |
| `ia.py` | Análise con Gemini ou Claude (opcional) |
| `db.py` | Base de datos SQLite |
| `alertas.py` | Correo e Telegram |
| `territorio.py` | Provincias, comarcas e concellos; compara entidades e postos entre boletíns |
| `seguimento.py` | Une os anuncios dun mesmo proceso e calcula cando remata o prazo |
| `pontevedra.py`, `pontevedra.ps1` | Levan o BOP de Pontevedra desde un PC a GitHub |
| `plantilla.html` | Deseño da páxina web |
| `estatico/` | Icona e manifesto, para instalar a páxina como aplicación |
| `main.py` | Programa principal |

## Limitacións coñecidas

- As datas límite son **estimadas** (só descontan festivos estatais): confírmaas sempre nas bases.
- O BOP de Pontevedra non responde desde os servidores de GitHub; a páxina avisa os días que non se puido ler. Soluciónase con `pontevedra.ps1`.
- Dous anuncios só se unen se o BOE cita o boletín das bases ou se entidade e posto coinciden sen dúbida; se non, quedan soltos.
- «Aínda non abriu» quere dicir que as bases xa saíron e que aínda non vimos o anuncio que abre o prazo.
- O perfil, os gardados e os estados quedan só no navegador de cada quen: non pasan dun aparello a outro.
- Se un boletín cambia o deseño da súa web, o seu lector pode deixar de funcionar
  (verase como `ERRO` na saída; os demais seguen).
- O DOG só se pode ler o mesmo día (o RSS só ten o número actual).
- Os requisitos e as probas só se poden sacar se o boletín publica as bases enteiras. Moitos anuncios do BOE e do DOG
  só remiten ás bases doutro sitio: aí sae «Non consta», agás se están na web dunha consellería (`*.xunta.gal`), onde se buscan. Sácanse automaticamente e pode faltar algún.
