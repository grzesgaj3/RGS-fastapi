def test_cleaning_lifecycle(client):
    assert client.get("/api/device/clean-status").json() == {"isPending": False}

    r = client.post("/api/device/trigger-clean")
    assert r.status_code == 200
    assert r.json() == {"message": "Cleaning request sent."}

    assert client.post("/api/device/trigger-clean").status_code == 409
    assert client.get("/api/device/clean-status").json() == {"isPending": True}

    assert client.get("/api/device/commands").json() == {"cleanNow": True}
    assert client.get("/api/device/commands").json() == {"cleanNow": False}

    assert client.post("/api/device/cancel-clean").json() == {
        "success": False, "message": "No pending request to cancel."
    }

    client.post("/api/device/trigger-clean")
    assert client.post("/api/device/cancel-clean").json() == {
        "success": True, "message": "Cleaning request cancelled."
    }
    assert client.get("/api/device/clean-status").json() == {"isPending": False}
