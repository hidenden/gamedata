import importlib.util
import json
import re
from pathlib import Path

import pytest

EXPORT_SCRIPT = (
    Path(__file__).resolve().parents[1] / "dashboard" / "tools" / "export_notebooks.py"
)
_SPEC = importlib.util.spec_from_file_location("export_notebooks", EXPORT_SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
export_notebooks = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(export_notebooks)


SAMPLE_HTML = """\
<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>ゲーム機販売ダッシュボード</title>
    <script type="module" crossorigin src="https://cdn.jsdelivr.net/npm/@marimo-team/frontend@0.26.1/dist/assets/index-BS9OPV3Q.js"></script>
    <link rel="modulepreload" crossorigin href="https://cdn.jsdelivr.net/npm/@marimo-team/frontend@0.26.1/dist/assets/react-CaKr0epQ.js">
    <link rel="modulepreload" crossorigin href="https://cdn.jsdelivr.net/npm/@marimo-team/frontend@0.26.1/dist/assets/table-BlqJUGTJ.js">
    <link rel="stylesheet" crossorigin href="https://cdn.jsdelivr.net/npm/@marimo-team/frontend@0.26.1/dist/assets/index-rP4HkGp8.css">
  </head>
  <body>
    <div id="root"></div>
    <script data-marimo="true">
      Object.defineProperty(window, "__MARIMO_MOUNT_CONFIG__", { value: {} });
    </script>
  </body>
</html>
"""


def test_inject_pc_gate_defers_entry_and_preloads():
    result = export_notebooks.inject_pc_gate(SAMPLE_HTML)

    # 静的 HTML 上での直接モジュール実行・事前読込は除去される
    assert '<script type="module"' not in result
    assert 'rel="modulepreload"' not in result

    # ゲート UI・スタイル・ブートスクリプトが挿入される
    assert 'id="gh-pc-gate-style"' in result
    assert 'id="gh-pc-gate"' in result
    assert 'id="gh-pc-gate-script"' in result
    assert 'href="/"' in result
    assert 'id="gh-pc-gate-continue"' in result
    assert "PC・タブレットでの閲覧を推奨しています" in result
    assert "(max-height: 500px)" in result

    # 元のマウント設定とスタイルシートは保持される
    assert "__MARIMO_MOUNT_CONFIG__" in result
    assert '<div id="root"></div>' in result
    assert "index-rP4HkGp8.css" in result

    # ブート設定 JSON に元の entry と preloads が格納される
    match = re.search(r"const CONFIG = (\{.*?\});", result)
    assert match is not None
    config = json.loads(match.group(1))
    assert config["entry"].endswith("/index-BS9OPV3Q.js")
    assert len(config["preloads"]) == 2
    assert config["preloads"][0].endswith("/react-CaKr0epQ.js")
    assert config["preloads"][1].endswith("/table-BlqJUGTJ.js")


def test_inject_pc_gate_is_idempotent():
    once = export_notebooks.inject_pc_gate(SAMPLE_HTML)
    twice = export_notebooks.inject_pc_gate(once)
    assert twice == once


def test_inject_pc_gate_raises_when_entry_script_missing():
    broken = re.sub(r'<script\s+type="module"[^>]*></script>', "", SAMPLE_HTML)
    with pytest.raises(ValueError, match="エントリーモジュール"):
        export_notebooks.inject_pc_gate(broken)


def test_inject_pc_gate_escapes_title():
    special = SAMPLE_HTML.replace(
        "<title>ゲーム機販売ダッシュボード</title>",
        "<title>Sales &amp; &quot;Report&quot;</title>",
    )
    result = export_notebooks.inject_pc_gate(special)
    assert '<h1 class="gh-pc-gate-title">Sales &amp; &quot;Report&quot;</h1>' in result
