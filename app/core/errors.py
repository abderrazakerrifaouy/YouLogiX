"""Business exceptions shared by YouLogiX services."""


class AppError(Exception):
    """Expose a stable error code and a user-facing message."""

    code: str = "APP_ERROR"
    default_message: str = "Impossible de terminer l’opération."
    message: str

    def __init__(self, message: str | None = None) -> None:
        self.message = (message or "").strip() or self.default_message
        super().__init__(self.message)


class NotFoundError(AppError):
    code = "NOT_FOUND"
    default_message = "Ressource introuvable."


class ConflictError(AppError):
    code = "CONFLICT"
    default_message = "L’état actuel de la ressource empêche cette opération."


class AlreadyExistsError(ConflictError):
    code = "ALREADY_EXISTS"
    default_message = "Cette ressource existe déjà."


class BusinessValidationError(AppError):
    code = "BUSINESS_VALIDATION_ERROR"
    default_message = "Les données sont invalides pour cette opération."


class UnauthorizedError(AppError):
    code = "UNAUTHORIZED"
    default_message = "Veuillez vous authentifier pour continuer."


class InvalidCredentialsError(UnauthorizedError):
    code = "INVALID_CREDENTIALS"
    default_message = "Adresse e-mail ou mot de passe incorrect."


class InvalidTokenError(UnauthorizedError):
    code = "INVALID_TOKEN"
    default_message = "Jeton d’accès invalide."


class ExpiredTokenError(InvalidTokenError):
    code = "EXPIRED_TOKEN"
    default_message = "Jeton d’accès expiré."


class InactiveUserError(InvalidTokenError):
    code = "INACTIVE_USER"


class InvalidPasswordError(BusinessValidationError):
    code = "INVALID_PASSWORD"
    default_message = "Le mot de passe actuel est incorrect."


class UserAlreadyExistsError(AlreadyExistsError):
    code = "USER_ALREADY_EXISTS"
    default_message = "Un compte existe déjà pour cette adresse ou ce profil."


class ForbiddenError(AppError):
    code = "FORBIDDEN"
    default_message = "Vous n’êtes pas autorisé à effectuer cette action."


class ExternalServiceError(AppError):
    code = "EXTERNAL_SERVICE_ERROR"
    default_message = "L’appel au service externe a échoué."


class ExternalServiceTimeoutError(ExternalServiceError):
    code = "EXTERNAL_SERVICE_TIMEOUT"
    default_message = "Le délai de réponse du service externe est dépassé."


class ParcelNotFoundError(NotFoundError):
    code = "PARCEL_NOT_FOUND"
    default_message = "Colis introuvable."


class SenderNotFoundError(NotFoundError):
    code = "SENDER_NOT_FOUND"
    default_message = "Expéditeur introuvable."


class RecipientNotFoundError(NotFoundError):
    code = "RECIPIENT_NOT_FOUND"
    default_message = "Destinataire introuvable."


class DriverNotFoundError(NotFoundError):
    code = "DRIVER_NOT_FOUND"
    default_message = "Livreur introuvable."


class ZoneNotFoundError(NotFoundError):
    code = "ZONE_NOT_FOUND"
    default_message = "Zone de livraison introuvable."


class NotificationNotFoundError(NotFoundError):
    code = "NOTIFICATION_NOT_FOUND"
    default_message = "Notification introuvable."


class InvalidStatusTransitionError(ConflictError):
    code = "INVALID_STATUS_TRANSITION"
    default_message = "Ce changement de statut du colis est interdit."


class ParcelAlreadyDeliveredError(ConflictError):
    code = "PARCEL_ALREADY_DELIVERED"
    default_message = "Ce colis a déjà été livré."


class ParcelNotAssignedError(ConflictError):
    code = "PARCEL_NOT_ASSIGNED"
    default_message = "Ce colis n’est affecté à aucun livreur."


class DriverZoneMismatchError(ConflictError):
    code = "DRIVER_ZONE_MISMATCH"
    default_message = "Le livreur et le colis relèvent de zones différentes."


class ParcelNotEditableError(ConflictError):
    code = "PARCEL_NOT_EDITABLE"
    default_message = "Ce colis ne peut pas être modifié dans son état actuel."


class ParcelNotDeletableError(ConflictError):
    code = "PARCEL_NOT_DELETABLE"
    default_message = "Ce colis ne peut pas être archivé dans son état actuel."


class ResourceInUseError(ConflictError):
    code = "RESOURCE_IN_USE"
    default_message = "Cette ressource est encore utilisée."


class ChatbotUnavailableError(ExternalServiceError):
    code = "CHATBOT_UNAVAILABLE"
    default_message = "Le chatbot est temporairement indisponible."


class ChatbotInvalidResponseError(ExternalServiceError):
    code = "CHATBOT_INVALID_RESPONSE"
    default_message = "La réponse du chatbot est invalide."
