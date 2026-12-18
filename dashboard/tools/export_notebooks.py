"""各 marimo notebook を public/dashboard に単一 HTML として出力する。"""

import argparse
import html
import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
NOTEBOOKS = ROOT / "dashboard/notebooks"
OUTPUT = ROOT / "public/dashboard"

_ENTRY_SCRIPT_RE = re.compile(
    r'<script\b(?=[^>]*\btype="module")(?=[^>]*\bsrc="(?P<src>[^"]+)")[^>]*>\s*</script>'
)
_MODULEPRELOAD_RE = re.compile(
    r'<link\b(?=[^>]*\brel="modulepreload")(?=[^>]*\bhref="(?P<href>[^"]+)")[^>]*\/?>'
)
_TITLE_RE = re.compile(r"<title>(?P<title>[^<]+)</title>")
_GATE_MARKER = 'id="gh-pc-gate"'

_GATE_STYLE = """\
    <style id="gh-pc-gate-style">
      html.gh-gate-active,
      html.gh-gate-active body {
        margin: 0;
        padding: 0;
        min-height: 100%;
        background: #f4f7f9;
        color: #1f2328;
      }
      html.gh-gate-active #root {
        display: none !important;
      }
      #gh-pc-gate {
        display: none;
        box-sizing: border-box;
        min-height: 100dvh;
        width: 100%;
        padding: 20px 16px 32px;
        align-items: center;
        justify-content: center;
        font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI",
          "Hiragino Sans", "Hiragino Kaku Gothic ProN", "Yu Gothic",
          "Noto Sans JP", sans-serif;
        line-height: 1.65;
        background: #f4f7f9;
        color: #1f2328;
      }
      html.gh-gate-active #gh-pc-gate {
        display: flex;
      }
      #gh-pc-gate *,
      #gh-pc-gate *::before,
      #gh-pc-gate *::after {
        box-sizing: border-box;
      }
      #gh-pc-gate .gh-pc-gate-card {
        width: 100%;
        max-width: 520px;
        background: #ffffff;
        border: 1px solid #8196ae45;
        border-radius: 16px;
        overflow: hidden;
        box-shadow: 0 10px 30px rgba(16, 29, 53, 0.1);
      }
      #gh-pc-gate .gh-pc-gate-hero {
        position: relative;
        isolation: isolate;
        overflow: hidden;
        background: linear-gradient(112deg, #101d35 35%, #14375a 78%, #115467);
        padding: 20px 22px;
        color: #ffffff;
      }
      #gh-pc-gate .gh-pc-gate-hero::before {
        content: "";
        position: absolute;
        inset: 0;
        z-index: -1;
        background: radial-gradient(#88fff854 1px, transparent 1px) 0 0 / 13px 13px;
        mask-image: linear-gradient(100deg, transparent 35%, black);
      }
      #gh-pc-gate .gh-pc-gate-badge {
        display: inline-block;
        font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
        letter-spacing: 0.14em;
        color: #72f0d5;
      }
      #gh-pc-gate .gh-pc-gate-title {
        margin: 6px 0 0;
        font-size: 20px;
        line-height: 1.35;
        font-weight: 750;
        letter-spacing: 0.03em;
        color: #ffffff;
      }
      #gh-pc-gate .gh-pc-gate-body {
        padding: 22px;
      }
      #gh-pc-gate .gh-pc-gate-heading {
        margin: 0 0 10px;
        padding-left: 10px;
        border-left: 4px solid #13b39f;
        font-size: 17px;
        line-height: 1.4;
        font-weight: 700;
        color: #1f2328;
      }
      #gh-pc-gate .gh-pc-gate-lead {
        margin: 0 0 14px;
        font-size: 14px;
        color: #374151;
      }
      #gh-pc-gate .gh-pc-gate-list {
        margin: 0 0 16px;
        padding: 12px 14px 12px 28px;
        border-radius: 10px;
        background: #f0f7f6;
        border: 1px solid #b7d6d1;
        font-size: 13.5px;
        color: #1f2937;
      }
      #gh-pc-gate .gh-pc-gate-list li {
        margin: 4px 0;
        list-style: disc;
      }
      #gh-pc-gate .gh-pc-gate-window-hint {
        margin: 0 0 16px;
        padding: 10px 12px;
        border-radius: 8px;
        background: #eef6ff;
        border: 1px solid #bfdbfe;
        font-size: 13px;
        color: #1e3a5f;
      }
      #gh-pc-gate .gh-pc-gate-actions {
        display: flex;
        flex-direction: column;
        gap: 10px;
      }
      #gh-pc-gate .gh-pc-gate-btn {
        display: flex;
        align-items: center;
        justify-content: center;
        width: 100%;
        min-height: 46px;
        padding: 10px 16px;
        border-radius: 10px;
        font-size: 14.5px;
        font-weight: 650;
        text-decoration: none;
        cursor: pointer;
        transition: background-color 0.15s ease, border-color 0.15s ease, opacity 0.15s ease;
      }
      #gh-pc-gate .gh-pc-gate-primary {
        background: #138a7c;
        border: 1px solid #138a7c;
        color: #ffffff;
      }
      #gh-pc-gate .gh-pc-gate-primary:hover {
        background: #0f7367;
        border-color: #0f7367;
      }
      #gh-pc-gate .gh-pc-gate-secondary {
        background: transparent;
        border: 1px solid #8196ae66;
        color: #1f2328;
      }
      #gh-pc-gate .gh-pc-gate-secondary:hover {
        background: #13bea512;
        border-color: #13b39f;
      }
      #gh-pc-gate .gh-pc-gate-secondary:disabled {
        opacity: 0.65;
        cursor: wait;
      }
      #gh-pc-gate .gh-pc-gate-note {
        margin: 12px 0 0;
        font-size: 12px;
        color: #656d76;
      }
      #gh-pc-gate .gh-pc-gate-status {
        margin: 10px 0 0;
        font-size: 13px;
        font-weight: 600;
        color: #155951;
      }
      #gh-pc-gate .gh-pc-gate-status.is-error {
        color: #b42318;
      }
      @media (prefers-color-scheme: dark) {
        html.gh-gate-active,
        html.gh-gate-active body,
        #gh-pc-gate {
          background: #0f1419;
          color: #eceeed;
        }
        #gh-pc-gate .gh-pc-gate-card {
          background: #151c24;
          border-color: rgba(148, 163, 184, 0.24);
          box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45);
        }
        #gh-pc-gate .gh-pc-gate-heading {
          border-left-color: #2dd4bf;
          color: #eceeed;
        }
        #gh-pc-gate .gh-pc-gate-lead {
          color: #cbd5e1;
        }
        #gh-pc-gate .gh-pc-gate-list {
          background: rgba(20, 44, 42, 0.72);
          border-color: rgba(45, 212, 191, 0.28);
          color: #e2e8f0;
        }
        #gh-pc-gate .gh-pc-gate-window-hint {
          background: rgba(30, 58, 95, 0.45);
          border-color: rgba(96, 165, 250, 0.35);
          color: #dbeafe;
        }
        #gh-pc-gate .gh-pc-gate-primary {
          background: #149687;
          border-color: #2dd4bf55;
          color: #ffffff;
        }
        #gh-pc-gate .gh-pc-gate-primary:hover {
          background: #13b39f;
        }
        #gh-pc-gate .gh-pc-gate-secondary {
          border-color: rgba(148, 163, 184, 0.35);
          color: #eceeed;
        }
        #gh-pc-gate .gh-pc-gate-secondary:hover {
          background: rgba(45, 212, 191, 0.12);
          border-color: #2dd4bf;
        }
        #gh-pc-gate .gh-pc-gate-note {
          color: #94a3b8;
        }
        #gh-pc-gate .gh-pc-gate-status {
          color: #5eead4;
        }
        #gh-pc-gate .gh-pc-gate-status.is-error {
          color: #fda4af;
        }
      }
    </style>
"""


