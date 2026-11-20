from fastapi import FastAPI

from src.admin.router import router as admin_router
from src.auth.router import router as auth_router
from src.chatbot.router import router as chat_router
from src.inventory.router import router as inventory_router
from src.monitoring.router import router as monitoring_router

app = FastAPI()
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(chat_router)
app.include_router(inventory_router)
app.include_router(monitoring_router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.main:app", port=8080, reload=True)
