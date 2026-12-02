import asyncio
import sys
from pathlib import Path
import json

backend_path = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(backend_path))

from app.api.query import get_retrieval_pipeline, get_generation_coordinator

async def main():
    p = get_retrieval_pipeline()
    p._cache.clear()
    c = get_generation_coordinator()
    q = "How is global simulation state and user progress managed in AppContext?"
    col = "Cyber Awareness - Advanced Phishing Resistance Training Platform"

    print("Step 1: Retrieve...")
    res = await p.retrieve(query=q, collection_id=col)
    print(f"Candidates ({len(res.candidates)}):")
    for cand in res.candidates:
        print(f" - {cand.chunk.filename} (symbol: {cand.chunk.symbol_name}, lines {cand.chunk.start_line}-{cand.chunk.end_line})")

    print("\nStep 2: Stream Answer from LLM...")
    tokens = []
    async for sse in c.stream_generation(query=q, retrieval_result=res):
        if sse.startswith("event: token"):
            data_line = sse.split("data: ")[1].strip()
            tokens.append(json.loads(data_line).get("text", ""))
        elif sse.startswith("event: citation"):
            print("Citation found:", sse.strip())
        elif sse.startswith("event: done"):
            print("Done event:", sse.strip())

    print("\n--- FINAL ANSWER ---")
    print("".join(tokens))

if __name__ == "__main__":
    asyncio.run(main())
