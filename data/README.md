# data/

Local working data. Not committed.

| Path | Contents | Tracked? |
|---|---|---|
| `raw/` | Source text as downloaded (Reddit, app-store reviews, YouTube comments, Kaggle) | gitignored |
| `cache/` | Embedding and API-response caches | gitignored |
| `processed/` | Deduped records, theme assignments, pipeline outputs | gitignored |

`*.parquet`, `*.npy`, `*.pt` and `*.safetensors` are gitignored anywhere in the repo.
Respect each source's terms of service when collecting data.
