def test_openapi_exposes_all_api_routes(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/device/upload" in paths
    assert "/api/device/logs" in paths
    assert "/api/device/chart" in paths
    assert "/api/device/trigger-clean" in paths
    assert "/api/device/cancel-clean" in paths
    assert "/api/device/clean-status" in paths
    assert "/api/device/commands" in paths
