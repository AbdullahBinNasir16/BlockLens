"""What a project says about itself, checked against the chain (the AI text
layer, DECISIONS.md 2026-12-04). Its own route, so a slow website or model
read never holds up the market, holder and risk sections of a token page."""
from __future__ import annotations

from fastapi import APIRouter

from ...text.service import LAYER
from ..contract import ClaimsResponse
from ..deps import address

router = APIRouter()


@router.get("/api/claims/{addr}", response_model=ClaimsResponse,
            response_model_exclude_unset=True)
def claims(addr: str) -> dict:
    return LAYER.claims(address(addr))
