"""ゲームハードウェアのピクセルアートアイコンを読み込むヘルパー。

アイコン PNG はパッケージデータ（`gamedata/assets/icons/`）として同梱されており、
ローカル開発（marimo edit）、静的 HTML 出力（weekly_report.py）、
ブラウザ上の Pyodide WASM（dashboard/index.py）のいずれでも同一の API で利用できる。
"""

from __future__ import annotations

import base64
from functools import lru_cache
from html import escape
from importlib import resources

ICON_SIZES: tuple[int, ...] = (24, 32, 48)


def _icon_resource(hw_key: str, size: int):
    return resources.files("gamedata").joinpath(
        "assets", "icons", f"{hw_key}_{size}x{size}.png"
    )


def _normalize_args(hw: str, size: int) -> tuple[str, int]:
    if size not in ICON_SIZES:
        raise ValueError(
            f"Unsupported icon size: {size}. Expected one of {ICON_SIZES}."
        )
    hw_key = hw.strip().lower()
    if not hw_key:
        raise ValueError("hw must be a non-empty string.")
    return hw_key, size


def has_icon(hw: str, size: int = 32) -> bool:
    """指定ハードウェア・サイズのアイコンが存在するかを返す。"""
    if size not in ICON_SIZES:
        return False
    hw_key = hw.strip().lower()
    if not hw_key:
        return False
    return _icon_resource(hw_key, size).is_file()


@lru_cache(maxsize=None)
def _read_icon_bytes(hw_key: str, size: int) -> bytes:
    resource = _icon_resource(hw_key, size)
    if not resource.is_file():
        raise FileNotFoundError(
            f"Icon not found for hw={hw_key!r}, size={size}."
        )
    return resource.read_bytes()


def get_icon_bytes(hw: str, size: int = 32) -> bytes:
    """指定ハードウェアのアイコン PNG バイト列を返す。

    Args:
        hw: ハードウェア識別子（例: "PS5", "NS2", "ps5"）。大文字・小文字は区別しない。
        size: アイコンサイズ（24、32、または 48）。

    Returns:
        bytes: PNG 画像のバイト列。
    """
    hw_key, valid_size = _normalize_args(hw, size)
    return _read_icon_bytes(hw_key, valid_size)


@lru_cache(maxsize=None)
def _build_data_uri(hw_key: str, size: int) -> str:
    encoded = base64.b64encode(_read_icon_bytes(hw_key, size)).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def get_icon_data_uri(hw: str, size: int = 32) -> str:
    """指定ハードウェアのアイコンを Base64 Data URI 形式で返す。

    Args:
        hw: ハードウェア識別子（例: "PS5", "NS2"）。
        size: アイコンサイズ（24、32、または 48）。

    Returns:
        str: "data:image/png;base64,..." 形式の文字列。
    """
    hw_key, valid_size = _normalize_args(hw, size)
    return _build_data_uri(hw_key, valid_size)


def get_icon_html(
    hw: str,
    size: int = 32,
    *,
    display_size: int | None = None,
    alt: str | None = None,
    css_class: str = "",
) -> str:
    """指定ハードウェアのアイコンを表示する `<img>` HTML 文字列を返す。

    Args:
        hw: ハードウェア識別子（例: "PS5", "NS2"）。
        size: 読み込む画像リソースのサイズ（24、32、または 48）。
        display_size: HTML 上の表示サイズ（px）。省略時は `size` 属性のみ設定し、
            見出し内など CSS 側のサイズ指定（`1.25em` 等）に追従できる。
        alt: `alt` 属性。省略時は `hw`。装飾用途なら `""` を指定。
        css_class: 追加する CSS クラス名（デフォルトの `hw-icon` に併記される）。

    Returns:
        str: Data URI を埋め込んだ `<img>` タグ文字列。
    """
    uri = get_icon_data_uri(hw, size=size)
    if display_size is not None and display_size <= 0:
        raise ValueError(f"display_size must be positive, got {display_size}.")
    px = size if display_size is None else display_size
    alt_text = escape(hw if alt is None else alt, quote=True)
    classes = ["hw-icon"]
    if css_class.strip():
        classes.append(css_class.strip())
    class_attr = escape(" ".join(classes), quote=True)
    style_parts = [
        "display: inline-block",
        "margin: 0",
        "image-rendering: pixelated",
        "vertical-align: -0.2em",
    ]
    if display_size is not None:
        style_parts.append(f"width: {display_size}px")
        style_parts.append(f"height: {display_size}px")
    style = "; ".join(style_parts) + ";"
    return (
        f'<img src="{uri}" width="{px}" height="{px}" alt="{alt_text}"'
        f' class="{class_attr}" style="{style}" />'
    )
