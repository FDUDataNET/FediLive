# FediLive

[![MIT License](https://img.shields.io/github/license/FDUDataNET/FediLive)](LICENSE)
[![Latest FediLive project release](https://img.shields.io/github/v/release/FDUDataNET/FediLive?label=project%20release&color=brightgreen)](https://github.com/FDUDataNET/FediLive/releases)
[![Python 3.9–3.13](https://img.shields.io/badge/python-3.9--3.13-blue)](docs/multi.md#install)

[Paper · WWW Companion 2025](https://doi.org/10.1145/3701716.3715298) · [Dataset · Zenodo](https://zenodo.org/records/14869106) · [Single guide](https://github.com/FDUDataNET/FediLive/blob/Single/docs/single.md) · [Multi guide](docs/multi.md)

FediLive collects snapshots of public activity across Mastodon instances for a time window you choose. It first looks for the most recent post in that window on each instance’s local public timeline. Subsequent rounds work backwards through earlier posts, one hour at a time.

For each post, including replies, FediLive can retrieve the accounts that reblogged or favourited it. You can use these records to study interactions within and across instances.

## Getting started

Use **Single** for a local crawl with JSON exports. Use **Multi** for distributed collection, conversation context or network analysis. Multi can also run on one machine.

| Feature | [Single](https://github.com/FDUDataNET/FediLive/tree/Single) | [Multi](https://github.com/FDUDataNET/FediLive/tree/Multi) (default) |
|---|---|---|
| Task coordination | Local processes | Shared MongoDB database |
| Data storage | SQLite and JSON exports | MongoDB on each worker |
| Posts, replies, reblogs and favourites | Yes | Yes |
| Conversation context | — | Ancestors and descendants |
| Interaction network tools | — | NetworkX |
| Setup and usage | [Start with Single](https://github.com/FDUDataNET/FediLive/blob/Single/docs/single.md) | [Start with Multi](docs/multi.md) |

To try FediLive without API credentials or MongoDB, [install Multi](docs/multi.md#install) and run the [offline graph example](docs/multi.md#offline-example).

## Dataset and coverage

The [example dataset on Zenodo](https://zenodo.org/records/14869106) covers approximately two weeks of Mastodon activity collected with FediLive.

For a new snapshot, specify the post creation window in UTC. Reblogs, favourites and conversation context reflect what the queried instance returns at retrieval time. An interaction with a post may fall outside the post’s creation window.

Coverage depends on instance discovery, local policies, API availability and rate limits. Check collection logs and instance status before interpreting missing activity. Follow each instance’s access policy and handle collected data in accordance with your research protocol.

## Preprocessing

The [network loader](preprocess/load_network.py) builds a directed graph from prepared JSON files. Each edge points from the account that replied, reblogged or favourited a post to the post’s author. Multiple interactions between the same ordered pair of accounts share one edge.

See the [input formats and analysis example](docs/multi.md#build-an-interaction-network) for preparing records from either branch, loading the graph and measuring cross-instance interactions.

## Citation

FediLive is developed and maintained by the [Big Data and Networking (DataNET) Group](https://fudan-datanet.mysxl.cn/) at Fudan University.

If you use FediLive or the example dataset in your research, please cite our [paper](https://doi.org/10.1145/3701716.3715298).

```bibtex
@inproceedings{Min2025FediLive,
  author    = {Min, Shaojie and Wang, Shaobin and Luo, Yaxiao and Gao, Min and Gong, Qingyuan and Xiao, Yu and Chen, Yang},
  title     = {{FediLive: A Framework for Collecting and Preprocessing Snapshots of Decentralized Online Social Networks}},
  year      = {2025},
  booktitle = {Companion Proceedings of the ACM on Web Conference 2025},
  series    = {WWW '25},
  publisher = {Association for Computing Machinery},
  address   = {New York, NY, USA},
  pages     = {765--768},
  doi       = {10.1145/3701716.3715298},
  url       = {https://doi.org/10.1145/3701716.3715298}
}
```

## License

FediLive is available under the [MIT License](LICENSE).
