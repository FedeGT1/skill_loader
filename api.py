from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from skill_loader import make_orchestrator, read_skill_info

load_dotenv()

SKILLS_DIR = Path("./skills")

app = FastAPI(
    title="Skill Loader",
    description="Pydantic AI + Azure OpenAI — testa le skill direttamente da Swagger.",
)


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class ChatRequest(BaseModel):
    user: str


class ChatResponse(BaseModel):
    skills_used: list[str]
    response: str


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/docs")


@app.get("/skills", summary="Elenca le skill disponibili")
def get_skills():
    return read_skill_info(SKILLS_DIR)


@app.post("/chat", response_model=ChatResponse, summary="Invia un messaggio all'agente")
async def chat(req: ChatRequest):
    if not SKILLS_DIR.exists():
        raise HTTPException(status_code=500, detail=f"Skills directory non trovata: {SKILLS_DIR}")

    skill_info = read_skill_info(SKILLS_DIR)
    orchestrator, used_skills = make_orchestrator(SKILLS_DIR, skill_info)
    result = await orchestrator.run(req.user)

    return ChatResponse(
        skills_used=used_skills or ["🤖 unknown"],
        response=result.output,
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api:app", host="127.0.0.1", port=8000, reload=True)
