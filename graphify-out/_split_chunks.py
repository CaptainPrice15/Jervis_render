import json
from pathlib import Path
from collections import defaultdict

files = Path('graphify-out/.graphify_uncached.txt').read_text(encoding='utf-8').strip().split('\n')
files = [f.strip() for f in files if f.strip()]

root = Path('.').absolute()

# Group by directory for better semantic cohesion
by_dir = defaultdict(list)
for f in files:
    p = Path(f)
    try:
        dir_key = str(p.parent.relative_to(root))
    except ValueError:
        dir_key = str(p.parent)
    by_dir[dir_key].append(f)

# Flatten back, keeping directory grouping
ordered = []
for dir_files in by_dir.values():
    ordered.extend(dir_files)

# Split into chunks of 20
chunk_size = 20
chunks = [ordered[i:i+chunk_size] for i in range(0, len(ordered), chunk_size)]

for i, chunk in enumerate(chunks):
    chunk_path = str(root / f'graphify-out/.graphify_chunk_{i:02d}.json')
    data = {
        'files': chunk,
        'chunk_num': i+1,
        'total_chunks': len(chunks),
        'chunk_path': chunk_path
    }
    Path(chunk_path).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f'Chunk {i+1}: {len(chunk)} files -> {chunk_path}')
