"""
Agent Skill Loader - Azure OpenAI
Carica una skill folder (formato open standard) e la usa con Azure OpenAI.

Struttura skill attesa:
  my-skill/
    SKILL.md          ← istruzioni principali (con frontmatter YAML)
    references/       ← file opzionali caricati on-demand
      extra.md
      rules.md

Uso:
  pip install openai pyyaml python-dotenv
  python skill_loader.py --skill ./my-skill --user "analizza questo dato: ..."
  python skill_loader.py --skills-dir ./skills --user "analizza questo dato: ..."
"""

import os
import re
import argparse
from pathlib import Path

import yaml
from dotenv import load_dotenv
from openai import AzureOpenAI

load_dotenv()

AZURE_ENDPOINT    = os.getenv("AZURE_OPENAI_ENDPOINT")
AZURE_API_KEY     = os.getenv("AZURE_OPENAI_API_KEY")
AZURE_DEPLOYMENT  = os.getenv("AZURE_OPENAI_DEPLOYMENT")
AZURE_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-01")


# ---------------------------------------------------------------------------
# Skill Loader
# ---------------------------------------------------------------------------

def parse_skill_md(skill_dir: Path) -> dict:
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        raise FileNotFoundError(f"SKILL.md non trovato in {skill_dir}")

    raw = skill_md.read_text(encoding="utf-8")

    frontmatter = {}
    body = raw
    fm_match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)", raw, re.DOTALL)
    if fm_match:
        frontmatter = yaml.safe_load(fm_match.group(1)) or {}
        body = fm_match.group(2).strip()

    return {
        "name":        frontmatter.get("name", skill_dir.name),
        "description": frontmatter.get("description", ""),
        "body":        body,
        "skill_dir":   skill_dir,
    }


def discover_skills(skills_dir: Path) -> list[dict]:
    skills = []
    for entry in sorted(skills_dir.iterdir()):
        if entry.is_dir() and (entry / "SKILL.md").exists():
            skills.append(parse_skill_md(entry))
    if not skills:
        raise ValueError(f"Nessuna skill trovata in {skills_dir}")
    return skills


def load_reference(skill_dir: Path, ref_path: str) -> str:
    full_path = skill_dir / ref_path
    if full_path.exists():
        print(f"  [progressive disclosure] carico riferimento: {ref_path}")
        return full_path.read_text(encoding="utf-8")
    else:
        print(f"  [warn] riferimento non trovato: {ref_path}")
        return ""


def extract_references_from_body(body: str) -> list[str]:
    return re.findall(r'\(references/([^\)]+)\)', body)


def build_system_prompt(skill: dict, user_message: str) -> str:
    header = (
        f"## Skill attiva: {skill['name']}\n"
        f"{skill['description']}\n\n"
    )

    body = skill["body"]

    references_in_body = extract_references_from_body(body)
    extra_context = ""
    for ref_file in references_in_body:
        keyword = Path(ref_file).stem.replace("_", " ").replace("-", " ")
        if any(word in user_message.lower() for word in keyword.split()):
            content = load_reference(skill["skill_dir"], f"references/{ref_file}")
            if content:
                extra_context += f"\n\n### Riferimento: {ref_file}\n{content}"

    return header + body + extra_context


# ---------------------------------------------------------------------------
# Azure OpenAI calls
# ---------------------------------------------------------------------------

def get_client() -> AzureOpenAI:
    return AzureOpenAI(
        azure_endpoint=AZURE_ENDPOINT,
        api_key=AZURE_API_KEY,
        api_version=AZURE_API_VERSION,
    )


def select_skill(skills: list[dict], user_message: str) -> dict:
    """Prima chiamata LLM: sceglie la skill più adatta basandosi su name+description."""
    skills_list = "\n".join(
        f"- {s['name']}: {s['description']}" for s in skills
    )
    system = (
        "Sei un router di skill. Hai a disposizione le seguenti skill:\n\n"
        f"{skills_list}\n\n"
        "Rispondi con il nome ESATTO della skill più adatta al messaggio dell'utente. "
        "Nient'altro: solo il nome, senza punteggiatura."
    )

    response = get_client().chat.completions.create(
        model=AZURE_DEPLOYMENT,
        messages=[
            {"role": "system", "content": system},
            {"role": "user",   "content": user_message},
        ],
        temperature=0,
        max_tokens=32,
    )

    chosen_name = response.choices[0].message.content.strip()
    print(f"  [skill router] skill scelta: '{chosen_name}'")

    for skill in skills:
        if skill["name"].lower() == chosen_name.lower():
            return skill

    # fallback: prima skill della lista
    print(f"  [warn] skill '{chosen_name}' non trovata, uso la prima disponibile")
    return skills[0]


def call_azure_openai(system_prompt: str, user_message: str) -> str:
    response = get_client().chat.completions.create(
        model=AZURE_DEPLOYMENT,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_message},
        ],
        temperature=0.2,
    )
    return response.choices[0].message.content


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Agent Skill Loader - Azure OpenAI")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--skill",       help="Percorso a una singola cartella skill")
    group.add_argument("--skills-dir",  help="Percorso a una cartella con più skill")
    parser.add_argument("--user",       required=True, help="Messaggio utente")
    parser.add_argument("--dry-run",    action="store_true",
                        help="Stampa il system prompt senza chiamare l'API")
    args = parser.parse_args()

    if args.skill:
        skill_dir = Path(args.skill).resolve()
        print(f"\n📂 Carico skill da: {skill_dir}")
        skill = parse_skill_md(skill_dir)
        print(f"✅ Skill trovata: '{skill['name']}'")
        print(f"   Descrizione: {skill['description']}\n")
    else:
        skills_dir = Path(args.skills_dir).resolve()
        print(f"\n📂 Scopro skill in: {skills_dir}")
        skills = discover_skills(skills_dir)
        print(f"✅ {len(skills)} skill trovate: {[s['name'] for s in skills]}\n")

        if args.dry_run:
            # In dry-run mostra tutte le skill senza chiamare l'API per il routing
            print("  [dry-run] skip routing, uso la prima skill disponibile")
            skill = skills[0]
        else:
            print("🔀 Seleziono la skill più adatta...")
            skill = select_skill(skills, args.user)

        print(f"✅ Skill selezionata: '{skill['name']}'\n")

    system_prompt = build_system_prompt(skill, args.user)

    if args.dry_run:
        print("=" * 60)
        print("SYSTEM PROMPT (dry-run):")
        print("=" * 60)
        print(system_prompt)
        return

    print("🔁 Chiamo Azure OpenAI...")
    response = call_azure_openai(system_prompt, args.user)

    print("\n" + "=" * 60)
    print("RISPOSTA:")
    print("=" * 60)
    print(response)


if __name__ == "__main__":
    main()
