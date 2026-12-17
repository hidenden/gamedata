import base64
import struct

import pytest

import gamedata as g
from gamedata.hard_info import HARD_COLORS

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _png_dimensions(data: bytes) -> tuple[int, int]:
    assert data[:8] == PNG_SIGNATURE
    width, height = struct.unpack(">II", data[16:24])
    return width, height


@pytest.mark.parametrize("size", g.ICON_SIZES)
def test_all_hard_icons_exist_and_have_valid_png_dimensions(size: int) -> None:
    for hw in HARD_COLORS:
        assert g.has_icon(hw, size=size), f"Missing icon for {hw} ({size}x{size})"
        data = g.get_icon_bytes(hw, size=size)
        assert _png_dimensions(data) == (size, size)


def test_case_insensitive_and_whitespace_lookup() -> None:
    expected = g.get_icon_bytes("PS5", size=32)
    assert g.get_icon_bytes("ps5", size=32) == expected
    assert g.get_icon_bytes(" Ps5 ", size=32) == expected
    assert g.has_icon("xbone", size=48) is True
    assert g.has_icon("XBOne", size=48) is True


def test_get_icon_data_uri_roundtrip() -> None:
    uri = g.get_icon_data_uri("NS2", size=48)
    assert uri.startswith("data:image/png;base64,")
    raw = base64.b64decode(uri.removeprefix("data:image/png;base64,"))
    assert raw == g.get_icon_bytes("NS2", size=48)


def test_get_icon_html_defaults_and_options() -> None:
    tag = g.get_icon_html("PS5")
    assert tag.startswith('<img src="data:image/png;base64,')
    assert 'width="32" height="32"' in tag
    assert 'alt="PS5"' in tag
    assert 'class="hw-icon"' in tag
    assert "display: inline-block;" in tag
    assert "margin: 0;" in tag
    assert "image-rendering: pixelated;" in tag
    assert "width: 32px" not in tag

    custom = g.get_icon_html(
        "SATURN",
        size=48,
        display_size=24,
        alt='SEGA "Saturn" <1>',
        css_class='custom-icon "main"',
    )
    assert 'width="24" height="24"' in custom
    assert "width: 24px; height: 24px;" in custom
    assert 'alt="SEGA &quot;Saturn&quot; &lt;1&gt;"' in custom
    assert 'class="hw-icon custom-icon &quot;main&quot;"' in custom

    decorative = g.get_icon_html("Wii", size=32, alt="")
    assert 'alt=""' in decorative


def test_invalid_inputs_and_missing_icons() -> None:
    assert g.has_icon("UNKNOWN_HW", size=32) is False
    assert g.has_icon("PS5", size=64) is False
    assert g.has_icon("", size=32) is False
    assert g.has_icon("   ", size=32) is False

    with pytest.raises(FileNotFoundError):
        g.get_icon_bytes("UNKNOWN_HW", size=32)

    with pytest.raises(ValueError):
        g.get_icon_bytes("PS5", size=64)

    with pytest.raises(ValueError):
        g.get_icon_bytes("   ", size=32)

    with pytest.raises(ValueError):
        g.get_icon_html("PS5", size=32, display_size=0)
