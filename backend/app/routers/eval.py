"""
Evaluation router.

POST /eval/run – runs RAGAs evaluation on the test dataset
"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.models.user import User
from app.schemas.query import EvalRequest, EvalResponse
from app.services.auth_service import require_admin
from app.services.evaluation_service import run_evaluation

router = APIRouter(prefix="/eval", tags=["Evaluation"])


@router.post(
    "/run",
    response_model=EvalResponse,
    summary="Run RAGAs evaluation (admin only)",
)
async def run_eval(
    request: EvalRequest = EvalRequest(),
    _: User = Depends(require_admin),
) -> EvalResponse:
    """
    Execute the RAGAs evaluation pipeline on the test dataset.

    Loads samples from tests/eval_dataset.json (or a custom path) and
    computes faithfulness, answer_relevancy, context_precision,
    context_recall, and answer_correctness metrics.
    """
    result = run_evaluation(dataset_path=request.dataset_path)

    return EvalResponse(
        faithfulness=result.get("faithfulness"),
        answer_relevancy=result.get("answer_relevancy"),
        context_precision=result.get("context_precision"),
        context_recall=result.get("context_recall"),
        answer_correctness=result.get("answer_correctness"),
        num_samples=result.get("num_samples", 0),
        error=result.get("error"),
    )
