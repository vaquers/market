"""Web entrypoint."""

import asyncio
import logging

import uvicorn

from src.web.app import app
from src.web.rate_updater import rate_update_loop

logging.basicConfig(level=logging.INFO)


@app.on_event("startup")
async def startup_event():
    asyncio.create_task(rate_update_loop())


if __name__ == "__main__":
    uvicorn.run("src.web.app:app", host="0.0.0.0", port=8000, reload=True)
