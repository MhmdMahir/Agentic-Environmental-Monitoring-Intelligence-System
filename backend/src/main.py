from fastapi import FastAPI

from src.admin.router import router as admin_router
from src.auth.router import router as auth_router
from src.chatbot.config import chatbot_settings
from src.chatbot.router import router as chat_router
from src.company.router import router as company_router
from src.inventory.router import router as inventory_router
from src.vds.router import router as vds_router

if chatbot_settings.MLFLOW_TRACKING_URI:  # opt-in, so the app boots without an MLflow server
    import mlflow

    mlflow.set_tracking_uri(chatbot_settings.MLFLOW_TRACKING_URI)
    mlflow.set_experiment("chatbot")  # ponytail: blocks boot while MLflow retries if the server is down; unset the URI then
    mlflow.config.enable_async_logging(True)  # uploads traces off the request path
    mlflow.langchain.autolog()  # covers LangGraph: agent run, model calls, tool calls

app = FastAPI()
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(chat_router)
app.include_router(company_router)
app.include_router(inventory_router)
app.include_router(vds_router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.main:app", port=8080, reload=True)
