# FediLive · Single

[![MIT License](https://img.shields.io/github/license/FDUDataNET/FediLive)](LICENSE)
[![Latest FediLive project release](https://img.shields.io/github/v/release/FDUDataNET/FediLive?label=project%20release&color=brightgreen)](https://github.com/FDUDataNET/FediLive/releases)
[![Python 3.9–3.13](https://img.shields.io/badge/python-3.9--3.13-blue)](docs/single.md#install)

[Single guide](docs/single.md) · [Project overview](https://github.com/FDUDataNET/FediLive/blob/Multi/README.md) · [Dataset](https://zenodo.org/records/14869106) · [Citation](https://github.com/FDUDataNET/FediLive/blob/Multi/README.md#citation)

Collect public Mastodon posts and replies across instances from a single machine. FediLive stores crawl progress and results in a local SQLite database and exports posts, reblogs and favourites to JSON.

## Getting started

Follow the [Single guide](docs/single.md) to configure API access, choose a UTC time window and run your first collection. No MongoDB server is required.

| Step | Default output |
|---|---|
| [Discover instances](docs/single.md#discover-instances) | `mastodon_instances.db` and `instances_list.txt` |
| [Collect posts](docs/single.md#collect-posts) | `output.json` |
| [Fetch reblogs and favourites](docs/single.md#fetch-reblogs-and-favourites) | `reblog_favourite.json` |

For distributed collection or conversation context, use the [Multi branch](https://github.com/FDUDataNET/FediLive/tree/Multi). Its [network analysis tools](https://github.com/FDUDataNET/FediLive/blob/Multi/docs/multi.md#build-an-interaction-network) can also use prepared records from Single exports.

## Research and license

If you use FediLive or its example dataset, please cite the [WWW Companion 2025 paper](https://doi.org/10.1145/3701716.3715298). The software is available under the [MIT License](LICENSE).
