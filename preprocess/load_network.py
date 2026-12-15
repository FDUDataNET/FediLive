import json
import networkx as nx
from pathlib import Path
import argparse
from urllib.parse import urlparse
from tqdm import tqdm


def extract_instance(user_url):
    """Use the account URL hostname when no instance metadata is available."""
    if not isinstance(user_url, str):
        return "unknown"
    try:
        return urlparse(user_url).hostname or "unknown"
    except ValueError:
        return "unknown"


def _add_account(graph, account, *, keep_attributes=False):
    """Prefer explicit instance metadata over a previously inferred hostname."""
    url = account["url"]
    instance = account.get("instance")
    if not instance or instance == "unknown":
        instance = graph.nodes.get(url, {}).get("instance")
    if not instance or instance == "unknown":
        instance = extract_instance(url)

    attributes = dict(account) if keep_attributes else {}
    attributes["instance"] = instance
    graph.add_node(url, **attributes)


def _iter_records(json_files, description):
    """Yield JSON objects and report invalid input at its source."""
    for file_path in tqdm(json_files, desc=description, disable=None, unit="file"):
        with open(file_path, encoding="utf-8") as stream:
            try:
                data = json.load(stream)
            except json.JSONDecodeError as exc:
                raise json.JSONDecodeError(
                    f"{file_path}: {exc.msg}", exc.doc, exc.pos
                ) from exc
            except UnicodeDecodeError as exc:
                raise ValueError(f"{file_path}: invalid UTF-8: {exc}") from exc

        if not isinstance(data, list):
            raise ValueError(f"{file_path}: expected a JSON array of records")
        for index, entry in enumerate(data):
            if not isinstance(entry, dict):
                raise ValueError(f"{file_path}: expected an object at index {index}")
            yield entry


def load_replies_to_network(json_files, G:nx.DiGraph=None):
    """
    Load reply data from multiple JSON files into a NetworkX directed graph.

    Parameters
    -----------
    json_files : list of str
        List of file paths containing reply data in JSON format.
    G : nx.DiGraph, optional
        A directed graph where nodes represent users and edges represent replies.
        If not provided, a new directed graph is created. Default is None.

    Returns
    --------
    nx.DiGraph
        A directed graph where nodes represent users and edges represent replies.
    """
    if not G:
        G = nx.DiGraph()

    for entry in _iter_records(json_files, "Loading replies"):
        # Extract the unique user IDs based on the 'url' field
        user_url = entry.get("acct", {}).get("url")
        reply_to_url = entry.get("reply_to_acct", {}).get("url")

        # Skip if required fields are missing
        if not user_url or not reply_to_url:
            continue

        _add_account(G, entry["acct"])
        _add_account(G, entry["reply_to_acct"])

        # Add a directed edge from the replier to the user they replied to
        G.add_edge(user_url, reply_to_url, interaction="reply")

    return G


def load_boosters_favorites_to_network(json_files, G:nx.DiGraph=None):
    """
    Load booster and favorite data from multiple JSON files into a NetworkX directed graph.

    Parameters
    -----------
    json_files : list of str
        List of file paths containing booster and favorite data in JSON format.
    G : nx.DiGraph, optional
        A directed graph where nodes represent users and edges represent boosts or favorites.
        If not provided, a new directed graph is created. Default is None.

    Returns
    --------
    nx.DiGraph
        A directed graph where nodes represent users and edges represent boosts or favorites.
    """
    if not G:
        G = nx.DiGraph()

    for entry in _iter_records(json_files, "Loading boosts and favourites"):
        # Extract the account (post author) info
        post_author_url = entry.get("acct", {}).get("url")
        if not post_author_url:
            continue

        # Add the post author as a node
        _add_account(G, entry["acct"], keep_attributes=True)

        # Process boosters (reblogs)
        for booster in entry.get("reblogs", []):
            if isinstance(booster, dict):  # Ensure booster is a dictionary
                booster_url = booster.get("url")
                if booster_url:
                    _add_account(G, booster)
                    G.add_edge(booster_url, post_author_url, interaction="boost")  # Add boost edge

        # Process favourites
        for favoriter in entry.get("favourites", []):
            if isinstance(favoriter, dict):  # Ensure favoriter is a dictionary
                favoriter_url = favoriter.get("url")
                if favoriter_url:
                    _add_account(G, favoriter)
                    G.add_edge(favoriter_url, post_author_url, interaction="favorite")  # Add favorite edge
    return G


def load_interaction_network(data_dir):
    """
    Load an interaction network from [FediLive](https://github.com/FDUDataNET/FediLive) crawled JSON files.

    Parameters
    -----------
    data_dir : str
        Directory containing JSON data files for replies, boosters, and favorites.

    Returns
    --------
    nx.DiGraph
        A directed graph representing interactions among users.
    """

    G = nx.DiGraph()

    # Get all booster/favorite and reply files
    data_path = Path(data_dir)
    if not data_path.exists():
        raise FileNotFoundError(f"Data directory not found: {data_path}")
    if not data_path.is_dir():
        raise NotADirectoryError(f"Expected a directory: {data_path}")

    booster_favorite_files = sorted(data_path.glob("boostersfavourites*.json"))
    reply_files = sorted(data_path.glob("reply*.json"))

    G = load_boosters_favorites_to_network(booster_favorite_files, G)
    G = load_replies_to_network(reply_files, G)

    return G

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Load interaction network from JSON files.")
    parser.add_argument("--data_dir", type=str, required=True, help="Directory containing JSON data files.")
    args = parser.parse_args()

    G = load_interaction_network(args.data_dir)
    print("Network loaded with {} nodes and {} edges".format(G.number_of_nodes(), G.number_of_edges()))