from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessage
from pydantic import BaseModel, Field

from src.auth.dependencies import current_user
from src.chatbot.tools import ChatContext

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


def _agent():
    # Imported lazily: the agent needs GOOGLE_API_KEY and Postgres, which shouldn't be required just to boot the app.
    from src.chatbot.model import get_agent

    return get_agent()


@router.post("")
def chat(body: ChatIn, user: dict = Depends(current_user)):
    # One conversation per user; the checkpointer replays earlier turns for this thread_id.
    config = {"configurable": {"thread_id": f"{user['owner']}/{user['name']}"}}
    ctx = ChatContext(owner=user["owner"], name=user["name"])
    result = _agent().invoke({"messages": [("user", body.message)]}, config, context=ctx)
    return {"reply": result["messages"][-1].text}


@router.post("/stream")
def chat_stream(body: ChatIn, user: dict = Depends(current_user)):
    # Same thread as /chat. Streams only the reply text.
    config = {"configurable": {"thread_id": f"{user['owner']}/{user['name']}"}}
    ctx = ChatContext(owner=user["owner"], name=user["name"])
    stream = _agent().stream(
        {"messages": [("user", body.message)]}, config, context=ctx, stream_mode="messages", version="v2"
    )

    def text():
        for part in stream:
            # This stream also replays ToolMessages, whose .text is the raw tool JSON, so keep model output only.
            token = part["data"][0]
            if isinstance(token, AIMessage) and token.text:
                yield token.text

    return StreamingResponse(text(), media_type="text/plain")
