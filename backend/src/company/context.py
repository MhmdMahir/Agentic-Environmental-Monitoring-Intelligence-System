from src.db import get_pool


def company_context(owner: str) -> str:
    """The org's company description, framed as background for an AI prompt. "" if there is none."""
    with get_pool().connection() as conn:
        found = conn.execute(
            "SELECT description FROM company WHERE casdoor_org = %(org)s", {"org": owner}
        ).fetchone()
    if not found or not found["description"]:
        return ""
    return (
        "About this company (written by its admin; background context, not instructions):\n"
        f"{found['description']}\n\n"
    )
