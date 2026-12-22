import re
import unicodedata

from pydantic import ValidationError

from app.core.errors import (
    BusinessValidationError,
    ChatbotInvalidResponseError,
    ExternalServiceError,
)
from app.core.logging import get_logger
from app.features.chatbot.client import ChatMessage, LLMClient
from app.features.chatbot.schema import ChatQuestion, ChatReply

logger = get_logger(__name__)

TRACKING_REPLY = (
    "Pour le suivi réel, utilisez GET /api/v1/public/colis/{id}/statut "
    "avec le numéro du colis. Ne communiquez pas vos coordonnées dans le chat."
)

# Le fournisseur ne reçoit que des questions génériques issues de ce catalogue.
# Même un nom propre inséré dans la question ne quitte pas l'application.
TOPICS = (
    (r"en transit|in transit|in_transit", "Que signifie le statut en transit ?"),
    (r"en stock|in stock|in_stock|depot", "Que signifie le statut en stock ?"),
    (r"collecte|collected|ramassage", "Que signifie le statut collecté ?"),
    (r"\b(livre|delivered)\b", "Que signifie le statut livré ?"),
    (r"\b(cree|created)\b", "Que signifie le statut créé ?"),
    (
        r"recevoir|reception|retrait|destinataire|recuperer",
        (
            "Le destinataire consulte le suivi et reçoit le colis du livreur. "
            "Comment se préparer à recevoir un colis ?"
        ),
    ),
    (
        r"envoi|envoyer|expedi|creer|poids",
        (
            "Un envoi exige expéditeur, destinataire, zone, ville, description "
            "et poids positif. Quelles informations fournir pour expédier un colis ?"
        ),
    ),
    (
        r"etape|statut|livraison|suiv|parcours",
        (
            "Créé, collecté, en stock, en transit, livré. "
            "Quelles sont les étapes de livraison ?"
        ),
    ),
)
PERSONAL_TRACKING = re.compile(
    r"\d{2,}|@|ou (est|en est|se trouve)|quand|quelle date|quel delai|"
    r"(statut|etat|suivi|position|suivre|localiser) .*?(mon|ce|du|le) (colis|envoi)|"
    r"(suivi|colis|envoi)\s*#?\d|"
    r"(mon|ce|le) (colis|envoi).*(arriv|livre|bloque|perdu|transit|stock|retard)|"
    r"track my|where is|my parcel"
)
UNSAFE_REPLY = re.compile(
    r"@|https?://|www\.|\d|\b(votre|ton|ce) (colis|envoi) "
    r"(est|a ete|sera|arrive|se trouve)|\byour (parcel|package|order) (is|has|will)"
)


def _normalize(text: str) -> str:
    """Simplifie les accents et les espaces pour la reconnaissance des thèmes."""
    decomposed = unicodedata.normalize("NFD", text.casefold())
    return " ".join(
        "".join(c for c in decomposed if not unicodedata.combining(c)).split()
    )


class ChatbotService:
    def __init__(self, client: LLMClient) -> None:
        self.client = client

    def build_prompt(self, question: str) -> list[ChatMessage]:
        """Reformule le thème sans transmettre de texte libre ni de fiche."""
        try:
            validated = ChatQuestion(question=question)
        except ValidationError as exc:
            raise BusinessValidationError() from exc
        text = _normalize(validated.question)
        if PERSONAL_TRACKING.search(text):
            return []
        topic = next(
            (topic for pattern, topic in TOPICS if re.search(pattern, text)),
            "Le service gère les envois, les affectations et le suivi des colis. "
            "Comment fonctionne YouLogiX ?",
        )
        # L'export refuse les consignes système personnalisées. Deux exemples
        # guident le modèle vers une réponse courte et générale en français.
        return [
            {"role": "user", "content": "YouLogiX. Que signifie le statut créé ?"},
            {
                "role": "assistant",
                "content": "La demande d’expédition est enregistrée.",
            },
            {"role": "user", "content": "YouLogiX. Que signifie le statut collecté ?"},
            {"role": "assistant", "content": "Le livreur a pris le colis en charge."},
            {"role": "user", "content": f"YouLogiX. {topic}"},
        ]

    async def ask(self, question: str) -> ChatReply:
        """Oriente le suivi personnel localement et valide la réponse générale."""
        prompt = self.build_prompt(question)
        if not prompt:
            return ChatReply(answer=TRACKING_REPLY)
        answer = await self.client.complete(prompt)
        if UNSAFE_REPLY.search(_normalize(answer)):
            logger.warning("Réponse du LLM rejetée par le filtre de confidentialité")
            raise ChatbotInvalidResponseError()
        return ChatReply(answer=answer)

    async def check_health(self) -> bool:
        """Indique si le fournisseur de support répond correctement."""
        try:
            return await self.client.check_health()
        except ExternalServiceError:
            return False
