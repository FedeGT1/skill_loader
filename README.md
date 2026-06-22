# Skills Loader

Micro-framework per costruire agenti AI specializzati tramite **skill folder**. Ogni skill è una cartella autonoma con istruzioni, contesto e regole per un LLM. Supporta Azure OpenAI tramite [Pydantic AI](https://ai.pydantic.dev/) e [pydantic-ai-skills](https://pypi.org/project/pydantic-ai-skills/).

## Architettura

```
query utente
    └── Orchestratore
            ├── run_skill("traduttore", task) → Sub-agent 🌍
            └── run_skill("riassuntore", task) → Sub-agent 📝
                        ↓
                risposta composta
```

- **Modalità `--skill`**: carica una singola skill, nessuna orchestrazione.
- **Modalità `--skills-dir`**: l'orchestratore analizza la query, la scompone in sub-task e delega ognuno al sub-agent specializzato. Supporta query multi-skill in un'unica chiamata.

## Struttura skill

```
skills/
  mia-skill/
    SKILL.md          ← obbligatorio
    references/       ← opzionale, file caricati on-demand
      extra.md
```

`SKILL.md` — frontmatter YAML + istruzioni nel body:

```markdown
---
name: Nome Skill
description: Descrizione breve (usata dall'orchestratore per scegliere la skill).
emoji: 🔧
---

Sei un assistente specializzato in...
Istruzioni dettagliate per il modello.
```

## Setup

**Requisiti:** Python 3.13+, [`uv`](https://docs.astral.sh/uv/)

```bash
git clone <repo>
cd skills-loader
uv sync
cp .env.example .env
```

Compila `.env`:

```env
AZURE_OPENAI_ENDPOINT=https://il-tuo-hub.openai.azure.com/
AZURE_OPENAI_API_KEY=...
AZURE_OPENAI_DEPLOYMENT=gpt-4o
AZURE_OPENAI_API_VERSION=2024-08-01-preview
```

## CLI

```bash
# Skill singola (nessuna orchestrazione)
uv run skill_loader.py --skill ./skills/traduttore --user "Traduci: il cielo è azzurro"

# Multi-skill: l'orchestratore sceglie e compone
uv run skill_loader.py --skills-dir ./skills --user "Traduci questa frase e poi riassumila"

# Dry-run: mostra le skill disponibili senza chiamare l'API
uv run skill_loader.py --skills-dir ./skills --user "..." --dry-run
```

## API REST (Swagger)

```bash
# Avvia il server
uv run fastapi dev api.py
# oppure da PyCharm: tasto ▶ su api.py
```

Apri **http://127.0.0.1:8000/docs** nel browser.

| Endpoint | Descrizione |
|----------|-------------|
| `GET /skills` | Elenca le skill disponibili |
| `POST /chat` | Invia un messaggio; l'orchestratore sceglie e combina le skill |

Esempio risposta `/chat`:

```json
{
  "skills_used": ["🌍 Traduttore IT-EN", "📝 Riassuntore"],
  "response": "..."
}
```

## Skill incluse

| Folder | Skill | Descrizione |
|--------|-------|-------------|
| `traduttore` | 🌍 Traduttore IT-EN | Traduce testi dall'italiano all'inglese |
| `riassuntore` | 📝 Riassuntore | Riassume testi estraendo i punti chiave |

## Aggiungere una skill

1. Crea `skills/mia-skill/SKILL.md` con frontmatter e istruzioni.
2. Aggiungi `emoji: 🔧` nel frontmatter (opzionale, default 🤖).
3. Verifica con dry-run: `uv run skill_loader.py --skills-dir ./skills --user "test" --dry-run`
4. L'orchestratore la rileva e la usa automaticamente.
