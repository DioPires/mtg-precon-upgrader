"""Tests for Commander Spellbook MCP server — mocked HTTP, no live API calls."""

import json
import time
import urllib.error
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastmcp.exceptions import ToolError

from commanderspellbook_mcp.models import (
    AlmostIncludedResult,
    ComboResult,
    FindCombosResponse,
)
from commanderspellbook_mcp.services.cache import Cache
from commanderspellbook_mcp.services.client import (
    ComboLookupError,
    SpellbookClient,
    SpellbookRateLimitError,
    SpellbookTimeoutError,
)


# -- Fixtures --

SAMPLE_COMBO_RAW = {
    "id": "628-2292--5",
    "status": "OK",
    "identity": "B",
    "bracketTag": "E",
    "description": "Sacrifice a persist creature to Viscera Seer. Undying and persist return it.",
    "manaNeeded": "",
    "easyPrerequisites": "",
    "notablePrerequisites": "",
    "notes": "",
    "uses": [
        {
            "card": {
                "id": 628,
                "name": "Mikaeus, the Unhallowed",
                "oracleId": "abc",
                "typeLine": "Legendary Creature",
            },
            "quantity": 1,
            "zoneLocations": ["B"],
            "battlefieldCardState": "",
            "mustBeCommander": False,
        },
        {
            "card": {
                "id": 2292,
                "name": "Viscera Seer",
                "oracleId": "def",
                "typeLine": "Creature",
            },
            "quantity": 1,
            "zoneLocations": ["B"],
            "battlefieldCardState": "",
            "mustBeCommander": False,
        },
    ],
    "requires": [
        {
            "template": {
                "id": 5,
                "name": "Persist Creature",
                "scryfallQuery": "keyword:persist t:creature",
            },
            "quantity": 1,
            "zoneLocations": ["B"],
        }
    ],
    "produces": [
        {"feature": {"id": 3, "name": "Infinite LTB"}, "quantity": 1},
        {"feature": {"id": 4, "name": "Infinite ETB"}, "quantity": 1},
        {"feature": {"id": 7, "name": "Infinite death triggers"}, "quantity": 1},
    ],
    "prices": {"tcgplayer": "30.50"},
    "legalities": {},
}

SAMPLE_ALMOST_RAW = {
    **SAMPLE_COMBO_RAW,
    "id": "628-2034--5",
    "uses": [
        {
            "card": {"id": 628, "name": "Mikaeus, the Unhallowed"},
            "quantity": 1,
            "zoneLocations": ["B"],
            "battlefieldCardState": "",
            "mustBeCommander": False,
        },
        {
            "card": {"id": 2034, "name": "Ashnod's Altar"},
            "quantity": 1,
            "zoneLocations": ["B"],
            "battlefieldCardState": "",
            "mustBeCommander": False,
        },
    ],
}

SAMPLE_API_RESPONSE = {
    "count": None,
    "next": None,
    "previous": None,
    "results": {
        "identity": "BG",
        "included": [SAMPLE_COMBO_RAW],
        "includedByChangingCommanders": [],
        "almostIncluded": [SAMPLE_ALMOST_RAW],
        "almostIncludedByAddingColors": [],
        "almostIncludedByChangingCommanders": [],
        "almostIncludedByAddingColorsAndChangingCommanders": [],
    },
}

# A template with no Scryfall query, as the API sends it (template 204 of variant
# 1957-4050-7918--204 in the 2026-11-27 bulk export; 1,403 templates there have a
# null scryfallQuery).
NULL_QUERY_REQUIRE = {
    "template": {
        "id": 204,
        "name": "One-drop creature with a second body",
        "scryfallQuery": None,
        "scryfallApi": None,
    },
    "quantity": 1,
    "zoneLocations": ["B"],
}

SAMPLE_NULL_QUERY_RESPONSE = {
    **SAMPLE_API_RESPONSE,
    "results": {
        **SAMPLE_API_RESPONSE["results"],
        "included": [
            {**SAMPLE_COMBO_RAW, "requires": [*SAMPLE_COMBO_RAW["requires"], NULL_QUERY_REQUIRE]}
        ],
        "almostIncluded": [{**SAMPLE_ALMOST_RAW, "requires": [NULL_QUERY_REQUIRE]}],
    },
}

