from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.core.errors import api_error
from app.core.security import CurrentIdentity
from app.modules.guidance.knowledge import default_retriever, load_knowledge_base
from app.modules.guidance.schemas import DistrictMatch, DistrictStats, GuidanceAnswer, GuidanceQuestion, Ubigeo
from app.modules.guidance.service import GuidanceService
from app.modules.guidance.stats import district_stats, search_districts

router = APIRouter(tags=["Orientación preventiva"])


@router.post("/guidance/ask", response_model=GuidanceAnswer, summary="Consultar orientación preventiva oficial")
async def ask_guidance(body: GuidanceQuestion, identity: CurrentIdentity, request: Request) -> GuidanceAnswer:
    service = GuidanceService(load_knowledge_base(), default_retriever(), request.app.state.guidance_model)
    return await service.ask(body)


@router.get("/dengue/districts", response_model=list[DistrictMatch], summary="Buscar distritos")
async def find_districts(
    query: Annotated[str, Query(min_length=2, max_length=50)], identity: CurrentIdentity
) -> list[DistrictMatch]:
    return search_districts(query)


@router.get(
    "/dengue/districts/{ubigeo}", response_model=DistrictStats, summary="Consultar casos notificados por distrito"
)
async def get_district_stats(ubigeo: Ubigeo, identity: CurrentIdentity) -> DistrictStats:
    stats = district_stats(ubigeo)
    if stats is None:
        raise api_error(404, "district_not_found")
    return stats
