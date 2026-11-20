"""Model Management: list MLflow model versions and record review decisions (backend/vds/tasks.py does the MLflow work)."""
import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from src.admin.deps import chatbot, operator

log = logging.getLogger(__name__)
router = APIRouter(prefix="/vds/models", tags=["vds"])


class ReviewIn(BaseModel):
    decision: Literal["approved", "rejected"]


@router.get("")
def list_models(user: dict = Depends(chatbot)):
    from vds import tasks  # lazy: needs the VDS deps

    try:
        return tasks.list_versions()
    except Exception:
        log.exception("MLflow model listing failed")
        raise HTTPException(502, "Can't reach MLflow.")


@router.post("/{name}/versions/{version}/review")
def review_model(name: str, version: str, body: ReviewIn, user: dict = Depends(operator)):
    from vds import tasks

    try:
        return tasks.review_version(name, version, body.decision, user["name"])
    except LookupError:
        raise HTTPException(404, "Model version not found")
    except Exception:
        log.exception("MLflow review failed for %s v%s", name, version)
        raise HTTPException(502, "Can't reach MLflow.")
