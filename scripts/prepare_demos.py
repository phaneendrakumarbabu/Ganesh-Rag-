import shutil
import zipfile
from pathlib import Path
import pymupdf as fitz

# 1. Ensure directories
papers_dir = Path("research_dataset/papers")
papers_dir.mkdir(parents=True, exist_ok=True)

fixtures_dir = Path("backend/tests/fixtures/papers")

# Copy paper_001 and paper_002
for p in ["paper_001.pdf", "paper_002.pdf", "needs_ocr.pdf"]:
    src = fixtures_dir / p
    if src.exists():
        shutil.copy(src, papers_dir / p)

# Create paper_003.pdf with 4 pages
doc = fitz.open()

# Page 1: Title, Abstract, Introduction
page1 = doc.new_page()
p1_text = """Cross-Encoder Reranking and Reciprocal Rank Fusion in Hybrid Retrieval

David Evans, Elena Rostova
2024

Abstract
Dense retrieval provides semantic generalization across multilingual and conceptual domains. However, standard cosine distance over single-vector embeddings fails to capture lexical exactness, identifier matching, and out-of-domain terms. In this work, we investigate hybrid retrieval architectures combining dense vector representations with lexical BM25 indices fused via Reciprocal Rank Fusion.

1. Introduction
Dense retrieval maps queries and passages into a shared continuous metric space. While effective for thematic relevance, dense bi-encoders suffer from capacity bottlenecks and loss of fine-grained token-level interactions.
"""
page1.insert_text((50, 60), p1_text, fontsize=11)

# Page 2: Methods
page2 = doc.new_page()
p2_text = """2. Methodology and Fusion Functions
We implement Reciprocal Rank Fusion (RRF) with constant k=60 to fuse disjoint ranked lists from dense HNSW search and sparse tokenized BM25:
RRF_score(d) = sum(1 / (k + rank_i(d)))

Following reciprocal rank fusion, top candidates are scored by a cross-encoder reranker model.
"""
page2.insert_text((50, 60), p2_text, fontsize=11)

# Page 3: Experiments
page3 = doc.new_page()
p3_text = """3. Empirical Evaluation and Ablation
We evaluate five configurations on codebases and scientific paper collections:
1. Dense only
2. BM25 only
3. Dense + BM25 concatenation
4. + RRF fusion
5. + Cross-Encoder reranker

Across both benchmarks, cross-encoder reranking yields statistically significant improvements in MRR and Context Precision with 95% bootstrap confidence intervals.
"""
page3.insert_text((50, 60), p3_text, fontsize=11)

# Page 4: Related Work & References (specifically for Demo B!)
page4 = doc.new_page()
p4_text = """4. Related Work
Recent investigations into neural retrieval highlight key limitations of dense retrieval. First, dense bi-encoders struggle with rare alphanumeric tokens, UUIDs, function signatures, and specialized technical acronyms where lexical exact match is mandatory. Second, bi-encoders suffer from out-of-domain vocabulary shifts without explicit lexical token guidance. Finally, single-vector representations cannot effectively disambiguate negation or subtle syntactic condition variations without reranking.

5. References
[1] Karpukhin et al. Dense Passage Retrieval for Open-Domain Question Answering. EMNLP 2020.
[2] Robertson et al. The Probabilistic Relevance Framework: BM25 and Beyond. FnTIR 2009.
[3] Cormack et al. Reciprocal Rank Fusion outperforms Condorcet and individual Run Methods. SIGIR 2009.
"""
page4.insert_text((50, 60), p4_text, fontsize=11)

p3_path = papers_dir / "paper_003.pdf"
doc.save(str(p3_path))
doc.close()
print(f"Generated {p3_path} (4 pages)")

# Copy to fixtures
shutil.copy(p3_path, fixtures_dir / "paper_003.pdf")

# 2. Generate sample-project.zip for Demo A
sample_zip_path = Path("sample-project.zip")
with zipfile.ZipFile(sample_zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    # src/auth/service.py with JWT verification on lines 20-57
    auth_lines = [
        '"""Authentication and Authorization Service."""',
        "import os",
        "import time",
        "from typing import Optional, Dict, Any",
        "import jwt",
        "",
        "JWT_SECRET = os.getenv('JWT_SECRET', 'dev-secret-key-12345')",
        "JWT_ALGORITHM = 'HS256'",
        "",
        "class AuthenticationError(Exception):",
        "    pass",
        "",
        "class AuthService:",
        "    def __init__(self, secret: str = JWT_SECRET):",
        "        self.secret = secret",
        "",
        "    def create_token(self, user_id: str, roles: list[str]) -> str:",
        "        payload = {'sub': user_id, 'roles': roles, 'iat': int(time.time()), 'exp': int(time.time()) + 3600}",
        "        return jwt.encode(payload, self.secret, algorithm=JWT_ALGORITHM)",
        "",
        "    def verify_jwt(self, token: str) -> Dict[str, Any]:",
        '        """Verify and decode incoming JWT bearer authentication token."""',
        "        try:",
        "            payload = jwt.decode(",
        "                token,",
        "                self.secret,",
        "                algorithms=[JWT_ALGORITHM],",
        "                options={'verify_signature': True, 'verify_exp': True},",
        "            )",
        "            if not payload.get('sub'):",
        "                raise AuthenticationError('Token payload missing subject identifier')",
        "            return payload",
        "        except jwt.ExpiredSignatureError:",
        "            raise AuthenticationError('Authentication token has expired')",
        "        except jwt.InvalidTokenError as e:",
        "            raise AuthenticationError(f'Invalid JWT authentication token: {str(e)}')",
        "",
        "    def has_role(self, token: str, required_role: str) -> bool:",
        "        payload = self.verify_jwt(token)",
        "        return required_role in payload.get('roles', [])",
    ]
    # Pad to line 57
    while len(auth_lines) < 57:
        auth_lines.append(f"# Line {len(auth_lines) + 1}: Auth audit logging and access trace placeholder")

    auth_code = "\n".join(auth_lines)
    zf.writestr("src/auth/service.py", auth_code)

    # TypeScript index
    ts_code = """import { verifyJWT } from './auth';

export async function handleRequest(token: string): Promise<boolean> {
  const user = await verifyJWT(token);
  return Boolean(user);
}
"""
    zf.writestr("src/index.ts", ts_code)

    # OpenAPI 3.x schema
    openapi_yaml = """openapi: 3.0.3
info:
  title: Sample Application API
  version: 1.0.0
paths:
  /auth/login:
    post:
      summary: User login endpoint
      responses:
        '200':
          description: Returns JWT bearer token
"""
    zf.writestr("openapi.yaml", openapi_yaml)

    # Markdown documentation
    readme_md = """# Sample Project
Technical repository demonstrating AST-aware hybrid retrieval and JWT authentication.
"""
    zf.writestr("README.md", readme_md)

print(f"Created {sample_zip_path} with Python, TypeScript, OpenAPI, and Markdown files.")