def _build_gate_body(title: str, entry_src: str, preloads: list[str]) -> str:
    escaped_title = html.escape(title)
    boot_config = json.dumps(
        {"entry": entry_src, "preloads": preloads},
        ensure_ascii=True,
    ).replace("</", "<\\/")
    return f"""\
    <div id="gh-pc-gate" role="region" aria-label="PC・タブレット推奨のご案内">
      <div class="gh-pc-gate-card">
        <div class="gh-pc-gate-hero">
          <span class="gh-pc-gate-badge">PC / TABLET RECOMMENDED</span>
          <h1 class="gh-pc-gate-title">{escaped_title}</h1>
        </div>
        <div class="gh-pc-gate-body">
          <h2 class="gh-pc-gate-heading">PC・タブレットでの閲覧を推奨しています</h2>
          <p class="gh-pc-gate-lead">
            このダッシュボードは広い画面表示を前提としており、ブラウザ上で分析プログラム（Python / WebAssembly）を直接実行します。
          </p>
          <ul class="gh-pc-gate-list">
            <li>スマートフォンの狭い画面では表示崩れや操作制限が発生します。</li>
            <li>初回読み込みに時間がかかり、端末によってはブラウザが終了する場合があります。</li>
            <li>スマホでの閲覧には、軽量な静的HTMLの「週販レポート一覧」をおすすめします。</li>
          </ul>
          <p id="gh-pc-gate-window-hint" class="gh-pc-gate-window-hint" hidden></p>
          <div class="gh-pc-gate-actions">
            <a class="gh-pc-gate-btn gh-pc-gate-primary" href="/">週販レポート一覧を見る（スマホ対応）</a>
            <button id="gh-pc-gate-continue" class="gh-pc-gate-btn gh-pc-gate-secondary" type="button">
              このままダッシュボードを開く
            </button>
          </div>
          <p class="gh-pc-gate-note">
            ※ 続行するとデータ分析環境（数十MB）の読み込みを開始します。
          </p>
          <p id="gh-pc-gate-status" class="gh-pc-gate-status" role="status" aria-live="polite" hidden></p>
        </div>
      </div>
    </div>
    <script id="gh-pc-gate-script">
      (() => {{
        const CONFIG = {boot_config};
        const STORAGE_KEY = "gh-dashboard-allow-mobile";
        const gate = document.getElementById("gh-pc-gate");
        const continueBtn = document.getElementById("gh-pc-gate-continue");
        const statusEl = document.getElementById("gh-pc-gate-status");
        const windowHint = document.getElementById("gh-pc-gate-window-hint");
        const params = new URLSearchParams(window.location.search);
        const forceGate = params.get("gate") === "1";
        const forceOpen = params.get("force") === "1" || params.get("desktop") === "1";

        let allowStored = false;
        try {{
          allowStored = window.sessionStorage.getItem(STORAGE_KEY) === "1";
        }} catch (_err) {{
          allowStored = false;
        }}

        const touchQuery = window.matchMedia("(hover: none) and (pointer: coarse)");
        const narrowQuery = window.matchMedia("(max-width: 767px)");
        const shortQuery = window.matchMedia("(max-height: 500px)");
        const isSmallViewport = () =>
          narrowQuery.matches || (touchQuery.matches && shortQuery.matches);
        const shouldGate = forceGate || (!forceOpen && !allowStored && isSmallViewport());

        let booting = false;
        function bootMarimo(fromButton) {{
          if (booting) return;
          booting = true;

          if (fromButton && continueBtn) {{
            continueBtn.disabled = true;
            continueBtn.textContent = "ダッシュボードを読み込んでいます…";
          }}
          if (fromButton && statusEl) {{
            statusEl.hidden = false;
            statusEl.classList.remove("is-error");
            statusEl.textContent = "分析環境を初期化しています。しばらくお待ちください…";
          }}

          for (const href of CONFIG.preloads) {{
            const link = document.createElement("link");
            link.rel = "modulepreload";
            link.crossOrigin = "anonymous";
            link.href = href;
            document.head.appendChild(link);
          }}

          const script = document.createElement("script");
          script.type = "module";
          script.crossOrigin = "anonymous";
          script.src = CONFIG.entry;
          script.onload = () => {{
            document.documentElement.classList.remove("gh-gate-active");
            if (gate) gate.remove();
          }};
          script.onerror = () => {{
            booting = false;
            if (continueBtn) {{
              continueBtn.disabled = false;
              continueBtn.textContent = "このままダッシュボードを開く";
            }}
            if (statusEl) {{
              statusEl.hidden = false;
              statusEl.classList.add("is-error");
              statusEl.textContent = "読み込みに失敗しました。通信環境をご確認のうえ再度お試しください。";
            }}
          }};
          document.head.appendChild(script);
        }}

        if (!shouldGate) {{
          if (gate) gate.remove();
          bootMarimo(false);
          return;
        }}

        document.documentElement.classList.add("gh-gate-active");
        if (windowHint && !forceGate && narrowQuery.matches) {{
          if (!touchQuery.matches) {{
            windowHint.textContent =
              "PC・Macをご利用の場合は、ブラウザのウィンドウ幅を768px以上に広げるとそのままダッシュボードが開きます。";
            windowHint.hidden = false;
          }} else if (!shortQuery.matches) {{
            windowHint.textContent =
              "小型タブレット（縦向き）や分割表示をご利用の場合は、端末を横向きにするか表示幅を広げるとそのまま開きます。";
            windowHint.hidden = false;
          }}
        }}

        if (continueBtn) {{
          continueBtn.addEventListener("click", () => {{
            try {{
              window.sessionStorage.setItem(STORAGE_KEY, "1");
            }} catch (_err) {{
              // プライベートブラウズ等で sessionStorage が使えない場合はそのまま起動
            }}
            bootMarimo(true);
          }});
        }}

        if (!forceGate) {{
          const onViewportChange = () => {{
            if (!isSmallViewport()) {{
              bootMarimo(false);
            }}
          }};
          if (typeof narrowQuery.addEventListener === "function") {{
            narrowQuery.addEventListener("change", onViewportChange);
          }}
          if (typeof shortQuery.addEventListener === "function") {{
            shortQuery.addEventListener("change", onViewportChange);
          }}
        }}
      }})();
    </script>
"""


