from fastapi import FastAPI

from app.api.device import router

app = FastAPI(title="RainGauge API")
app.include_router(router)
