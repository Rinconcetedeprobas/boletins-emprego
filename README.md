# Boletíns · Emprego público e discapacidade

Programa que cada día le o **BOE**, o **DOG** e os **BOP da Coruña, Lugo, Ourense e Pontevedra**,
selecciona todo o relacionado con **oposicións, prazas, bolsas e emprego público**, clasifícao
**por profesión e tipo de anuncio**, destaca o relacionado coa **discapacidade** (prazas reservadas,
axudas, convenios…), e:

- xera unha **páxina web interactiva** (`web/index.html`) con buscador e filtros;
- envía **alertas por correo e/ou Telegram** só cos anuncios que che interesan;
- garda un **histórico** en `boletins.db`.

## En GitHub (sen PC aceso)

O ficheiro `.github/workflows/diario.yml` fai que GitHub o execute **de luns a sábado ás 08:30**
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
| `ANTHROPIC_API_KEY` | Resumos con IA (de pago, pola API). Sen ela, só palabras clave |

Os secrets non se ven nunca no repositorio nin nos rexistros.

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

## 4. IA (opcional, recomendable)

Sen IA o programa funciona con palabras clave. Coa IA (Claude) cada anuncio leva ademais un
**resumo en galego**, a clasificación é máis fina, extráense mellor as prazas reservadas por
discapacidade e o prazo, e xérase un **resumo do día**.

Credenciais (unha das dúas):
1. `ant auth login` (CLI de Anthropic, inicio de sesión no navegador), ou
2. unha clave de API de console.anthropic.com na variable de contorno `ANTHROPIC_API_KEY`.

Custo aproximado (~60–100 anuncios relevantes ao día):
- `claude-opus-5-5` (por defecto, máis preciso): arredor de 0,50–1 $ ao día.
- `claude-haiku-5-5` (cámbiao en `config.ini`): uns céntimos ao mes.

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
| `clasificar.py` | Clasificación por palabras clave: emprego, discapacidade, tipo, categoría, prazas, prazo, grupo |
| `ia.py` | Análise con Claude (opcional) |
| `db.py` | Base de datos SQLite |
| `alertas.py` | Correo e Telegram |
| `plantilla.html` | Deseño da páxina web |
| `main.py` | Programa principal |

## Limitacións coñecidas

- Se un boletín cambia o deseño da súa web, o seu lector pode deixar de funcionar
  (verase como `ERRO` na saída; os demais seguen).
- O DOG só se pode ler o mesmo día (o RSS só ten o número actual).
- Sen IA, a detección de prazas reservadas depende de como estea redactado o anuncio.
