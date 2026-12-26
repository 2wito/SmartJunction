import pytest


def test_home_page_is_hebrew_and_right_to_left(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert '<html lang="he" dir="rtl">' in response.text


@pytest.mark.parametrize(
    ("name", "content_type"), [("app.js", "javascript"), ("style.css", "text/css")]
)
def test_page_assets_are_served(client, name, content_type):
    assert f"/static/{name}" in client.get("/").text

    response = client.get(f"/static/{name}")

    assert response.status_code == 200
    assert content_type in response.headers["content-type"]


@pytest.mark.parametrize("path", ["/", "/static/app.js"])
def test_browser_always_checks_for_a_new_version(client, path):
    assert client.get(path).headers["cache-control"] == "no-cache"
