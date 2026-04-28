"""FastAPI application for the code judge system."""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from core.cache import ResultCache
from core.config import get_config
from core.models import EvaluationReport, Submission
from core.orchestrator import Orchestrator
from core.problems import load_problem, list_problems
from execution.sandbox import Sandbox
from execution.static_checks import StaticAnalyzer
from judge.judge import Judge
from judge.llm_client import AnthropicLLMClient

# Global instances
orchestrator: Orchestrator | None = None
config = get_config()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize resources on startup, clean up on shutdown."""
    global orchestrator

    # Startup
    api_key = os.getenv("ANTHROPIC_API_KEY") or config.anthropic_api_key
    llm_client = AnthropicLLMClient(api_key=api_key, model=config.llm_model)
    judge = Judge(llm_client)
    sandbox = Sandbox()
    cache = ResultCache(config.cache_db_path)
    static_analyzer = StaticAnalyzer()

    orchestrator = Orchestrator(
        sandbox=sandbox,
        judge=judge,
        cache=cache,
        static_analyzer=static_analyzer,
    )

    yield

    # Cleanup (if needed)


app = FastAPI(
    title="Code Judge API",
    description="LLM-as-Judge code evaluation system",
    version="0.1.0",
    lifespan=lifespan,
)


# Request/response models
class ProblemSummary(BaseModel):
    """Summary of a problem."""
    id: str
    title: str
    difficulty: str


class EvaluateRequest(BaseModel):
    """Request to evaluate code."""
    problem_id: str
    language: str
    code: str
    source: str = "user"


@app.get("/health")
async def health() -> dict:
    """Health check endpoint."""
    return {"status": "ok"}


@app.get("/problems")
async def get_problems() -> list[ProblemSummary]:
    """List all available problems."""
    try:
        problems = list_problems()
        return [
            ProblemSummary(id=p.id, title=p.title, difficulty=p.difficulty)
            for p in problems
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/problems/{problem_id}")
async def get_problem(problem_id: str):
    """Get full problem details."""
    try:
        problem = load_problem(problem_id)
        return {
            "id": problem.id,
            "title": problem.title,
            "difficulty": problem.difficulty,
            "statement": problem.statement,
            "test_count": len(problem.tests),
            "tests": [
                {
                    "name": t.name,
                    "input": t.input,
                    "expected": t.expected,
                    "timeout_ms": t.timeout_ms,
                }
                for t in problem.tests
            ],
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/evaluate")
async def evaluate(request: EvaluateRequest) -> EvaluationReport:
    """Evaluate code submission."""
    if not orchestrator:
        raise HTTPException(status_code=500, detail="Orchestrator not initialized")

    try:
        # Load problem
        problem = load_problem(request.problem_id)

        # Create submission
        submission = Submission(
            problem_id=request.problem_id,
            language=request.language,
            code=request.code,
            source=request.source,
        )

        # Evaluate
        report = await orchestrator.evaluate(submission, problem)
        return report

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/results/{cache_key}")
async def get_result(cache_key: str) -> EvaluationReport | None:
    """Get cached evaluation result."""
    if not orchestrator:
        raise HTTPException(status_code=500, detail="Orchestrator not initialized")

    try:
        result = orchestrator.cache.get(cache_key)
        if result:
            return result
        raise HTTPException(status_code=404, detail="Result not found")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