# Variant 698-4399-4770--228 of the 2026-11-27 bulk export, the fields the tool reads.
# Its status is "E"; the 343 variants with that status have null text fields and
# null battlefieldCardState on their uses.
SAMPLE_STATUS_E_RAW = {
    "id": "698-4399-4770--228",
    "status": "E",
    "identity": "WU",
    "bracketTag": "E",
    "description": None,
    "manaNeeded": None,
    "easyPrerequisites": None,
    "notablePrerequisites": None,
    "notes": None,
    "uses": [
        {
            "card": {"id": 4399, "name": "Defiler of Faith"},
            "quantity": 1,
            "zoneLocations": ["B"],
            "battlefieldCardState": None,
            "mustBeCommander": False,
        },
        {
            "card": {"id": 698, "name": "Will, Scion of Peace"},
            "quantity": 1,
            "zoneLocations": ["B"],
            "battlefieldCardState": None,
            "mustBeCommander": False,
        },
        {
            "card": {"id": 4770, "name": "Whitemane Lion"},
            "quantity": 1,
            "zoneLocations": ["H"],
            "battlefieldCardState": None,
            "mustBeCommander": False,
        },
    ],
    "requires": [
        {
            "template": {
                "id": 228,
                "name": "Soul Sister (Gain life when a creature enters)",
                "scryfallQuery": "otag:soul-sister",
                "scryfallApi": "https://api.scryfall.com/cards/search?q=%28otag%3Asoul-sister%29+legal%3Acommander",
            },
            "zoneLocations": ["B"],
            "battlefieldCardState": None,
            "exileCardState": None,
            "libraryCardState": None,
            "graveyardCardState": None,
            "mustBeCommander": False,
            "quantity": 1,
        }
    ],
    "produces": [
        {"feature": {"id": 4, "name": "Infinite creature ETB"}, "quantity": 1},
        {"feature": {"id": 3, "name": "Infinite creature LTB"}, "quantity": 1},
        {"feature": {"id": 21, "name": "Infinite creature tokens"}, "quantity": 1},
        {"feature": {"id": 317, "name": "Infinite energy counters"}, "quantity": 1},
        {"feature": {"id": 15, "name": "Infinite lifegain"}, "quantity": 1},
        {"feature": {"id": 14, "name": "Infinite lifegain triggers"}, "quantity": 1},
        {"feature": {"id": 26, "name": "Infinite lifeloss"}, "quantity": 1},
        {"feature": {"id": 17, "name": "Infinite storm count"}, "quantity": 1},
    ],
}


# SAMPLE_COMBO_RAW with a distinct non-empty string in each field the tool reads that
# the API can send as null, to show those fields pass through unchanged when set.
SAMPLE_CONTROL_RAW = {
    **SAMPLE_COMBO_RAW,
    "manaNeeded": "{B}",
    "easyPrerequisites": "All permanents are untapped.",
    "notablePrerequisites": "The persist creature has no -1/-1 counter.",
    "notes": "Mikaeus must be on the battlefield first.",
    "uses": [
        {**SAMPLE_COMBO_RAW["uses"][0], "battlefieldCardState": "untapped"},
        SAMPLE_COMBO_RAW["uses"][1],
    ],
}


def _response_including(*combos):
    """SAMPLE_API_RESPONSE with these raw combos as its included ones and no near-misses."""
    return {
        **SAMPLE_API_RESPONSE,
        "results": {**SAMPLE_API_RESPONSE["results"], "included": list(combos), "almostIncluded": []},
    }


def _combo_with_query(value):
    """SAMPLE_COMBO_RAW with its template's scryfallQuery set to ``value``."""
    require = SAMPLE_COMBO_RAW["requires"][0]
    return {
        **SAMPLE_COMBO_RAW,
        "requires": [{**require, "template": {**require["template"], "scryfallQuery": value}}],
    }


SAMPLE_DECKLIST = [
    "Meren of Clan Nel Toth",
    "Mikaeus, the Unhallowed",
    "Viscera Seer",
    "Blood Artist",
]


@pytest.fixture
def cache(tmp_path):
    db = tmp_path / "test.db"
    c = Cache(db_path=db)
    yield c
    c.close()


# -- Cache Tests --


