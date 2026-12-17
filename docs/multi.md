# Collecting a snapshot with Multi

[Project overview](../README.md) · [Single guide](https://github.com/FDUDataNET/FediLive/blob/Single/docs/single.md) · [Network analysis](#build-an-interaction-network) · [Troubleshooting](#troubleshooting)

Multi coordinates collection through a shared MongoDB database. Each worker claims an instance for one round, fetches posts and saves the results locally. Workers can pick up different instances in subsequent rounds.

## Install

Use the same revision on the central host and each worker. The commands below assume Linux, Bash and Python 3.12. Run them on each participating host.

```bash
git clone --branch Multi https://github.com/FDUDataNET/FediLive.git FediLive-Multi
cd FediLive-Multi
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Run the remaining commands from the repository root. For the [offline example](#offline-example), you can skip database and API setup.

## Configure MongoDB

The scripts use the database name `mastodon` for both connections. Use fresh databases for an independent snapshot to avoid mixing results and progress across collection windows.

[Install MongoDB](https://www.mongodb.com/docs/manual/installation/) and configure the following connections in [`config/config.yaml`](../config/config.yaml). Each section takes `host`, `port`, `username` and `password`.

| Setting | Where it points | What it stores |
|---|---|---|
| `mongodb_central` | The same server for all workers | Instance names, task status, rounds and post ID ranges |
| `mongodb_local` | The worker’s own server | Posts, reblogs, favourites, conversation context and errors |

**One machine.** Point both sections to the same MongoDB server, for example `127.0.0.1` with the port your server listens on. Run all steps on this machine.

**Multiple machines.** Make the central server reachable from the workers over a protected private connection. Keep each worker’s local database private.

Check the port in each section. Both template entries use `27018`. The [connection code](../fetcher/config.py) builds a MongoDB URI with the default authentication database (`admin`). Percent-encode reserved URI characters in credentials.

Enable authentication, restrict access to the participating hosts and use an application account with read/write access to `mastodon`. See the [MongoDB security checklist](https://www.mongodb.com/docs/manual/administration/security-checklist/).

## Configure API access

> [!WARNING]
> Workers send bearer tokens to the instances they query. Each recipient can read the token. Tokens are selected by worker or process, independently of the destination domain. Use dedicated, revocable credentials with minimal permissions and restrict requests to trusted destinations. Respect each instance’s access policy. Git tracks both the configuration and the default token file. Keep secrets out of commits and protect console logs, which can contain token fragments.

| Setting | Value |
|---|---|
| `api.central_token` | [instances.social token](https://instances.social/api/token) for discovery on the central host |
| `api.email` | Contact address sent with timeline and context requests |
| `paths.instances_list` | Export of discovered names, default `instances_list.txt` |
| `paths.token_list` | Worker file containing [Mastodon access tokens](https://docs.joinmastodon.org/client/token/), one per line with no blank lines. The default is `tokens/token_list.txt`. |
| `logging.level` and `logging.file` | Log level and path, default `INFO` and `logs/app.log` |
| `whitelist` | Instances to retry after failures. Use `whitelist: []` on every worker for a restricted first run. |

The token file must contain at least one token. With a single token, use `--id 0` for timelines and context. Token selection depends on the script.

| Script | How it selects a token |
|---|---|
| `livefeeds_worker.py` | All child processes share the token at `id % number_of_tokens`. |
| `reblog_favourite.py` | Each child uses its process index modulo the token count. The script ignores `--id`. |
| `context.py` | All child processes use the zero-based index `--id` directly. It must be less than the token count. |

## Discover instances

Run once on the **central host**.

```bash
python fetcher/masto_list_fetcher.py
```

Discovery writes `mastodon.instances` and exports the names to `instances_list.txt`. It skips existing names, preserving their crawl state. Workers read the collection, so editing the text file will not change which instances they contact.

For a restricted first run on a **fresh database**, set `whitelist: []` on every worker. Then use `mongosh` on the central server to limit the crawl to trusted instances. Replace the example domain with a name from the discovery output.

```javascript
const instances = db.getSiblingDB("mastodon").instances
const targets = ["social.example.org"]
if (targets.length && instances.countDocuments({name: {$in: targets}}) === targets.length) {
  instances.updateMany({name: {$nin: targets}}, {$set: {processable: false}})
} else {
  throw new Error("Check the target names against instances_list.txt")
}
```

## Collect posts

On **each worker**, use the same UTC start and end times. Replace the example dates with a recent window. Both bounds are inclusive and apply to post creation times. `--processnum` sets the number of local child processes.

```bash
python fetcher/livefeeds_worker.py --id 0 --processnum 2 \
  --start "2026-12-01 12:00:00" --end "2026-12-01 13:00:00"
```

Round 0 looks for the newest post in the window on each instance. Later rounds work backwards in intervals of up to one hour. Each worker writes posts to its local `mastodon.livefeeds` collection. The central database tracks progress across workers.

### Check progress and stop workers

The timeline workers keep polling when the queue is empty. A single “No more instances to process” message can occur while another worker is still collecting posts.

In `mongosh` on the **central server**, inspect the queue. Set `maxRound` to the duration in hours rounded up, which is `1` for the example above.

```javascript
const queue = db.getSiblingDB("mastodon").instances
const maxRound = 1
printjson({
  claimed: queue.countDocuments({livefeeds_status: "read"}),
  eligible: queue.countDocuments({
    livefeeds_status: "pending", processable: true, round: {$lt: maxRound}
  }),
  busy: queue.countDocuments({processable: "server_busy"}),
  disabled: queue.countDocuments({processable: false})
})
```

Review busy and disabled instances. Once `claimed` and `eligible` stay at zero and no further retries are expected, stop the idle timeline workers on each host with Ctrl+C. Interrupting an active worker can leave a task marked `read`.

## Fetch interactions and conversation context

Run either or both commands on **every worker that holds posts**. These steps query the posts in that worker’s local database. Results reflect what the instance returns at retrieval time and can include interactions outside the original time window.

```bash
python fetcher/reblog_favourite.py --processnum 2
python fetcher/context.py --processnum 2 --id 0
```

| Local collection in `mastodon` | Contents |
|---|---|
| `livefeeds` | Posts, including `account`, `instance_name`, `id` and the processing flags `status` and `context_status` |
| `boostersfavourites` | Nonempty results for accounts that reblogged or favourited a post |
| `context` | Nonempty sets of ancestors or descendants returned by the instance |
| `error_log` | Errors recorded by the worker |

Join the first three collections on `sid`, the instance name and local post ID separated by `#`. Gather records from all workers for a combined snapshot. Multi leaves the results in MongoDB and has no automatic JSON export.

## Build an interaction network

The [network loader](../preprocess/load_network.py) reads UTF-8 JSON arrays of objects directly inside a directory. Each account object needs a `url`. You can supply an `instance` field or let the loader infer the hostname from the URL.

| Filename pattern | Fields in each record | Edge direction |
|---|---|---|
| `reply*.json` | `acct` and `reply_to_acct` | Reply author → parent post author |
| `boostersfavourites*.json` | `acct` plus lists of accounts in `reblogs` and `favourites` | Reblogger or favouriter → post author |

### Offline example

From the Multi repository root, run this example in Python after installing the dependencies. It creates two temporary records. Alice replies to Bob and Bob reblogs Alice. The result has two accounts, two directed edges and two cross-instance edges.

```python
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from preprocess.load_network import load_interaction_network
from preprocess.measure import analyze_cross_instance_statistics

alice = {"url": "https://a.example/@alice"}
bob = {"url": "https://b.example/@bob"}
replies = [{"acct": alice, "reply_to_acct": bob}]
reactions = [{"acct": alice, "reblogs": [bob], "favourites": []}]

with TemporaryDirectory() as directory:
    data = Path(directory)
    (data / "reply.json").write_text(json.dumps(replies), encoding="utf-8")
    (data / "boostersfavourites.json").write_text(json.dumps(reactions), encoding="utf-8")
    graph = load_interaction_network(data)

print(graph.number_of_nodes(), graph.number_of_edges())
print(analyze_cross_instance_statistics(graph))
```

### Prepare collected records

- **Multi.** Join `boostersfavourites` to `livefeeds` by `sid`. Use the post’s `account` object as `acct` and keep `reblogs` and `favourites` as arrays.
- **Single.** Join the two JSON exports by `sid`. Decode the JSON strings `account`, `boosts` and `favourites` with `json.loads` and map them to `acct`, `reblogs` and `favourites`, respectively.
- **Replies from either branch.** Use the reply author as `acct`. Resolve `in_reply_to_id` on the same instance and use the parent post’s author as `reply_to_acct`. A parent may be outside the snapshot. Omit unresolved pairs from the network and track them separately.

Save the prepared arrays under `data/` using the filename patterns above. To check the graph size, run the following command.

```bash
python preprocess/load_network.py --data_dir ./data
```

The command prints node and edge counts. For analysis in Python, use `graph = load_interaction_network("./data")` with the imports above. The loader builds a NetworkX `DiGraph`, so repeated interactions in one direction between two accounts collapse into a single edge. Its `interaction` attribute holds the last type loaded.

## Troubleshooting

| Symptom | What to check |
|---|---|
| A worker finds no tasks | Check the central host, port, instance count, round limit and existing `read` claims. Confirm the original worker has stopped before investigating a stale claim. |
| Some instances stop responding | Check `logs/app.log`, `error.log` and the central `processable` field. Repeated HTTP 429 or 503 responses can trigger `server_busy`. Other failures can set `processable` to `false`. |
| Interaction results are missing | Check each worker’s local database. Empty reblog and favourite lists can produce `status: "fail"`. A post with no visible replies or ancestors can have `context_status: "completed"` without a context record. |
| The graph is empty | Check the directory, filename prefixes and nested account URLs. Raw database exports need the conversion above. |

## Maintenance

### Retry selected instances

The timeline worker checks `whitelist` on startup and every 250 seconds. It sets matching disabled instances back to `processable: true` and decrements their round. Workers can also contact instances outside this list. To trigger one check manually, run `python fetcher/reactivate_whitelist.py` on one host connected to the central database.

### Reset a crawl

> [!CAUTION]
> **This operation deletes data.** Stop all workers and back up the central database, every worker database and logs before using [`reboot.py`](../fetcher/reboot.py). To resume the same snapshot, keep the existing state and restart workers with the original time window.

Running `python fetcher/reboot.py` affects both configured connections. It resets rounds, ID ranges and retry counts centrally and re-enables **all** instances. It drops `livefeeds`, `boostersfavourites` and `context` only on the configured local database and removes `./error.log` and `./logs/app.log` on that host.

To clear every worker’s results, run the script once per distinct local database. The script leaves `livefeeds_status` and the local `error_log` collection intact. Inspect outstanding claims and reapply any target restrictions before starting a new crawl.
