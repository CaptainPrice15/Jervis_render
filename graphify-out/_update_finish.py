import sys, json, os, glob
from pathlib import Path
from datetime import datetime, timezone

# Add graphify library path if needed, we are running with graphifyy env
from graphify.cache import save_semantic_cache
from graphify.build import build_merge, build_from_json
from graphify.cluster import cluster, score_all
from graphify.analyze import god_nodes, surprising_connections, suggest_questions, graph_diff
from graphify.report import generate
from graphify.export import to_json
from graphify.detect import save_manifest
import networkx as nx
from networkx.readwrite import json_graph

# 1. Merge chunks
chunks = sorted(glob.glob('graphify-out/.graphify_chunk_*.json'))
all_nodes, all_edges, all_hyperedges = [], [], []
total_in, total_out = 0, 0
for c in chunks:
    d = json.loads(Path(c).read_text(encoding="utf-8"))
    all_nodes += d.get('nodes', [])
    all_edges += d.get('edges', [])
    all_hyperedges += d.get('hyperedges', [])
    total_in += d.get('input_tokens', 0)
    total_out += d.get('output_tokens', 0)

Path('graphify-out/.graphify_semantic_new.json').write_text(json.dumps({
    'nodes': all_nodes, 'edges': all_edges, 'hyperedges': all_hyperedges,
    'input_tokens': total_in, 'output_tokens': total_out,
}, indent=2, ensure_ascii=False), encoding="utf-8")

save_semantic_cache(all_nodes, all_edges, all_hyperedges)

cached = json.loads(Path('graphify-out/.graphify_cached.json').read_text(encoding="utf-8")) if Path('graphify-out/.graphify_cached.json').exists() else {'nodes':[],'edges':[],'hyperedges':[]}
new = json.loads(Path('graphify-out/.graphify_semantic_new.json').read_text(encoding="utf-8")) if Path('graphify-out/.graphify_semantic_new.json').exists() else {'nodes':[],'edges':[],'hyperedges':[]}

sem_nodes = cached.get('nodes', []) + new.get('nodes', [])
sem_edges = cached.get('edges', []) + new.get('edges', [])
sem_hyperedges = cached.get('hyperedges', []) + new.get('hyperedges', [])
seen = set()
deduped = []
for n in sem_nodes:
    if n['id'] not in seen:
        seen.add(n['id'])
        deduped.append(n)

sem_merged = {
    'nodes': deduped,
    'edges': sem_edges,
    'hyperedges': sem_hyperedges,
    'input_tokens': new.get('input_tokens', 0),
    'output_tokens': new.get('output_tokens', 0),
}
Path('graphify-out/.graphify_semantic.json').write_text(json.dumps(sem_merged, indent=2, ensure_ascii=False), encoding="utf-8")

# 2. Merge AST + Semantic
ast = json.loads(Path('graphify-out/.graphify_ast.json').read_text(encoding="utf-8"))

seen_ast = {n['id'] for n in ast['nodes']}
merged_nodes = list(ast['nodes'])
for n in sem_merged['nodes']:
    if n['id'] not in seen_ast:
        merged_nodes.append(n)
        seen_ast.add(n['id'])

merged_edges = ast['edges'] + sem_merged['edges']
merged_hyperedges = sem_merged.get('hyperedges', [])
new_extraction = {
    'nodes': merged_nodes,
    'edges': merged_edges,
    'hyperedges': merged_hyperedges,
    'input_tokens': sem_merged.get('input_tokens', 0),
    'output_tokens': sem_merged.get('output_tokens', 0),
}
Path('graphify-out/.graphify_extract.json').write_text(json.dumps(new_extraction, indent=2, ensure_ascii=False), encoding="utf-8")

# 3. Update Merge
incremental = json.loads(Path('graphify-out/.graphify_incremental.json').read_text(encoding="utf-8"))
deleted = list(incremental.get('deleted_files', []))

# Backup old graph
if Path('graphify-out/graph.json').exists():
    Path('graphify-out/.graphify_old.json').write_text(Path('graphify-out/graph.json').read_text(encoding="utf-8"), encoding="utf-8")

G = build_merge(
    [new_extraction],
    graph_path='graphify-out/graph.json',
    prune_sources=deleted or None,
)
print(f'[graphify update] Merged: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges')

merged_out = {
    'nodes': [{'id': n, **d} for n, d in G.nodes(data=True)],
    'edges': [
        {**{k: val for k, val in d.items() if k not in ('_src', '_tgt', 'source', 'target')},
         'source': d.get('_src', u), 'target': d.get('_tgt', v)}
        for u, v, d in G.edges(data=True)
    ],
    'hyperedges': list(G.graph.get('hyperedges', [])),
    'input_tokens': new_extraction.get('input_tokens', 0),
    'output_tokens': new_extraction.get('output_tokens', 0),
}
Path('graphify-out/.graphify_extract.json').write_text(json.dumps(merged_out, ensure_ascii=False), encoding="utf-8")

save_manifest(incremental['files'])

# 4. Build, Cluster, Analyze
detection  = json.loads(Path('graphify-out/.graphify_detect.json').read_text(encoding="utf-8"))
communities = cluster(G)
cohesion = score_all(G, communities)
tokens = {'input': new_extraction.get('input_tokens', 0), 'output': new_extraction.get('output_tokens', 0)}
gods = god_nodes(G)
surprises = surprising_connections(G, communities)

# Try loading existing labels
old_labels = {}
if Path('graphify-out/.graphify_labels.json').exists():
    old_labels = json.loads(Path('graphify-out/.graphify_labels.json').read_text(encoding="utf-8"))
    old_labels = {int(k): v for k, v in old_labels.items()}

labels = {}
for cid in communities:
    labels[cid] = old_labels.get(cid, f'Community {cid}')

questions = suggest_questions(G, communities, labels)

report = generate(G, communities, cohesion, labels, gods, surprises, detection, tokens, str(Path('.').absolute()), suggested_questions=questions)
Path('graphify-out/GRAPH_REPORT.md').write_text(report, encoding="utf-8")
to_json(G, communities, 'graphify-out/graph.json')

# 5. Graph Diff
old_data = json.loads(Path('graphify-out/.graphify_old.json').read_text(encoding="utf-8")) if Path('graphify-out/.graphify_old.json').exists() else None
if old_data:
    G_old = json_graph.node_link_graph(old_data, edges='links')
    diff = graph_diff(G_old, G)
    print(diff['summary'])
    if diff['new_nodes']:
        print('New nodes:', ', '.join(n['label'] for n in diff['new_nodes'][:5]))
    if diff['new_edges']:
        print('New edges:', len(diff['new_edges']))

# 6. Save Cost
cost_path = Path('graphify-out/cost.json')
if cost_path.exists():
    cost = json.loads(cost_path.read_text(encoding="utf-8"))
else:
    cost = {'runs': [], 'total_input_tokens': 0, 'total_output_tokens': 0}

cost['runs'].append({
    'date': datetime.now(timezone.utc).isoformat(),
    'input_tokens': tokens['input'],
    'output_tokens': tokens['output'],
    'files': detection.get('total_files', 0),
})
cost['total_input_tokens'] += tokens['input']
cost['total_output_tokens'] += tokens['output']
cost_path.write_text(json.dumps(cost, indent=2, ensure_ascii=False), encoding="utf-8")

print(f'Done. Outputs updated in graphify-out/')
