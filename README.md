# Skills Loader

Micro-framework per costruire agenti AI specializzati tramite **skill folder**: cartelle autonome che contengono istruzioni, contesto e regole per un LLM. Supporta Azure OpenAI.

## Come funziona

Ogni skill è una cartella con un file `SKILL.md` e una cartella opzionale `references/`. Il loader costruisce il system prompt applicando **progressive disclosure**: carica il contesto in modo incrementale, solo quando serve.

```
skills/
  traduttore/
    SKILL.md
    references/
      style.md
  riassuntore/
    SKILL.md
    references/
      lunghezza.md
```

### Livelli di progressive disclosure

| Livello | Cosa viene caricato | Quando |
|---------|--------------------|----|
| 1 | `name` + `description` dal frontmatter | Sempre |
| 2 | Body completo di `SKILL.md` | Sempre |
| 3 | File in `references/` | Solo se una keyword del nome file appare nel messaggio utente |

## Setup

**Requisiti:** Python 3.13+, [`uv`](https://docs.astral.sh/uv/)

```bash
git clone <repo>
cd skills-loader
uv sync
cp .env.example .env
```

Compila `.env` con le credenziali Azure OpenAI:

```env
AZURE_OPENAI_ENDPOINT=https://il-tuo-hub.openai.azure.com/
AZURE_OPENAI_API_KEY=...
AZURE_OPENAI_DEPLOYMENT=gpt-4o
AZURE_OPENAI_API_VERSION=2024-08-01-preview
```

## Utilizzo

### Skill singola

Punta direttamente a una cartella skill:

```bash
uv run skill_loader.py --skill ./skills/traduttore --user "Traduci: il cielo è azzurro"
```

### Selezione automatica tra più skill

Il loader fa una prima chiamata leggera all'LLM per scegliere la skill più adatta, poi esegue la chiamata principale con il contesto completo:

```bash
uv run skill_loader.py --skills-dir ./skills --user "Riassumi questo articolo: ..."
```

### Dry-run

Stampa il system prompt senza chiamare l'API. Utile per sviluppare e debuggare nuove skill:

```bash
uv run skill_loader.py --skills-dir ./skills --user "il tuo messaggio" --dry-run
```

## Creare una nuova skill

1. Crea una cartella in `skills/`:

```
skills/
  mia-skill/
    SKILL.md
    references/      ← opzionale
      extra.md
```

2. Scrivi `SKILL.md` con frontmatter YAML e istruzioni nel body:

```markdown
---
name: Nome Skill
description: Descrizione breve usata dal router per scegliere la skill giusta.
---

Sei un assistente specializzato in...
Istruzioni dettagliate per il modello.

Per regole aggiuntive consulta: [regole](references/extra.md)
```

3. I link a `references/` devono usare il formato `[testo](references/nomefile.md)`. Il file viene caricato automaticamente se una keyword del nome file appare nel messaggio utente.

4. Testa con dry-run prima di fare chiamate reali:

```bash
uv run skill_loader.py --skill ./skills/mia-skill --user "messaggio di prova" --dry-run
```

## Skill incluse

| Skill | Descrizione |
|-------|-------------|
| `traduttore` | Traduce testi dall'italiano all'inglese |
| `riassuntore` | Riassume testi estraendo i punti chiave in bullet list |
