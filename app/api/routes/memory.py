from fastapi import APIRouter
from app.schemas.memory import MessageIn, MessageOut, AddResult
from app.services.memory import Memory


memory = Memory()
router = APIRouter(prefix="/memory")

@router.get("/all")
def get_all_messages() -> list[MessageOut]:
    return memory.get_all()

@router.get("/recent")
def get_recent_messages(n: int = 5) -> list[MessageOut]:
    return memory.get_recent(n)

@router.post("/add",response_model=AddResult)
def add_exchange(message: MessageIn) -> AddResult:
    added = memory.add_exchange(message.user,message.assistant)
    return AddResult(added=added)
