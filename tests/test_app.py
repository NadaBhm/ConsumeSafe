import json

import pytest

from app import create_app
from app.catalog import DATA_FILE, Catalog, normalize


@pytest.fixture(scope="module")
def catalog():
    return Catalog.load()


@pytest.fixture
def client():
    return create_app().test_client()


@pytest.mark.parametrize(
    "query, expected",
    [
        ("Coca-Cola", "coca-cola"),
        ("  COCA   cola zero 1.5L ", "coca-cola"),
        ("كوكا كولا", "coca-cola"),
        ("McDonald’s", "mcdonalds"),
        ("imprimante HP noire", "hp"),
        ("RE/MAX", "remax"),
        ("Disney+", "disney-plus"),
        ("Papa John's", "papa-johns"),
    ],
)
def test_boycott_products_are_found(catalog, query, expected):
    result = catalog.check(query)
    assert result.status == "boycott"
    assert result.boycott.id == expected


@pytest.mark.parametrize("query", ["shampoo", "intelligent", "pain", "booklet", "x"])
def test_part_of_a_word_is_not_a_match(catalog, query):
    assert catalog.check(query).status == "not_found"


def test_typo_is_a_question_not_a_verdict(catalog):
    result = catalog.check("carefour")
    assert result.status == "not_found"
    assert "Carrefour" in result.suggestions


def test_tunisian_product_shows_its_link(catalog):
    result = catalog.check("Boga Cidre")
    assert result.status == "tunisian"
    assert "Coca-Cola" in result.tunisian.note


def test_boycott_wins_over_tunisian(catalog):
    assert catalog.check("boga or coca cola").status == "boycott"


@pytest.mark.parametrize(
    "code, status, text",
    [
        ("6194019608273", "barcode", "619"),
        ("7290000000008", "boycott", "729"),
        ("5449000000996", "barcode", "not registered"),
        ("6194019608274", "barcode", "not valid"),
    ],
)
def test_barcodes(catalog, code, status, text):
    result = catalog.check(code)
    assert result.status == status
    assert text in result.message


def test_alternatives_linked_to_the_same_brand_are_not_suggested(catalog):
    assert "baguette" not in [p.id for p in catalog.boycott["papa-johns"].alternatives]
    assert "comar" not in [p.id for p in catalog.boycott["axa"].alternatives]


def test_every_product_has_a_web_source(catalog):
    for product in catalog.tunisian.values():
        assert product.source.startswith(("https://", "http://"))


@pytest.mark.parametrize("change", ["duplicate", "alias", "level", "alternative"])
def test_bad_catalogue_is_refused(change):
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    first, second = data["boycott"][:2]
    if change == "duplicate":
        data["boycott"].append(dict(first))
    elif change == "alias":
        second["aliases"].append(first["aliases"][0])
    elif change == "level":
        first["level"] = "other"
    else:
        first["alternatives"] = ["missing"]
    with pytest.raises((ValueError, KeyError)):
        Catalog(data)


def test_normalize():
    assert normalize("  Aïn-GARCI! ") == "ain garci"


def test_home_highlights_boycott_and_suggests_tunisian(client):
    page = client.get("/?q=coca").get_data(as_text=True)
    assert "Coca-Cola is on the boycott list" in page
    assert 'class="verdict bad"' in page
    assert "Choose Tunisian instead" in page
    assert "Viva" in page


@pytest.mark.parametrize(
    "path", ["/", "/list", "/about", "/?q=boga", "/?q=hp", "/?q=zzz", "/?q=6194019608273"]
)
def test_pages_open(client, path):
    assert client.get(path).status_code == 200


def test_api(client):
    body = client.get("/api/check?q=carrefour").get_json()
    assert body["status"] == "boycott"
    assert body["boycott"]["alternatives"][0]["name"] == "Aziza"
    assert client.get("/api/check").status_code == 400


def test_user_text_is_escaped(client):
    page = client.get("/", query_string={"q": "<script>alert(1)</script>"}).get_data(as_text=True)
    assert "<script>" not in page


def test_typo_page_asks_did_you_mean(client):
    page = client.get("/?q=carefour").get_data(as_text=True)
    assert "Did you mean" in page
    assert "on the boycott list</h2>" not in page


def test_very_long_query_is_cut(client):
    body = client.get("/api/check", query_string={"q": "a" * 5000}).get_json()
    assert len(body["query"]) == 80


@pytest.mark.parametrize("path", ["/", "/missing", "/api/check"])
def test_security_headers(client, path):
    headers = client.get(path).headers
    assert "default-src 'none'" in headers["Content-Security-Policy"]
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
