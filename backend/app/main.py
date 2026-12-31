import os
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI


@asynccontextmanager
async def lifespan(app: FastAPI):
    data_dir = Path(os.environ.get("DATA_DIR", "./.local-data")).resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    app.state.data_dir = data_dir
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


if __name__ == "__main__":
    port = int(os.environ.get("APP_PORT", "8000"))
    if not 1 <= port <= 65535:
        raise ValueError("APP_PORT must be between 1 and 65535")
    uvicorn.run(app, host="127.0.0.1", port=port)
