from pathlib import Path
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak


def generate_paper_001(output_path: Path):
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        title="Dense Retrieval Limitations in Technical Codebases",
        author="Alice Chen, Bob Smith",
    )
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'PaperTitle',
        parent=styles['Heading1'],
        fontSize=18,
        leading=22,
        spaceAfter=10,
    )
    heading_style = ParagraphStyle(
        'PaperHeading',
        parent=styles['Heading2'],
        fontSize=13,
        leading=16,
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = styles['Normal']

    story = [
        Paragraph("Dense Retrieval Limitations in Technical Codebases", title_style),
        Paragraph("Alice Chen, Bob Smith (2024)", body_style),
        Spacer(1, 12),
        Paragraph("Abstract", heading_style),
        Paragraph(
            "Dense vector embeddings excel at semantic similarity but frequently fail in technical domains where exact identifier matches, CLI flags, and AST structures dictate correctness. We evaluate dense models against hybrid sparse-dense ensembles.",
            body_style,
        ),
        Spacer(1, 10),
        Paragraph("Introduction", heading_style),
        Paragraph(
            "Modern developer tools increasingly rely on Retrieval-Augmented Generation (RAG) to assist programmers with legacy systems. However, pure dense models often suffer from vocabulary mismatch and fail on camelCase and snake_case tokens.",
            body_style,
        ),
        Spacer(1, 10),
        Paragraph("Related Work", heading_style),
        Paragraph(
            "Prior studies have explored BM25 and neural rerankers. Dense bi-encoders like BGE map queries and passages to dense vectors, but struggle with precise symbol lookups without lexical signals.",
            body_style,
        ),
        PageBreak(),
        Paragraph("Methodology", heading_style),
        Paragraph(
            "We propose a two-stage hybrid retrieval architecture. Stage one performs parallel dense and BM25 search over AST-bounded chunks. Stage two applies Reciprocal Rank Fusion (RRF) followed by a cross-encoder reranker.",
            body_style,
        ),
        Spacer(1, 10),
        Paragraph("References", heading_style),
        Paragraph(
            "[1] Robertson et al. The Probabilistic Relevance Framework: BM25 and Beyond. FnTIR 2009.<br/>"
            "[2] Xiao et al. BGE: General Embedding and Reranking Models. arXiv 2023.",
            body_style,
        ),
    ]
    doc.build(story)


def generate_paper_002(output_path: Path):
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        title="AST-Aware Hybrid Retrieval for Source Code and Documentation",
        author="Carol Davis, Dan Evans",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('PaperTitle', parent=styles['Heading1'], fontSize=18, leading=22, spaceAfter=10)
    heading_style = ParagraphStyle('PaperHeading', parent=styles['Heading2'], fontSize=13, leading=16, spaceBefore=12, spaceAfter=6)
    body_style = styles['Normal']

    story = [
        Paragraph("AST-Aware Hybrid Retrieval for Source Code and Documentation", title_style),
        Paragraph("Carol Davis, Dan Evans (2024)", body_style),
        Spacer(1, 12),
        Paragraph("Abstract", heading_style),
        Paragraph(
            "We demonstrate an AST-driven chunking pipeline that preserves functional boundaries, coupled with RRF fusion and cross-encoder reranking to achieve superior context precision on software QA benchmarks.",
            body_style,
        ),
        Spacer(1, 10),
        Paragraph("Introduction", heading_style),
        Paragraph(
            "Fixed-character chunking arbitrary splits function signatures from their implementations, leading to incomplete retrieval contexts. AST-aware boundaries eliminate this degradation.",
            body_style,
        ),
        PageBreak(),
        Paragraph("Method", heading_style),
        Paragraph(
            "Using Tree-sitter parsers, our system extracts functions, classes, and decorated definitions as distinct semantic units with contextual headers prepended for dense embedding.",
            body_style,
        ),
        Spacer(1, 10),
        Paragraph("Experiments", heading_style),
        Paragraph(
            "We benchmark our hybrid pipeline across 100 code comprehension questions. AST-aware hybrid retrieval outperforms dense-only baselines by 28% in Mean Reciprocal Rank (MRR).",
            body_style,
        ),
        Spacer(1, 10),
        Paragraph("References", heading_style),
        Paragraph(
            "[1] Chen et al. Evaluating Dense Retrieval in Technical Codebases. 2024.<br/>"
            "[2] Cormack et al. Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods. SIGIR 2009.",
            body_style,
        ),
    ]
    doc.build(story)


def generate_needs_ocr_pdf(output_path: Path):
    doc = SimpleDocTemplate(str(output_path), pagesize=letter)
    # Empty page with no text blocks
    doc.build([Spacer(1, 100)])


if __name__ == "__main__":
    out_dir = Path(__file__).parent / "papers"
    out_dir.mkdir(parents=True, exist_ok=True)
    generate_paper_001(out_dir / "paper_001.pdf")
    generate_paper_002(out_dir / "paper_002.pdf")
    generate_needs_ocr_pdf(out_dir / "needs_ocr.pdf")
    print(f"Generated fixture PDFs in {out_dir}")
