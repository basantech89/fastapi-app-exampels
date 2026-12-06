from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.staticfiles import StaticFiles

from app.dependencies.database import create_db
from app.routers import general, rooms

openapi_tags = [
  {
    "name": "rooms",
    "description": "Operations with **rooms** (a 4-wall _space_ that can be slept in)",
  }
]


@asynccontextmanager
async def lifespan(app: FastAPI):
  create_db()
  yield


def log_request(request: Request):
  print(f"{request.method} / {request.url.path}")


app = FastAPI(
  lifespan=lifespan,
  dependencies=[Depends(log_request)],
  title="Rent a Room API",
  description="Book a stay in a house or room",
  version="1.0.0",
  contact={"name": "Boris Enterprise LTD", "email": "boris@example.com"},
  openapi_tags=openapi_tags,
)

# http://127.0.0.1:8000/public/faq.pdf
app.mount("/public", StaticFiles(directory="assets"), name="assets")

app.include_router(general.router)
# app.include_router(rooms.router)
app.include_router(rooms.router, prefix="/rooms", tags=["rooms"])
