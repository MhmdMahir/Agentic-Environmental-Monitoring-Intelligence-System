from fastapi import FastAPI

from src.admin.router import router as admin_router
from src.auth.router import router as auth_router

app = FastAPI()
app.include_router(auth_router)
app.include_router(admin_router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.main:app", port=8080, reload=True)
