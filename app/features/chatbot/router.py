from typing import Annotated

from fastapi import APIRouter, Body, Depends

from app.core.api import PROTECTED, errors
from app.core.dependencies import get_chatbot_service, require_roles
from app.core.identity import Role
from app.features.chatbot.schema import ChatQuestion, ChatReply
from app.features.chatbot.service import ChatbotService

router = APIRouter(prefix="/chatbot", tags=["Chatbot"], responses=PROTECTED)


@router.post(
    "",
    response_model=ChatReply,
    status_code=200,
    response_description="Réponse du support.",
    responses=errors(502, 503, 504),
    dependencies=[Depends(require_roles(Role.SENDER, Role.RECIPIENT))],
    operation_id="post_chatbot",
    summary="Poser une question au support",
    description="Les expéditeurs et destinataires peuvent demander des explications générales. Pour connaître un statut réel, consulter le suivi du colis.",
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
