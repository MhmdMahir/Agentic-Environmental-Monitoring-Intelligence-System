from fastapi import FastAPI

from src.auth.router import router as auth_router

app = FastAPI()
app.include_router(auth_router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.main:app", port=8080, reload=True)
