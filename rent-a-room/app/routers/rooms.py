from typing import Annotated, TypedDict

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from pydantic import (
  AfterValidator,
  BaseModel,
  Field,
  StringConstraints,
  field_validator,
)
from sqlmodel import col, select

from app.dependencies.database import SessionDep
from app.models.room import Room, RoomBase, RoomPublic, RoomUpdate

# router = APIRouter(prefix="/rooms", tags=["rooms"])
router = APIRouter()
# router = APIRouter(dependencies=[Depends(check_maintenance_mode)])

MAINTENANCE_MODE = False


def check_maintenance_mode():
  if MAINTENANCE_MODE:
    raise HTTPException(
      status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
      detail="Service is under maintenance, try again later.",
    )


class RoomDict(TypedDict):
  id: int
  name: str
  price_per_night: int
  bedrooms: int
  bathrooms: float


class RoomQueryParams(BaseModel):
  max_price: int | None = Field(
    default=None, ge=10, le=10_000, examples=[100, 2000, 10_000]
  )
  search: Annotated[str | None, StringConstraints(to_lower=True)] = Field(
    default=None,
    min_length=3,
    max_length=10,
    title="Search term",
    description="Provide a keyword to look for within room's title",
    examples=["sunny", "bedroom", "house"],
  )
  limit: int = Field(default=10, ge=1, le=100)
  offset: int = Field(default=0, ge=0)

  @field_validator("search")
  @classmethod
  def fail_if_funny(cls, search: str):
    if "lol" in search:
      raise ValueError("No funny business allowed.")

    return search


@router.get(
  "/",
  status_code=status.HTTP_200_OK,
  summary="List all available rooms",
  description="Return all rooms. Supports filtering by price and search term.",
  response_description="A list of rooms matching the filter criteria.",
  response_model=list[RoomPublic],
)
def get_rooms(session: SessionDep, params: Annotated[RoomQueryParams, Query()]):
  statement = select(Room)
  # statement = select(Room).limit(10).offset(10).order_by(desc(col(Room.id)))

  if params.max_price:
    statement = statement.where(Room.price_per_night <= params.max_price)

  if params.search:
    # statement = statement.where(func.lower(Room.name).contains(params.search))
    statement = statement.where(col(Room.name).ilike(f"%{params.search}%"))

  statement = statement.limit(params.limit).offset(params.offset).order_by(col(Room.id))
  return session.exec(statement).all()


@router.post(
  "/",
  status_code=status.HTTP_201_CREATED,
  response_model=RoomPublic,
  # response_model will take precedence, Python will tae validated_room, and make sure that it confirms to the
  # response_model shape, even if the validated_room contain more than what's defined in the response_model,
  # Python will return only what's defined in response_model
  dependencies=[Depends(check_maintenance_mode)],
)
# Python will strip any additional property on the room if it doesn't match the Pydantic base model RoomBase
def create_room(session: SessionDep, room: RoomBase) -> Room:
  validated_room = Room.model_validate(room)
  session.add(validated_room)
  session.commit()
  session.refresh(validated_room)  # to update validated_room with the id field

  return validated_room


def fail_if_funny(search: str):
  if "lol" in search:
    raise ValueError("No funny business allowed.")

  return search


SearchQuery = Annotated[
  str | None,
  Query(
    min_length=3,
    max_length=10,
    title="Search term",
    description="Provide a keyword to look for within room's title",
  ),
  AfterValidator(fail_if_funny),
]

RoomId = Annotated[int, Path(ge=1, description="The id of the room to fetch")]


def get_room_or_404(session: SessionDep, room_id: RoomId):
  room = session.get(Room, room_id)
  if not room:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found")

  return room


RoomDep = Annotated[Room, Depends(get_room_or_404)]


@router.get("/mansions", deprecated=True)
def get_rooms(
  max_price: Annotated[int | None, Query(ge=10, le=10_000)] = None,
  search: SearchQuery = None,
):
  return [
    room
    for room in []
    if (search == None or search.casefold() in room["name"].casefold())
    and (max_price == None or room["price_per_night"] <= max_price)
  ]


@router.get("/{room_id}", response_model=RoomPublic)
def get_room(room: RoomDep):
  return room


@router.patch(
  "/{room_id}",
  response_model=RoomPublic,
  dependencies=[Depends(check_maintenance_mode)],
)
def update_room(session: SessionDep, room: RoomDep, room_payload: RoomUpdate):
  room_filtered = room_payload.model_dump(exclude_unset=True)
  room.sqlmodel_update(room_filtered)
  session.add(room)
  session.commit()
  session.refresh(
    room
  )  # optional but not necessary, make sure that the room is completely up to date with the room_payload
  return room


@router.delete(
  "/{room_id}",
  response_model=RoomPublic,
  dependencies=[Depends(check_maintenance_mode)],
)
def delete_room(session: SessionDep, room: RoomDep):
  session.delete(room)
  session.commit()
  # session.refresh here will cause error bcoz the room object no longer has a complementary row within the room table
  # after we issue the delete statement to the SQL, there's nothing tgo refresh
  return room
