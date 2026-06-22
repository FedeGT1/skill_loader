"""
Agent Skill Loader - Pydantic AI + Azure OpenAI

Struttura skill attesa:
  skills/
    my-skill/
      SKILL.md          ← name, description, emoji in frontmatter YAML + istruzioni nel body
      references/       ← file opzionali

Uso:
  uv run skill_loader.py --skill ./skills/traduttore --user "..."
  uv run skill_loader.py --skills-dir ./skills --user "..."   ← usa l'orchestratore
  uv run skill_loader.py --skills-dir ./skills --user "..." --dry-run
"""

import os
import re
import argparse
from pathlib import Path

from dotenv import load_dotenv
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.azure import AzureProvider
from pydantic_ai_skills import SkillsCapability

load_dotenv()


# ---------------------------------------------------------------------------
# SKILL.md helpers
# ---------------------------------------------------------------------------

def _parse_frontmatter(skill_dir: Path) -> dict:
    text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    match = re.match(r"^---\s*\n(.*?)\n---", text, re.DOTALL)
    if not match:
        return {}
    result = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            result[key.strip()] = value.strip()
    return result


def _read_skill_body(skill_dir: Path) -> str:
    text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    match = re.match(r"^---\s*\n.*?\n---\s*\n(.*)", text, re.DOTALL)
    return match.group(1).strip() if match else text.strip()


def list_discovered_skills(directories: list[str]) -> list[Path]:
    skills = []
    for d in directories:
        for entry in sorted(Path(d).iterdir()):
            if entry.is_dir() and (entry / "SKILL.md").exists():
                skills.append(entry)
    return skills


def read_skill_info(skills_dir: Path) -> list[dict]:
    """Restituisce [{folder, name, description, emoji}] per ogni skill trovata."""
    result = []
    for sp in list_discovered_skills([str(skills_dir.resolve())]):
        fm = _parse_frontmatter(sp)
        result.append({
            "folder": sp.name,
            "name":        fm.get("name", sp.name),
            "description": fm.get("description", ""),
            "emoji":       fm.get("emoji", "🤖"),
        })
    return result


# ---------------------------------------------------------------------------
# Agent factories
# ---------------------------------------------------------------------------

def _make_azure_model() -> OpenAIChatModel:
    provider = AzureProvider(
        azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
        api_key=os.getenv("AZURE_OPENAI_API_KEY"),
        api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-01"),
    )
    return OpenAIChatModel(os.getenv("AZURE_OPENAI_DEPLOYMENT"), provider=provider)


def make_agent(directories: list[str], instructions: str | None = None) -> Agent:
    """Agent con SkillsCapability — usato per modalità single-skill (--skill)."""
    return Agent(
        model=_make_azure_model(),
        instructions=instructions,
        capabilities=[SkillsCapability(directories=directories)],
    )


def make_sub_agent(skill_dir: Path) -> Agent:
    """Sub-agent specializzato su una skill: usa il body di SKILL.md come istruzioni."""
    return Agent(
        model=_make_azure_model(),
        instructions=_read_skill_body(skill_dir),
    )


def make_orchestrator(
    skills_dir: Path,
    skill_info: list[dict],
) -> tuple[Agent, list[str]]:
    """
    Crea un orchestratore che scompone la query in sub-task e li delega
    ai sub-agent giusti tramite il tool run_skill().

    Restituisce (orchestrator, used_skills).
    La lista used_skills si popola durante l'esecuzione di agent.run().
    """
    skills_description = "\n".join(
        f'- folder="{s["folder"]}"  name="{s["name"]}": {s["description"]}'
        for s in skill_info
    )
    instructions = (
        "You are an orchestrator agent. "
        "Analyse the user request, identify all required sub-tasks, "
        "call run_skill once per sub-task with the matching skill folder, "
        "then compose all partial results into a single coherent response.\n\n"
        f"Available skills:\n{skills_description}"
    )

    used: list[str] = []
    task_counter = [0]
    orchestrator = Agent(model=_make_azure_model(), instructions=instructions)

    @orchestrator.tool_plain
    async def run_skill(skill_folder: str, task: str) -> str:
        """Execute a sub-task using the skill in the given folder."""
        task_counter[0] += 1
        info = next((s for s in skill_info if s["folder"] == skill_folder), None)
        label = f"{info['emoji']} {info['name']}" if info else skill_folder
        print(f"  [task {task_counter[0]}] {label} ← {task!r}")

        if info and label not in used:
            used.append(label)

        skill_dir = skills_dir / skill_folder
        if not skill_dir.is_dir() or not (skill_dir / "SKILL.md").exists():
            return f"[error] skill folder '{skill_folder}' not found"

        result = await make_sub_agent(skill_dir).run(task)
        return result.output

    return orchestrator, used


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Agent Skill Loader - Pydantic AI + Azure OpenAI")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--skill",      help="Percorso a una singola cartella skill")
    group.add_argument("--skills-dir", help="Percorso a una cartella con più skill (usa l'orchestratore)")
    parser.add_argument("--user",      required=True, help="Messaggio utente")
    parser.add_argument("--dry-run",   action="store_true",
                        help="Mostra le skill disponibili senza chiamare l'API")
    args = parser.parse_args()

    if args.skill:
        skill_path = Path(args.skill).resolve()
        directories = [str(skill_path.parent)]
        instructions = (
            f"The user has pre-selected the skill in the '{skill_path.name}' folder. "
            "Load and use that skill to handle the request."
        )
        print(f"\nSkill: {skill_path.name}  (da {skill_path.parent})")

        if args.dry_run:
            skills = list_discovered_skills(directories)
            print(f"\n[dry-run] {len(skills)} skill disponibili:")
            for s in skills:
                print(f"  - {s.name}/")
            print(f"\n  (l'agente userà '{skill_path.name}/' tramite instructions)")
            return

        result = make_agent(directories, instructions).run_sync(args.user)
        print("\n" + "=" * 60)
        print("RISPOSTA:")
        print("=" * 60)
        print(result.output)

    else:
        skills_dir = Path(args.skills_dir).resolve()
        print(f"\nSkills directory: {skills_dir}")
        skill_info = read_skill_info(skills_dir)

        if args.dry_run:
            print(f"\n[dry-run] {len(skill_info)} skill disponibili:")
            for s in skill_info:
                print(f"  - {s['emoji']} {s['name']} (folder: {s['folder']})")
            return

        orchestrator, used_skills = make_orchestrator(skills_dir, skill_info)
        print("Eseguo l'orchestratore...\n")
        result = orchestrator.run_sync(args.user)

        if used_skills:
            print(f"Skill usate: {', '.join(used_skills)}\n")
        print("\n" + "=" * 60)
        print("RISPOSTA:")
        print("=" * 60)
        print(result.output)


if __name__ == "__main__":
    main()
