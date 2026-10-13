from fastapi import APIRouter, Depends
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field

from src.auth.dependencies import current_user
from src.chatbot.tools import get_database_schema

router = APIRouter(prefix="/chat", tags=["chat"])

MAX_STEPS = 5  # model <-> tool round trips before giving up


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


def _model():
    # Imported lazily: the model needs GOOGLE_API_KEY, which shouldn't be required just to boot the app.
    from src.chatbot.model import model_with_tools

    return model_with_tools


@router.post("")
def chat(body: ChatIn, _user: dict = Depends(current_user)):
    model = _model()
    messages = [HumanMessage(body.message)]
    for _ in range(MAX_STEPS):
        reply = model.invoke(messages)
        messages.append(reply)
        if not reply.tool_calls:
            break
        for call in reply.tool_calls:
            messages.append(get_database_schema.invoke(call))
    return {"reply": reply.text}
