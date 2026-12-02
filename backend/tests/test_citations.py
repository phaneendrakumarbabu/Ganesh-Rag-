from app.models.chunk import Chunk
from app.generation.citations import (
    parse_citation,
    validate_citation,
    extract_all_citations,
    strip_unsupported_sentences,
)


def test_parse_code_citation():
    raw = "[Source: src/auth/service.py#L20-L57]"
    cit = parse_citation(raw)
    assert cit is not None
    assert cit.is_code is True
    assert cit.target == "src/auth/service.py"
    assert cit.start_line == 20
    assert cit.end_line == 57


def test_parse_paper_citation():
    raw = "[Source: paper_001.pdf#Page=5, Section=Methodology]"
    cit = parse_citation(raw)
    assert cit is not None
    assert cit.is_code is False
    assert cit.target == "paper_001.pdf"
    assert cit.page == 5
    assert cit.section == "Methodology"


def test_validate_valid_code_citation():
    chunk = Chunk.create(
        source_type="code",
        collection_id="col1",
        filepath="src/auth/service.py",
        start_line=10,
        end_line=60,
        content="auth code",
    )
    cit = parse_citation("[Source: src/auth/service.py#L20-L50]")
    res = validate_citation(cit, [chunk])
    assert res.is_valid is True


def test_validate_invalid_code_citation_exceeds_bounds():
    chunk = Chunk.create(
        source_type="code",
        collection_id="col1",
        filepath="src/auth/service.py",
        start_line=10,
        end_line=30,
        content="auth code",
    )
    # Range 20-50 exceeds chunk end_line 30
    cit = parse_citation("[Source: src/auth/service.py#L20-L50]")
    res = validate_citation(cit, [chunk])
    assert res.is_valid is False
    assert "exceeds retrieved chunk boundaries" in res.reason


def test_validate_invalid_unknown_file():
    chunk = Chunk.create(
        source_type="code",
        collection_id="col1",
        filepath="src/auth/service.py",
        start_line=1,
        end_line=20,
        content="auth code",
    )
    cit = parse_citation("[Source: src/unknown/file.py#L1-L10]")
    res = validate_citation(cit, [chunk])
    assert res.is_valid is False
    assert "was not present in retrieved contexts" in res.reason


def test_validate_paper_citation():
    chunk = Chunk.create(
        source_type="research_paper",
        collection_id="col1",
        paper_id="paper_001.pdf",
        page_number=5,
        section="Methodology",
        content="paper methodology",
    )
    # Valid
    cit_valid = parse_citation("[Source: paper_001.pdf#Page=5, Section=Methodology]")
    assert validate_citation(cit_valid, [chunk]).is_valid is True

    # Invalid page
    cit_bad_page = parse_citation("[Source: paper_001.pdf#Page=99, Section=Methodology]")
    res_page = validate_citation(cit_bad_page, [chunk])
    assert res_page.is_valid is False
    assert "Page 99 was not retrieved" in res_page.reason

    # Invalid section
    cit_bad_sec = parse_citation("[Source: paper_001.pdf#Page=5, Section=Discussion]")
    res_sec = validate_citation(cit_bad_sec, [chunk])
    assert res_sec.is_valid is False
    assert "Section 'Discussion' was not present" in res_sec.reason


def test_strip_unsupported_sentences():
    text = (
        "JWT tokens are issued by the auth service [Source: src/auth/service.py#L10-L20]. "
        "Quantum encryption is also supported [Source: src/fake/quantum.py#L1-L5]. "
        "Passwords use secure hashing [Source: src/auth/service.py#L25-L30]."
    )
    invalid_cit = parse_citation("[Source: src/fake/quantum.py#L1-L5]")
    cleaned = strip_unsupported_sentences(text, [invalid_cit])

    assert "Quantum encryption is also supported" not in cleaned
    assert "JWT tokens are issued by the auth service" in cleaned
    assert "Passwords use secure hashing" in cleaned
    assert "Sentences lacking verified evidence" in cleaned
