from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, StringConstraints

from src.admin.deps import org_admin
from src.auth.dependencies import current_user
from src.db import get_pool

router = APIRouter(prefix="/company", tags=["company"])


class DescriptionIn(BaseModel):
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


def _description(sql: str, params: dict) -> dict:
    with get_pool().connection() as conn:
        found = conn.execute(sql, params).fetchone()
    if not found:
        raise HTTPException(404, "No company for this org")
    return {"description": found["description"] or ""}


@router.get("/description")
def read_description(user: dict = Depends(current_user)):
    return _description(
        "SELECT description FROM company WHERE casdoor_org = %(org)s", {"org": user["owner"]}
    )


@router.put("/description")
def write_description(body: DescriptionIn, user: dict = Depends(org_admin)):
    return _description(
        "UPDATE company SET description = %(d)s WHERE casdoor_org = %(org)s RETURNING description",
        {"d": body.description, "org": user["owner"]},
    )
