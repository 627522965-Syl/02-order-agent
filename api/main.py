from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from agent.langchain_assistant import assistant_query, restaurant_location_data
from database import database
from services.delivery import get_delivery_service

app = FastAPI(title="中财国际餐厅点餐助手", version="1.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    query: str = Field(min_length=1)
    session_id: str = "session_001"


class MenuItem(BaseModel):
    id: int
    dish_name: str
    price: float
    description: str | None = None
    category: str
    spice_level: int | None = None
    flavor: str | None = None
    main_ingredients: str | None = None
    cooking_method: str | None = None
    is_vegetarian: bool
    allergens: str | None = None
    is_featured: bool
    is_available: bool


class MenuListResponse(BaseModel):
    success: bool
    menu_items: list[MenuItem]
    count: int


class ReservationItem(BaseModel):
    id: int
    num_people: int
    num_children: int
    arrival_time: str | None = None
    seat_preference: str | None = None
    main_dish_preference: str | None = None
    other_comments: str | None = None
    created_at: str | None = None


class ReservationListResponse(BaseModel):
    success: bool
    reservations: list[ReservationItem]
    count: int


class DeliveryRequest(BaseModel):
    address: str = Field(min_length=1)
    travel_mode: str = Field(default="2", description="1 骑行，2 驾车，3 直线距离")


class DeliveryResponse(BaseModel):
    success: bool
    address: str | None = None
    distance_km: float | None = None
    duration_min: int | None = None
    in_range: bool | None = None
    travel_mode: str | None = None
    message: str


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/menu/list", response_model=MenuListResponse)
def menu_list():
    rows = database.fetch_all(
        """
        SELECT id, dish_name, price, description, category, spice_level,
               flavor, main_ingredients, cooking_method, is_vegetarian,
               allergens, is_featured, is_available
        FROM menu_items
        WHERE is_available = :is_available
        ORDER BY category, dish_name
        """,
        {"is_available": 1},
    )
    return MenuListResponse(
        success=True,
        menu_items=[MenuItem(**row) for row in rows],
        count=len(rows),
    )


@app.get("/menu/featured", response_model=MenuListResponse)
def featured_menu():
    rows = database.fetch_all(
        """
        SELECT id, dish_name, price, description, category, spice_level,
               flavor, main_ingredients, cooking_method, is_vegetarian,
               allergens, is_featured, is_available
        FROM menu_items
        WHERE is_available = :is_available AND is_featured = :is_featured
        ORDER BY id
        """,
        {"is_available": 1, "is_featured": 1},
    )
    return MenuListResponse(
        success=True,
        menu_items=[MenuItem(**row) for row in rows],
        count=len(rows),
    )


@app.get("/reservation/list", response_model=ReservationListResponse)
def reservation_list(limit: int = Query(default=10, ge=1, le=100)):
    rows = database.fetch_all(
        """
        SELECT id, num_people, num_children, arrival_time, seat_preference,
               main_dish_preference, other_comments, created_at
        FROM reservation_order
        ORDER BY id DESC
        LIMIT :limit
        """,
        {"limit": limit},
    )
    return ReservationListResponse(
        success=True,
        reservations=[ReservationItem(**row) for row in rows],
        count=len(rows),
    )


@app.get("/restaurant/location")
def restaurant_location():
    return restaurant_location_data()


@app.post("/api/delivery", response_model=DeliveryResponse, response_model_exclude_none=True)
@app.post("/delivery", response_model=DeliveryResponse, include_in_schema=False, response_model_exclude_none=True)
async def delivery_endpoint(request: DeliveryRequest):
    return await get_delivery_service().check_delivery(request.address, request.travel_mode)


@app.post("/chat")
async def chat_endpoint(request: ChatRequest):
    return StreamingResponse(
        assistant_query(request.query, request.session_id),
        media_type="text/event-stream",
    )