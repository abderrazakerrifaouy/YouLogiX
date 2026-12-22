from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.core.api import errors
from app.core.dependencies import get_auth_service, get_current_user, get_token_claims
from app.core.security import AccessClaims
from app.features.auth.schema import (
    LoginRequest,
    LoginResponse,
    PasswordChange,
    RegisterRequest,
    UserRead,
)
from app.features.auth.service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])
Service = Annotated[AuthService, Depends(get_auth_service)]


@router.post(
    "/register",
    response_model=UserRead,
    status_code=201,
    operation_id="register",
    responses=errors(409, 422, 500),
    summary="Inscrire un expéditeur",
    description="Crée ensemble une nouvelle fiche et son compte expéditeur. Se connecter ensuite via /auth/login.",
)
def register(data: RegisterRequest, service: Service) -> UserRead:
    return service.register(data)


@router.post(
    "/login",
    response_model=LoginResponse,
    operation_id="login",
    responses=errors(401, 422, 500),
    summary="Ouvrir une session",
    description="Opération publique. Copier access_token seul dans Authorize pour les requêtes protégées.",
)
def login(data: LoginRequest, service: Service, response: Response) -> LoginResponse:
    response.headers["Cache-Control"] = "no-store"
    return service.login(data)


@router.get(
    "/me",
    response_model=UserRead,
    operation_id="get_current_user",
    responses=errors(401, 500),
    summary="Consulter son profil",
    description="Renvoie le compte actif et le profil actuellement associé en base.",
)
def me(
    user: Annotated[UserRead, Depends(get_current_user)], response: Response
) -> UserRead:
    response.headers["Cache-Control"] = "no-store"
    return user


@router.patch(
    "/password",
    status_code=204,
    operation_id="change_password",
    responses=errors(401, 422, 500),
    summary="Changer son mot de passe",
    description="Vérifie le mot de passe actuel et révoque tous les jetons du compte. Se reconnecter ensuite.",
)
def change_password(
    claims: Annotated[AccessClaims, Depends(get_token_claims)],
    data: PasswordChange,
    service: Service,
) -> Response:
    service.change_password(claims, data)
    return Response(status_code=204)
