from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessage
from pydantic import BaseModel, Field

from src.admin.deps import chatbot
from src.chatbot.tools import ChatContext

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    # The browser makes a new one per page load, so each load starts a fresh conversation.
    # Empty = the user's old single thread.
    chat_id: str = Field(default="", max_length=64, pattern=r"^[\w-]*$")


def _config(body: ChatIn, user: dict) -> dict:
    # Prefixed with the user, so a chat_id can never reach another user's history.
    thread = f"{user['owner']}/{user['name']}" + (f"/{body.chat_id}" if body.chat_id else "")
    return {"configurable": {"thread_id": thread}}


def _agent():
    # Imported lazily: the agent needs OPENROUTER_API_KEY and Postgres,
    # which shouldn't be required just to boot the app.
    from src.chatbot.model import get_agent

    return get_agent()


@router.post("")
def chat(body: ChatIn, user: dict = Depends(chatbot)):
    config = _config(body, user)  # the checkpointer replays earlier turns of this thread
    ctx = ChatContext(owner=user["owner"], name=user["name"])
    result = _agent().invoke({"messages": [("user", body.message)]}, config, context=ctx)
    return {"reply": result["messages"][-1].text}


@router.post("/stream")
def chat_stream(body: ChatIn, user: dict = Depends(chatbot)):
    # Same threads as /chat. Streams only the reply text.
    config = _config(body, user)
    ctx = ChatContext(owner=user["owner"], name=user["name"])
    stream = _agent().stream(
        {"messages": [("user", body.message)]},
        config,
        context=ctx,
        stream_mode="messages",
        version="v2",
    )

    def text():
        for part in stream:
            # This stream also replays ToolMessages, whose .text is the raw tool JSON,
            # so keep model output only.
            token = part["data"][0]
            if isinstance(token, AIMessage) and token.text:
                yield token.text

    return StreamingResponse(text(), media_type="text/plain")
