import pytest

from .conftest import code_of

PAGE = (
    "<html><style>a{}</style><script>one()</script>"
    '<script type="module" src="/assets/a.js"></script></html>'
)


@pytest.fixture(autouse=True)
def built(context):
    folder = context.settings.APP_PAGES
    (folder / "assets").mkdir(parents=True)
    (folder / "index.html").write_text(PAGE)
    (folder / "phone.html").write_text("preview")
    (folder / "assets" / "a.js").write_text("1")


async def test_page_runs_only_known_scripts(page):
    response = await page.get("/")
    policy = response.headers["Content-Security-Policy"]
    scripts = next(part for part in policy.split("; ") if part.startswith("script-src"))
    assert scripts.count("'sha256-") == 1
    assert "unsafe-inline" not in scripts
    assert "frame-ancestors https://web.telegram.org" in policy
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"


async def test_assets_are_cached_for_good(page):
    response = await page.get("/assets/a.js")
    assert "immutable" in response.headers["Cache-Control"]


@pytest.mark.parametrize(
    "path", ["/phone.html", "/assets/..%2findex.html", "/assets/a.js.map", "/x"]
)
async def test_nothing_else_is_served(page, path):
    response = await page.get(path)
    assert response.status == 404
    assert await code_of(response) == 1002
    assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]
