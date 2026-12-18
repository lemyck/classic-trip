"""Diagnostic only: never changes the publication flag."""
import json
import sys
import os
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

FORBIDDEN = {"motorway", "motorway_link"}

def audit(legs, ways):
    edges = defaultdict(set)
    edge_ways = defaultdict(list)
    for way in ways:
        # Explicit polygons are not linear road edges; retain closed linear ways.
        if way.get("tags", {}).get("area") == "yes":
            continue
        highway = way.get("tags", {}).get("highway")
        for a, b in zip(way.get("nodes", []), way.get("nodes", [])[1:]):
            key = tuple(sorted((a, b)))
            edges[key].add(highway)
            edge_ways[key].append({"id": way.get("id"), "direction": [a, b], "tags": way.get("tags", {})})
    missing, forbidden, ambiguous = [], [], []
    count = 0
    ambiguous_ways = []
    duplicate_nodes, unmatched_edges, ambiguous_classes = [], [], []
    for i, nodes in enumerate(legs):
        if len(nodes) < 2:
            missing.append([i, "missing annotation"])
        for a, b in zip(nodes, nodes[1:]):
            count += 1
            classes = edges.get(tuple(sorted((a, b))), set())
            if a == b:
                duplicate_nodes.append([i, a, b])
            elif not classes or None in classes:
                unmatched_edges.append([i, a, b])
            if not classes or None in classes or a == b:
                missing.append([i, a, b])
            if classes & FORBIDDEN:
                forbidden.append([i, a, b])
            if len(classes) > 1:
                ambiguous.append([i, a, b])
                ambiguous_ways.append({"leg": i, "nodes": [a, b], "ways": edge_ways[tuple(sorted((a, b)))]})
                ambiguous_classes.append([i, a, b, sorted(str(c) for c in classes)])
    return {"edge_count": count, "missing": missing, "forbidden": forbidden,
            "duplicate_nodes": duplicate_nodes, "unmatched_edges": unmatched_edges,
            "ambiguous_classes": ambiguous_classes, "ambiguous_ways": ambiguous_ways,
            "ambiguous": ambiguous, "osm_edge_check_passed": bool(count and not (missing or forbidden or ambiguous))}

def normalize_node(n):
    # Accept integral JSON decimals only when exactly representable.
    if type(n) is float and 0 < n < 2**53 and n.is_integer():
        n = int(n)
    if type(n) is not int or not 0 < n < 2**64:
        raise ValueError("Invalid OSM annotations")
    return n

def ways_from_pbf(path, nodes):
    """Read every highway touching a candidate node, without network queries."""
    import osmium
    wanted = set(nodes)
    ways = {}
    for way in osmium.FileProcessor(path, osmium.osm.WAY):
        if "highway" not in way.tags:
            continue
        refs = [node.ref for node in way.nodes]
        if wanted.intersection(refs):
            ways[way.id] = {"id": way.id, "nodes": refs, "tags": dict(way.tags)}
    return ways

def main():
    report = json.loads(Path(sys.argv[1]).read_text())
    legs = [[normalize_node(n) for n in leg] for leg in report["osm_nodes_by_leg"]]
    nodes = sorted({n for leg in legs for n in leg})
    if not nodes:
        raise ValueError("Invalid OSM annotations")
    pbf = os.environ.get("CT74_OSM_PBF")
    if pbf:
        ways = ways_from_pbf(pbf, nodes)
        endpoint = str(Path(pbf).resolve())
    else:
        ways = {}
        endpoint = os.environ.get("CT74_OVERPASS_URL", "https://overpass.private.coffee/api/interpreter")
        for i in range(0, len(nodes), 300):
            ids = ",".join(map(str, nodes[i:i+300]))
            query = f"[out:json][timeout:60];node(id:{ids});way(bn)[highway];out body;"
            req = urllib.request.Request(endpoint, data=urllib.parse.urlencode({"data": query}).encode(),
                                         headers={"User-Agent": "ClassicTrip-CT74-audit/1.0 (+https://github.com/lemyck/classic-trip)",
                                                  "Content-Type": "application/x-www-form-urlencoded",
                                                  "Accept": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=90) as response:
                raw = response.read()
                try:
                    data = json.loads(raw)
                except (ValueError, UnicodeError) as exc:
                    raise RuntimeError(
                        f"Overpass invalid JSON: endpoint={endpoint}, "
                        f"batch={i // 300 + 1}, status={response.status}, "
                        f"content_type={response.headers.get('Content-Type')}, "
                        f"bytes={len(raw)}, response_url={response.geturl()}, body={raw[:2048]!r}"
                    ) from exc
            if not isinstance(data, dict) or not isinstance(data.get("elements"), list):
                raise RuntimeError(f"Overpass invalid response structure: batch={i // 300 + 1}")
            if data.get("remark"):
                raise RuntimeError(data["remark"])
            for way in data["elements"]:
                if way["type"] == "way":
                    ways[way["id"]] = way
    result = audit(legs, ways.values())
    result["routing_data_version"] = report.get("data_version")
    result["source"] = endpoint
    result["publication_authorized"] = False
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["osm_edge_check_passed"] else 1)

if __name__ == "__main__":
    main()