class TestCache:
    def test_set_and_get(self, cache):
        cache.set("k1", {"foo": "bar"}, ttl=60)
        assert cache.get("k1") == {"foo": "bar"}

    def test_expired_entry_returns_none(self, cache):
        cache.set("k2", "val", ttl=0)
        time.sleep(0.01)
        assert cache.get("k2") is None

    def test_make_key_deterministic(self):
        k1 = Cache.make_key(["Sol Ring", "Lightning Bolt"])
        k2 = Cache.make_key(["Sol Ring", "Lightning Bolt"])
        assert k1 == k2

    def test_make_key_order_insensitive(self):
        k1 = Cache.make_key(["Sol Ring", "Lightning Bolt"])
        k2 = Cache.make_key(["Lightning Bolt", "Sol Ring"])
        assert k1 == k2

    def test_make_key_case_insensitive(self):
        k1 = Cache.make_key(["Sol Ring"])
        k2 = Cache.make_key(["sol ring"])
        assert k1 == k2

    def test_make_key_varies_on_cards(self):
        k1 = Cache.make_key(["Sol Ring"])
        k2 = Cache.make_key(["Lightning Bolt"])
        assert k1 != k2


# -- Client Tests --


def _mock_urlopen(response_data):
    """Create a mock for urllib.request.urlopen."""
    mock_resp = MagicMock()
    mock_resp.read.return_value = json.dumps(response_data).encode()
    mock_resp.__enter__ = MagicMock(return_value=mock_resp)
    mock_resp.__exit__ = MagicMock(return_value=False)
    return mock_resp


class TestClient:
    def test_find_my_combos_sends_text_plain(self):
        client = SpellbookClient()
        with patch("urllib.request.urlopen", return_value=_mock_urlopen(SAMPLE_API_RESPONSE)) as mock_open:
            client.find_my_combos(["Sol Ring", "Lightning Bolt"])
            req = mock_open.call_args[0][0]
            assert req.get_header("Content-type") == "text/plain"
            assert req.data == b"Sol Ring\nLightning Bolt"

    def test_find_my_combos_returns_dict(self):
        client = SpellbookClient()
        with patch("urllib.request.urlopen", return_value=_mock_urlopen(SAMPLE_API_RESPONSE)):
            result = client.find_my_combos(SAMPLE_DECKLIST)
        assert "results" in result
        assert "included" in result["results"]

    def test_429_retries_then_raises(self):
        client = SpellbookClient()
        error_body = json.dumps({}).encode()
        http_error = urllib.error.HTTPError(
            "url", 429, "Too Many Requests", {}, MagicMock(read=MagicMock(return_value=error_body))
        )
        with patch("urllib.request.urlopen", side_effect=http_error):
            with patch("time.sleep"):
                with pytest.raises(SpellbookRateLimitError):
                    client.find_my_combos(SAMPLE_DECKLIST)

    def test_500_retries_then_raises(self):
        client = SpellbookClient()
        error_body = json.dumps({}).encode()
        http_error = urllib.error.HTTPError(
            "url", 500, "Internal Server Error", {}, MagicMock(read=MagicMock(return_value=error_body))
        )
        with patch("urllib.request.urlopen", side_effect=http_error):
            with patch("time.sleep"):
                with pytest.raises(ComboLookupError, match="Server error 500"):
                    client.find_my_combos(SAMPLE_DECKLIST)

    def test_timeout_raises_timeout_error(self):
        client = SpellbookClient()
        with patch("urllib.request.urlopen", side_effect=TimeoutError("timed out")):
            with pytest.raises(SpellbookTimeoutError):
                client.find_my_combos(SAMPLE_DECKLIST)


# -- Model Tests --


class TestModels:
    def test_combo_result_basic(self):
        combo = ComboResult(
            id="628-2292--5",
            url="https://commanderspellbook.com/combo/628-2292--5/",
            cards=[],
            produces=["Infinite ETB"],
        )
        assert combo.id == "628-2292--5"
        assert "commanderspellbook.com" in combo.url

    def test_find_combos_response(self):
        resp = FindCombosResponse(
            identity="BG",
            included=[],
            almost_included=[],
        )
        assert resp.identity == "BG"

    def test_almost_included_result(self):
        combo = ComboResult(
            id="test",
            url="https://commanderspellbook.com/combo/test/",
            cards=[],
            produces=[],
        )
        result = AlmostIncludedResult(
            combo=combo,
            missing_cards=["Ashnod's Altar"],
            missing_templates=["Persist Creature"],
        )
        assert result.missing_cards == ["Ashnod's Altar"]


# -- Tool Tests --


