import pytest
from unittest.mock import AsyncMock, patch
from httpx import AsyncClient, ASGITransport
from src.main import app
from src.routes.items import ITEM_NOT_FOUND


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method,url,body",
    [
        ("put", "/api/items/missing", {"name": "x"}),
        ("post", "/api/items/missing/classify", None),
    ],
)
async def test_missing_item_returns_unified_404(method, url, body):
    with patch("src.persistence.get_item", new_callable=AsyncMock, return_value=None):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            response = await ac.request(method, url, json=body)

    assert response.status_code == 404
    assert response.json() == {"detail": ITEM_NOT_FOUND}
    assert ITEM_NOT_FOUND == "Item not found"
