from pathlib import Path
import re

DATA_DIR = Path("data")

def load_chunks() -> list[dict]:
    chunks = []
    for path in DATA_DIR.glob("*.md"):
        text = path.read_text(encoding="utf-8")
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        for i, line in enumerate(lines):
            chunks.append({
                "id": f"{path.name}#L{i+1}",
                "source": path.name,
                "text": line,
                "is_latest": "2026" in path.name,
            })
    return chunks

def retrieve(query: str, top_k: int = 6) -> list[dict]:
    tokens = set(re.findall(r"\w+", query.lower()))
    chunks = load_chunks()
    scored = []
    for c in chunks:
        c_tokens = set(re.findall(r"\w+", c["text"].lower()))
        overlap = len(tokens & c_tokens)
        # Boost newer policy documents to resolve 2024 vs 2026 conflicts
        score = overlap + (2 if c["is_latest"] else 0)
        scored.append((score, c))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [c for _, c in scored[:top_k]]
