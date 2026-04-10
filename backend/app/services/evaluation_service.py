"""
RAGAs evaluation service.

Loads a test dataset from tests/eval_dataset.json and runs the following
RAGAs metrics:
  - faithfulness
  - answer_relevancy
  - context_precision
  - context_recall
  - answer_correctness
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

DEFAULT_DATASET_PATH = Path(__file__).parent.parent.parent / "tests" / "eval_dataset.json"


# Dataset loader
def load_eval_dataset(dataset_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Load evaluation samples from a JSON file.

    Expected format:
    [
      {
        "question": "...",
        "answer": "...",
        "contexts": ["chunk1", "chunk2"],
        "ground_truth": "..."
      },
      ...
    ]
    """
    path = Path(dataset_path) if dataset_path else DEFAULT_DATASET_PATH

    if not path.exists():
        logger.warning("Eval dataset not found at %s. Using empty dataset.", path)
        return []

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError(f"Eval dataset must be a JSON array, got {type(data)}")

    return data


# RAGAs evaluation runner

def run_evaluation(dataset_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Run RAGAs evaluation on the test dataset.

    Returns a dict with metric scores and sample count.
    On any error (e.g. no OpenAI key, empty dataset), returns a dict
    with an 'error' key instead of raising.
    """
    try:
        from datasets import Dataset
        from ragas import evaluate
        from ragas.metrics import (
            answer_correctness,
            answer_relevancy,
            context_precision,
            context_recall,
            faithfulness,
        )
        from langchain_groq import ChatGroq
        from langchain_community.embeddings import HuggingFaceEmbeddings
        from ragas.llms import LangchainLLMWrapper
        from ragas.embeddings import LangchainEmbeddingsWrapper
        from app.config import settings

    except ImportError as exc:
        return {"error": f"Missing dependency: {exc}", "num_samples": 0}

    samples = load_eval_dataset(dataset_path)
    if not samples:
        return {
            "error": "No evaluation samples found. Please add samples to tests/eval_dataset.json.",
            "num_samples": 0,
        }

    # Build HuggingFace Dataset
    try:
        hf_dataset = Dataset.from_list(
            [
                {
                    "question": s["question"],
                    "answer": s["answer"],
                    "contexts": s["contexts"],
                    "ground_truth": s.get("ground_truth", ""),
                }
                for s in samples
            ]
        )
    except Exception as exc:
        return {"error": f"Dataset build error: {exc}", "num_samples": 0}

    # Configure RAGAs LLM and embeddings
    try:
        llm = ChatGroq(
            model="llama-3.3-70b-versatile",
            groq_api_key=settings.GROQ_API_KEY,
            temperature=0,
        )
        embeddings = HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2",
        )
        ragas_llm = LangchainLLMWrapper(llm)
        ragas_embeddings = LangchainEmbeddingsWrapper(embeddings)

        metrics = [
            faithfulness,
            answer_relevancy,
            context_precision,
            context_recall,
            answer_correctness,
        ]
        for metric in metrics:
            if hasattr(metric, "llm"):
                metric.llm = ragas_llm
            if hasattr(metric, "embeddings"):
                metric.embeddings = ragas_embeddings

        result = evaluate(hf_dataset, metrics=metrics)

        scores = result.to_pandas().mean(numeric_only=True).to_dict()

        return {
            "faithfulness": round(float(scores.get("faithfulness", 0.0)), 4),
            "answer_relevancy": round(float(scores.get("answer_relevancy", 0.0)), 4),
            "context_precision": round(float(scores.get("context_precision", 0.0)), 4),
            "context_recall": round(float(scores.get("context_recall", 0.0)), 4),
            "answer_correctness": round(float(scores.get("answer_correctness", 0.0)), 4),
            "num_samples": len(samples),
        }

    except Exception as exc:
        logger.error("RAGAs evaluation error: %s", exc, exc_info=True)
        return {"error": str(exc), "num_samples": len(samples)}
