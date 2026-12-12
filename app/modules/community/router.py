from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request

from app.api.dependencies import Database
from app.core.security import CurrentIdentity
from app.modules.common import Cursor, Limit, ResourceId
from app.modules.community.schemas import (
    Comment, CommentInput, ImpactInput, JoinInput, LikeResult, Membership, ModerationQueue, Notice,
    NoticeInput, Post, PostInput, PostKind, ReviewInput, Stats, Ubigeo,
)
from app.modules.community.service import CommunityService
from pydantic import BaseModel

router = APIRouter(prefix="/community", tags=["Comunidad"])
UbigeoQuery = Annotated[Ubigeo | None, Query()]


class PostPage(BaseModel):
    items: list[Post]
    next_cursor: str | None


def service(request: Request, identity: CurrentIdentity, repository: Database) -> CommunityService:
    return CommunityService(repository, identity.uid, getattr(request.app.state, "community_moderator", None))


@router.get("/posts", summary="Listar consejos o publicaciones (las más nuevas primero)")
async def list_posts(
    request: Request, identity: CurrentIdentity, repository: Database,
    kind: PostKind = "post", ubigeo: UbigeoQuery = None, limit: Limit = 20, cursor: Cursor = None,
) -> PostPage:
    return PostPage(**await service(request, identity, repository).list_posts(kind, ubigeo, limit, cursor))


@router.post("/posts", response_model=Post, status_code=201, summary="Publicar (pasa por moderación)")
async def create_post(body: PostInput, request: Request, identity: CurrentIdentity, repository: Database) -> dict:
    return await service(request, identity, repository).create_post(body)


@router.post("/posts/{post_id}/like", response_model=LikeResult, summary="Dar o quitar me gusta")
async def like(post_id: ResourceId, request: Request, identity: CurrentIdentity, repository: Database) -> dict:
    return await service(request, identity, repository).toggle_like(post_id)


@router.delete("/posts/{post_id}", status_code=204, summary="Borrar una publicación propia")
async def delete_post(post_id: ResourceId, request: Request, identity: CurrentIdentity, repository: Database) -> None:
    await service(request, identity, repository).delete_post(post_id)


@router.get("/posts/{post_id}/comments", response_model=list[Comment], summary="Comentarios publicados")
async def list_comments(post_id: ResourceId, request: Request, identity: CurrentIdentity, repository: Database) -> list:
    return await service(request, identity, repository).list_comments(post_id)


@router.post("/posts/{post_id}/comments", response_model=Comment, status_code=201, summary="Comentar")
async def comment(
    post_id: ResourceId, body: CommentInput, request: Request, identity: CurrentIdentity, repository: Database
) -> dict:
    return await service(request, identity, repository).create_comment(post_id, body)


@router.delete("/comments/{comment_id}", status_code=204, summary="Borrar un comentario propio")
async def delete_comment(
    comment_id: ResourceId, request: Request, identity: CurrentIdentity, repository: Database
) -> None:
    await service(request, identity, repository).delete_comment(comment_id)


@router.get("/notices", response_model=list[Notice], summary="Avisos vigentes de la municipalidad")
async def notices(ubigeo: Ubigeo, request: Request, identity: CurrentIdentity, repository: Database) -> list:
    return await service(request, identity, repository).list_notices(ubigeo)


@router.post("/notices", response_model=Notice, status_code=201, summary="Publicar un aviso (cuentas municipales)")
async def create_notice(body: NoticeInput, request: Request, identity: CurrentIdentity, repository: Database) -> dict:
    return await service(request, identity, repository).create_notice(body)


@router.get("/stats", response_model=Stats, summary="Cifras agregadas (valores < 5 por distrito = null)")
async def stats(request: Request, identity: CurrentIdentity, repository: Database, ubigeo: UbigeoQuery = None) -> dict:
    return await service(request, identity, repository).stats(ubigeo)


@router.post("/impact", status_code=204, summary="Sumar criaderos eliminados (solo números)")
async def impact(body: ImpactInput, request: Request, identity: CurrentIdentity, repository: Database) -> None:
    await service(request, identity, repository).impact(body)


@router.post("/join", response_model=Membership, summary="Unirse a la comunidad")
async def join(body: JoinInput, request: Request, identity: CurrentIdentity, repository: Database) -> dict:
    return await service(request, identity, repository).join(body)


@router.get("/me", response_model=Membership, summary="Mi participación y rol")
async def me(request: Request, identity: CurrentIdentity, repository: Database) -> dict:
    return await service(request, identity, repository).membership()


@router.get("/moderation", response_model=ModerationQueue, summary="Pendientes de revisión (autoridades)")
async def queue(request: Request, identity: CurrentIdentity, repository: Database, ubigeo: UbigeoQuery = None) -> dict:
    return await service(request, identity, repository).queue(ubigeo)


@router.post("/moderation/{item_type}/{item_id}", status_code=204, summary="Aprobar o rechazar (autoridades)")
async def review(
    item_type: Literal["post", "comment"], item_id: ResourceId, body: ReviewInput,
    request: Request, identity: CurrentIdentity, repository: Database,
) -> None:
    await service(request, identity, repository).review(item_type, item_id, body)
