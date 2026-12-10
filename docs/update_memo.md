## marimoのアップデート

```shell
uv add "marimo>=0.26.1"
# またはツールとして入れている場合
uv tool upgrade marimo
```

実際に使ってるのは `uv add` の方

## marimo-pairのアップデート

```shell
npx skills upgrade marimo-team/marimo-pair
# Node.js を使わず uv で管理している場合
uvx deno -A npm:skills add marimo-team/marimo-pair
```

使ってるのは uvx denoの方