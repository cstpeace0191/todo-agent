from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from src.main import app


async def _request(method: str, path: str, **kwargs):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        return await ac.request(method, path, **kwargs)


@pytest.mark.asyncio
async def test_update_missing_item_returns_unified_404():
    with patch("src.persistence.get_item", new_callable=AsyncMock, return_value=None):
        response = await _request("PUT", "/api/items/nope", json={"name": "x"})

    assert response.status_code == 404
    assert response.json() == {"detail": "Item not found"}


@pytest.mark.asyncio
async def test_classify_missing_item_returns_unified_404():
    with patch("src.persistence.get_item", new_callable=AsyncMock, return_value=None):
        response = await _request("POST", "/api/items/nope/classify")

    assert response.status_code == 404
    assert response.json() == {"detail": "Item not found"}