def inject_pc_gate(html_text: str) -> str:
    """marimo html-wasm 出力に PC 推奨ゲートを組み込む。

    スマホ・タブレット等のタッチ主体端末や狭小画面では、marimo の
    フロントエンドモジュールと Pyodide を自動起動せず案内画面を表示する。
    """
    if _GATE_MARKER in html_text:
        return html_text

    entry_matches = list(_ENTRY_SCRIPT_RE.finditer(html_text))
    if len(entry_matches) != 1:
        raise ValueError(
            f"marimo エントリーモジュール script が一意に特定できません (件数: {len(entry_matches)})"
        )
    entry_src = entry_matches[0].group("src")

    preloads = [m.group("href") for m in _MODULEPRELOAD_RE.finditer(html_text)]
    title_match = _TITLE_RE.search(html_text)
    title = (
        html.unescape(title_match.group("title").strip())
        if title_match
        else "国内ゲーム機販売ダッシュボード"
    )

    updated = _ENTRY_SCRIPT_RE.sub("", html_text, count=1)
    updated = _MODULEPRELOAD_RE.sub("", updated)

    if "</head>" not in updated or "</body>" not in updated:
        raise ValueError("出力 HTML に </head> または </body> が見つかりません")

    updated = updated.replace("</head>", f"{_GATE_STYLE}</head>", 1)
    gate_body = _build_gate_body(title=title, entry_src=entry_src, preloads=preloads)
    updated = updated.replace("</body>", f"{gate_body}</body>", 1)
    return updated


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("notebook", nargs="?", type=Path, help="個別に出力する notebook")
    args = parser.parse_args()
    notebooks = [args.notebook.resolve()] if args.notebook else sorted(
        path
        for path in NOTEBOOKS.rglob("*.py")
        if "__marimo__" not in path.relative_to(NOTEBOOKS).parts
    )
    if not notebooks:
        raise SystemExit(f"notebook が見つかりません: {NOTEBOOKS}")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT) as tmp:
        stage = Path(tmp)
        for notebook in notebooks:
            target = stage / notebook.relative_to(NOTEBOOKS).with_suffix(".html")
            target.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                [
                    sys.executable, "-m", "marimo", "export", "html-wasm", str(notebook),
                    "--mode", "run", "--single-file", "--no-execute", "-o", str(target),
                ],
                # html-wasm は相対指定の Custom CSS を作業ディレクトリから読む。
                cwd=notebook.parent,
                check=True,
            )
            exported = target.read_text(encoding="utf-8")
            target.write_text(inject_pc_gate(exported), encoding="utf-8")
        for html_path in stage.rglob("*.html"):
            target = OUTPUT / html_path.relative_to(stage)
            target.parent.mkdir(parents=True, exist_ok=True)
            html_path.replace(target)


if __name__ == "__main__":
    main()
