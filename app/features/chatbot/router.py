from typing import Annotated

from fastapi import APIRouter, Body, Depends

from app.core.api import errors
from app.core.dependencies import get_chatbot_service
from app.features.chatbot.schema import ChatQuestion, ChatReply
from app.features.chatbot.service import ChatbotService

router = APIRouter(prefix="/chatbot", tags=["Chatbot"])


@router.post(
    "",
    response_model=ChatReply,
    status_code=200,
    response_description="Réponse du support.",
    responses=errors(422, 500, 502, 503, 504),
    operation_id="post_chatbot",
    summary="Poser une question au support",
    description="Assistance générale accessible avec ou sans compte. Pour un statut réel, consulter GET /api/v1/public/colis/{id}/statut.",
)
async def ask(
    data: Annotated[
        ChatQuestion,
        Body(examples=[{"question": "Que signifie le statut en transit ?"}]),
    ],
    service: Annotated[ChatbotService, Depends(get_chatbot_service)],
) -> ChatReply:
    """Interroge le support de manière asynchrone."""
    return await service.ask(data.question)
