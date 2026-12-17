# Collecting a snapshot with Single

[Single overview](../README.md) · [Compare branches](https://github.com/FDUDataNET/FediLive/blob/Multi/README.md#getting-started) · [Multi guide](https://github.com/FDUDataNET/FediLive/blob/Multi/docs/multi.md)

Single uses a local SQLite database for both crawl progress and results. Run all commands from the same checkout. For an independent snapshot, use a fresh working directory so you preserve the earlier database and exports.

## Install

The examples use Linux, Bash and Python 3.12. Python’s SQLite library must support [`UPDATE … RETURNING`](https://www.sqlite.org/lang_returning.html) (SQLite 3.35 or later).

```bash
git clone --branch Single https://github.com/FDUDataNET/FediLive.git FediLive-Single
cd FediLive-Single
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -c 'import sqlite3; print(sqlite3.sqlite_version)'
```

Run the following commands from the repository root so Python can resolve the package imports and locate the configuration file.

## Configure access

Edit [`config/config.yaml`](../config/config.yaml). Obtain separate credentials for discovery and timeline requests.

| Setting | Value |
|---|---|
| `api.instance_token` | [instances.social API token](https://instances.social/api/token) for discovering instances |
| `api.livefeeds_token` | [Mastodon access token](https://docs.joinmastodon.org/client/token/) for timeline and interaction requests |
| `api.email` | Contact address included in requests to instances |
| `paths.instances_list` | File for the discovered names, default `instances_list.txt` |
| `paths.output_file` | Optional path for the posts export, default `output.json` |
| `logging.level` and `logging.file` | Log level and path, default `INFO` and `logs/app.log` |

> [!WARNING]
> Single sends the same Mastodon bearer token to every instance it queries. Each recipient can read that token. Use a dedicated, revocable credential with minimal permissions, restrict requests to trusted destinations and respect each instance’s collection policy. Keep credentials out of commits. Git tracks `config/config.yaml`.

## Discover instances

```bash
python -m fetcher.masto_list_fetcher
```

This creates `mastodon_instances.db` in the working directory and writes the instance names to `instances_list.txt`. Running discovery again adds new instances and retains progress for existing ones.

Workers select instances from the database. Editing the text export has no effect on the crawl. For a first run on a **fresh database**, you can restrict collection to specific instances. Replace the example domain with a trusted name from the discovery output before running this snippet.

```bash
python - <<'PY'
import sqlite3

targets = {"social.example.org"}
with sqlite3.connect("mastodon_instances.db") as db:
    known = {row[0] for row in db.execute("SELECT name FROM instances")}
    if not targets or not targets <= known:
        raise SystemExit("Choose one or more names from instances_list.txt")
    db.executemany("UPDATE instances SET processable = 0 WHERE name = ?",
                   [(name,) for name in known - targets])
PY
```

## Collect posts

This example uses GNU `date` to select the preceding hour. Both bounds are inclusive and use UTC in `YYYY-MM-DD HH:MM:SS` format. Supply `--start` and optionally `--end`. The end time defaults to the current UTC time.

```bash
python -m fetcher.livefeeds_worker --processnum 1 \
  --start "$(date -u -d '1 hour ago' '+%Y-%m-%d %H:%M:%S')" \
  --end "$(date -u '+%Y-%m-%d %H:%M:%S')"
```

The worker queries local public timelines, saves matching posts in `livefeeds` and exports the table to `output.json`. Check the file and `logs/app.log` for coverage before proceeding.

> [!NOTE]
> `--processnum` controls local child processes. The timeline worker passes an open SQLite connection to its children, even with one process. This can cause pickling errors with `spawn` or `forkserver` and [database integrity issues with `fork`](https://www.sqlite.org/howtocorrupt.html). Keep backups and check results. For coordinated collection across machines, use [Multi](https://github.com/FDUDataNET/FediLive/blob/Multi/docs/multi.md).

## Fetch reblogs and favourites

After collecting posts, retrieve the accounts that reblogged or favourited each post.

```bash
python -m fetcher.reblog_favourite --processnum 1 --output reblog_favourite.json
```

This exports the `booster_favouriter` table. The lists reflect the accounts visible at retrieval time. The post creation window does not constrain when the interactions occurred.

## Work with the exports

Both commands write JSON arrays containing the full corresponding table and overwrite the destination file. Join records on `sid`, which combines the instance name and the local post ID, for example `social.example.org#123`. The fields `account`, `boosts` and `favourites` contain JSON-encoded strings.

The following Python example prints the post ID, author URL, reblogger count and favouriter count for each post with a matching interaction record.

```python
import json
from pathlib import Path

posts = json.loads(Path("output.json").read_text(encoding="utf-8"))
interactions = json.loads(Path("reblog_favourite.json").read_text(encoding="utf-8"))
by_id = {row["sid"]: row for row in interactions}
for post in posts:
    row = by_id.get(post["sid"])
    if row is None:
        continue
    author = json.loads(post["account"])["url"]
    boosts = json.loads(row["boosts"])
    favourites = json.loads(row["favourites"])
    print(post["sid"], author, len(boosts), len(favourites))
```

To analyse a network, follow the [record conversion and graph example](https://github.com/FDUDataNET/FediLive/blob/Multi/docs/multi.md#build-an-interaction-network) in the Multi guide.

## Troubleshooting

| Symptom | What to check |
|---|---|
| Discovery returns no names | Check the instances.social token, network connectivity and `logs/app.log`. |
| SQLite reports a syntax error near `RETURNING` | Check the SQLite version printed by Python in the active virtual environment. |
| A run finishes with few or no posts | Inspect `instances.processable`, the `error_log` table and the UTC window. A completion message alone does not establish coverage. |
| A new window produces old results | Check whether the working directory already contains `mastodon_instances.db`. Changing the output filename leaves the stored rounds and posts intact. |