@pytest.mark.asyncio
class TestAsyncTools:
    async def test_find_combos_returns_response(self):
        from commanderspellbook_mcp.tools import combos

        with patch.object(combos, "_client") as mock_client, \
             patch.object(combos, "_cache") as mock_cache:
            mock_cache.get.return_value = None
            mock_client.find_my_combos.return_value = SAMPLE_API_RESPONSE

            result = await combos.find_combos(SAMPLE_DECKLIST)
            assert isinstance(result, FindCombosResponse)
            assert result.identity == "BG"
            assert len(result.included) == 1
            assert result.included[0].id == "628-2292--5"
            mock_cache.set.assert_called_once()

    async def test_find_combos_uses_cache(self):
        from commanderspellbook_mcp.tools import combos

        cached_data = FindCombosResponse(
            identity="BG",
            included=[],
            almost_included=[],
        ).model_dump()

        with patch.object(combos, "_client") as mock_client, \
             patch.object(combos, "_cache") as mock_cache:
            mock_cache.get.return_value = cached_data

            result = await combos.find_combos(SAMPLE_DECKLIST)
            assert result.identity == "BG"
            mock_client.find_my_combos.assert_not_called()

    async def test_almost_included_computes_missing_cards(self):
        from commanderspellbook_mcp.tools import combos

        with patch.object(combos, "_client") as mock_client, \
             patch.object(combos, "_cache") as mock_cache:
            mock_cache.get.return_value = None
            mock_client.find_my_combos.return_value = SAMPLE_API_RESPONSE

            result = await combos.find_combos(SAMPLE_DECKLIST)
            assert len(result.almost_included) == 1
            almost = result.almost_included[0]
            assert "Ashnod's Altar" in almost.missing_cards
            assert "Mikaeus, the Unhallowed" not in almost.missing_cards
            assert "Persist Creature" in almost.missing_templates

    async def test_included_combo_parses_produces(self):
        from commanderspellbook_mcp.tools import combos

        with patch.object(combos, "_client") as mock_client, \
             patch.object(combos, "_cache") as mock_cache:
            mock_cache.get.return_value = None
            mock_client.find_my_combos.return_value = SAMPLE_API_RESPONSE

            result = await combos.find_combos(SAMPLE_DECKLIST)
            combo = result.included[0]
            assert "Infinite LTB" in combo.produces
            assert "Infinite ETB" in combo.produces
            assert "Infinite death triggers" in combo.produces

    async def test_included_combo_parses_cards(self):
        from commanderspellbook_mcp.tools import combos

        with patch.object(combos, "_client") as mock_client, \
             patch.object(combos, "_cache") as mock_cache:
            mock_cache.get.return_value = None
            mock_client.find_my_combos.return_value = SAMPLE_API_RESPONSE

            result = await combos.find_combos(SAMPLE_DECKLIST)
            combo = result.included[0]
            card_names = [c.name for c in combo.cards]
            assert "Mikaeus, the Unhallowed" in card_names
            assert "Viscera Seer" in card_names

    async def test_combo_url_computed(self):
        from commanderspellbook_mcp.tools import combos

        with patch.object(combos, "_client") as mock_client, \
             patch.object(combos, "_cache") as mock_cache:
            mock_cache.get.return_value = None
            mock_client.find_my_combos.return_value = SAMPLE_API_RESPONSE

            result = await combos.find_combos(SAMPLE_DECKLIST)
            assert result.included[0].url == "https://commanderspellbook.com/combo/628-2292--5/"


# -- MCP Smoke Test --


@pytest.mark.asyncio
class TestMCPSmoke:
    async def test_server_lists_tools(self):
        """Verify the expected tool is registered."""
        from commanderspellbook_mcp.server import mcp

        tools = await mcp.list_tools()
        tool_names = {t.name for t in tools}
        assert "commanderspellbook_find_combos" in tool_names


# -- MCP Tool Response Fields --


async def _call_find_combos(tmp_path, api_response):
    """Call the MCP tool through an in-memory client, with only the network faked:
    the HTTP response is ``api_response`` and the cache is a real, empty one."""
    from fastmcp import Client

    from commanderspellbook_mcp.server import mcp
    from commanderspellbook_mcp.tools import combos

    cache = Cache(db_path=tmp_path / "combos.db")
    try:
        with patch.object(combos, "_cache", cache), \
             patch("urllib.request.urlopen", return_value=_mock_urlopen(api_response)):
            async with Client(mcp) as client:
                return await client.call_tool(
                    "commanderspellbook_find_combos", {"decklist": SAMPLE_DECKLIST}
                )
    finally:
        cache.close()


@pytest.mark.asyncio
class TestMCPResponseFields:
    async def test_find_combos_template_with_null_scryfall_query(self, tmp_path):
        """A template the API sends with "scryfallQuery": null comes back with an
        empty query; the template beside it keeps its own."""
        result = await _call_find_combos(tmp_path, SAMPLE_NULL_QUERY_RESPONSE)

        null_query_template = {
            "name": "One-drop creature with a second body",
            "scryfall_query": "",
            "zone_locations": ["B"],
        }
        assert result.structured_content["included"][0]["requires"] == [
            {
                "name": "Persist Creature",
                "scryfall_query": "keyword:persist t:creature",
                "zone_locations": ["B"],
            },
            null_query_template,
        ]
        almost = result.structured_content["almost_included"][0]
        assert almost["combo"]["requires"] == [null_query_template]
        assert almost["missing_templates"] == ["One-drop creature with a second body"]

    async def test_find_combos_status_e_variant_with_null_text_fields(self, tmp_path):
        """A status-E variant's null text fields and null battlefieldCardState come
        back as empty strings; the combo beside it is unchanged."""
        result = await _call_find_combos(
            tmp_path, _response_including(SAMPLE_CONTROL_RAW, SAMPLE_STATUS_E_RAW)
        )

        included = result.structured_content["included"]
        assert [combo["id"] for combo in included] == ["628-2292--5", "698-4399-4770--228"]
        control = included[0]
        assert {
            "description": control["description"],
            "mana_needed": control["mana_needed"],
            "easy_prerequisites": control["easy_prerequisites"],
            "notable_prerequisites": control["notable_prerequisites"],
            "notes": control["notes"],
            "battlefield_card_state": control["cards"][0]["battlefield_card_state"],
            "scryfall_query": control["requires"][0]["scryfall_query"],
        } == {
            "description": (
                "Sacrifice a persist creature to Viscera Seer. Undying and persist return it."
            ),
            "mana_needed": "{B}",
            "easy_prerequisites": "All permanents are untapped.",
            "notable_prerequisites": "The persist creature has no -1/-1 counter.",
            "notes": "Mikaeus must be on the battlefield first.",
            "battlefield_card_state": "untapped",
            "scryfall_query": "keyword:persist t:creature",
        }

        def card(name, zone):
            return {
                "name": name,
                "quantity": 1,
                "zone_locations": [zone],
                "battlefield_card_state": "",
                "must_be_commander": False,
            }

        assert included[1] == {
            "id": "698-4399-4770--228",
            "url": "https://commanderspellbook.com/combo/698-4399-4770--228/",
            "status": "E",
            "identity": "WU",
            "bracket_tag": "E",
            "cards": [
                card("Defiler of Faith", "B"),
                card("Will, Scion of Peace", "B"),
                card("Whitemane Lion", "H"),
            ],
            "requires": [
                {
                    "name": "Soul Sister (Gain life when a creature enters)",
                    "scryfall_query": "otag:soul-sister",
                    "zone_locations": ["B"],
                }
            ],
            "produces": [
                "Infinite creature ETB",
                "Infinite creature LTB",
                "Infinite creature tokens",
                "Infinite energy counters",
                "Infinite lifegain",
                "Infinite lifegain triggers",
                "Infinite lifeloss",
                "Infinite storm count",
            ],
            "description": "",
            "mana_needed": "",
            "easy_prerequisites": "",
            "notable_prerequisites": "",
            "notes": "",
        }

    @pytest.mark.parametrize(
        ("raw_combo", "field"),
        [
            pytest.param(_combo_with_query(0), "scryfall_query", id="scryfallQuery-0"),
            pytest.param(_combo_with_query(False), "scryfall_query", id="scryfallQuery-False"),
            pytest.param(_combo_with_query([]), "scryfall_query", id="scryfallQuery-list"),
            pytest.param(_combo_with_query({}), "scryfall_query", id="scryfallQuery-dict"),
            pytest.param({**SAMPLE_COMBO_RAW, "description": 0}, "description", id="description-0"),
            pytest.param(
                {**SAMPLE_COMBO_RAW,
                 "uses": [{**SAMPLE_COMBO_RAW["uses"][0], "battlefieldCardState": False}]},
                "battlefield_card_state",
                id="battlefieldCardState-False",
            ),
        ],
    )
    async def test_find_combos_rejects_non_string_text_field(self, tmp_path, raw_combo, field):
        """Only null becomes an empty string: any other non-string value is refused."""
        with pytest.raises(ToolError, match=rf"{field}\n\s+Input should be a valid string"):
            await _call_find_combos(tmp_path, _response_including(raw_combo))
