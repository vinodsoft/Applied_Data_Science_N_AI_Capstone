import re
import pymupdf
import uuid
from pathlib import Path
from docx import Document

# ---------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------

MAX_CHUNK_WORDS = 500

# Article / section / chapter headings
ARTICLE_PATTERN = re.compile(
    r"^\s*(?:ARTICLE|ART\.?|CHAPTER|PART)\s+"
    r"([IVXLCDM]+|\d+[A-Z]?)"
    r"\s*[:.\-–]?\s*(.*?)\s*$",
    re.IGNORECASE
)

SECTION_PATTERN = re.compile(
    r"^\s*(?:SECTION|SEC\.?)\s+"
    r"([IVXLCDM]+|\d+[A-Z]?)"
    r"\s*[:.\-–]?\s*(.*?)\s*$",
    re.IGNORECASE
)

# Numbered clauses such as:
# 1.1 Definitions
# 1.2 Payment Terms
# 2.1.1 Additional Conditions
NUMBERED_CLAUSE_PATTERN = re.compile(
    r"^\s*(\d+(?:\.\d+){1,5})\.?\s+(.+?)\s*$"
)

# Single-level numbering such as:
# 1. Definitions
# 2. Payment
SIMPLE_CLAUSE_PATTERN = re.compile(
    r"^\s*(\d{1,3})[.)]\s+(.+?)\s*$"
)

# Detect page headers/footers
PAGE_NUMBER_PATTERN = re.compile(
    r"^\s*(?:page\s+)?\d+\s+(?:of|/)\s+\d+\s*$",
    re.IGNORECASE
)

EXECUTION_PATTERN = re.compile(
    r"^\s*(?:"
    r"IN WITNESS WHEREOF|"
    r"SIGNED BY|"
    r"SIGNATURES?\b|"
    r"EXECUTED BY|"
    r"IN THE PRESENCE OF"
    r")",
    re.IGNORECASE
)

def clean_extracted_lines(lines):
    """
    Remove obvious page headers and footers.
    Preserve original legal wording.
    """

    cleaned = []

    for item in lines:

        text = item["text"].strip()

        if not text:
            continue

        if PAGE_NUMBER_PATTERN.match(text):
            continue

        cleaned_item = dict(item)
        cleaned_item["text"] = text

        cleaned.append(cleaned_item)

    return cleaned

def get_clause_title(text):
    """
    Return a title only when the text looks like
    a short heading rather than a descriptive sentence.

    Never discard the original clause text.
    """

    text = text.strip()

    if not text:
        return None

    # Long descriptive sentences should not be titles.
    if len(text) > 100:
        return None

    if text.endswith((",", ";", ":")):
        return None

    if len(text.split()) > 10:
        return None

    # A short heading such as:
    # 1.2 Order of Precedence
    # 2.1 Contract Price
    return text or None

# ---------------------------------------------------------
# PDF EXTRACTION
# ---------------------------------------------------------

def extract_pdf_lines(pdf_path):
    """
    Extract lines from PDF while preserving page numbers.

    Returns:
        [
            {"page_no": 1, "text": "..."},
            ...
        ]
    """

    pdf_path = Path(pdf_path)

    if not pdf_path.exists():
        raise FileNotFoundError(pdf_path)

    extracted_lines = []

    with pymupdf.open(str(pdf_path)) as doc:

        for page_index, page in enumerate(doc):

            page_no = page_index + 1

            text = page.get_text("text", sort=True)

            for line in text.splitlines():

                line = line.strip()

                if not line:
                    continue

                extracted_lines.append({
                    "page_no": page_no,
                    "text": line
                })

    return extracted_lines

def extract_docx_lines(file_path):
    """
    Extract Word document paragraphs.

    python-docx does not provide reliable rendered page
    numbers because pagination depends on Word layout.
    """

    doc = Document(str(file_path))

    lines = []
    paragraph_no = 0

    for paragraph in doc.paragraphs:

        text = paragraph.text.strip()

        if not text:
            continue

        paragraph_no += 1

        lines.append({
            "page_no": None,
            "paragraph_no": paragraph_no,
            "text": text,
            "source_type": "docx"
        })

    # Extract table contents too.
    for table_index, table in enumerate(doc.tables, start=1):

        for row_index, row in enumerate(table.rows, start=1):

            cells = [
                cell.text.strip()
                for cell in row.cells
                if cell.text.strip()
            ]

            if cells:

                lines.append({
                    "page_no": None,
                    "paragraph_no": None,
                    "text": " | ".join(cells),
                    "source_type": "docx",
                    "table_no": table_index,
                    "row_no": row_index
                })

    return lines
# ---------------------------------------------------------
# TEXT UTILITIES
# ---------------------------------------------------------

def normalize_text(text):
    """Normalize whitespace without changing wording."""

    text = text.replace("\u00a0", " ")
    text = re.sub(r"[ \t]+", " ", text)

    return text.strip()


def is_probable_heading(text):
    """
    Detect short uppercase headings.

    This is a heuristic, not a legal rule.
    """

    text = text.strip()

    if not text or len(text) > 120:
        return False

    if len(text.split()) > 14:
        return False

    # Ignore lines that look like ordinary sentences.
    if text.endswith((".", ",", ";")):
        return False

    letters = [c for c in text if c.isalpha()]

    if not letters:
        return False

    uppercase_ratio = sum(c.isupper() for c in letters) / len(letters)

    return uppercase_ratio >= 0.85


def count_words(text):
    return len(text.split())


# ---------------------------------------------------------
# CHUNK GENERATION
# ---------------------------------------------------------

def create_chunk(
    chunk_type,
    content,
    page_start,
    page_end,
    article_number=None,
    article_title=None,
    clause_number=None,
    clause_title=None
):
    """
    Generate a flat chunk.

    IDs and hierarchy metadata are generated by Python,
    not by the LLM.
    """

    content = normalize_text(content)

    if not content:
        return None

    hierarchy_parts = []

    if article_number:
        hierarchy_parts.append(
            f"Article {article_number}"
        )

    if clause_number:
        hierarchy_parts.append(
            f"Clause {clause_number}"
        )

    hierarchy_path = " > ".join(hierarchy_parts)

    if not hierarchy_path:
        hierarchy_path = chunk_type.title()

    return {
        "chunk_id": f"CH-{uuid.uuid4().hex[:12]}",
        "chunk_type": chunk_type,
        "article_number": article_number,
        "article_title": article_title,
        "clause_number": clause_number,
        "clause_title": clause_title,
        "hierarchy_path": hierarchy_path,
        "text": content,
        "page_start": page_start,
        "page_end": page_end
    }


def build_chunk_from_lines(
    chunk_type,
    lines,
    article_number=None,
    article_title=None,
    clause_number=None,
    clause_title=None
):
    if not lines:
        return None

    content = "\n".join(
        item["text"] for item in lines
    )

    return create_chunk(
        chunk_type=chunk_type,
        content=content,
        page_start=lines[0]["page_no"],
        page_end=lines[-1]["page_no"],
        article_number=article_number,
        article_title=article_title,
        clause_number=clause_number,
        clause_title=clause_title
    )


# ---------------------------------------------------------
# MAIN STRUCTURE DETECTOR
# ---------------------------------------------------------

def detect_contract_structure(extracted_lines):
    
    chunks = []
    current_article = None
    current_clause = None

    article_preamble_lines = []
    preamble_lines = []
    execution_lines = []

    in_execution = False

    def flush_clause():

        nonlocal current_clause

        if not current_clause:
            return

        chunk = build_chunk_from_lines(
            chunk_type="clause",
            lines=current_clause["lines"],
            article_number=current_clause["article_number"],
            article_title=current_clause["article_title"],
            clause_number=current_clause["clause_number"],
            clause_title=current_clause["clause_title"]
        )

        if chunk:
            chunks.append(chunk)

        current_clause = None

    def flush_article_preamble():

        nonlocal article_preamble_lines

        if not article_preamble_lines:
            return

        if current_article:

            chunk = build_chunk_from_lines(
                chunk_type="article_provision",
                lines=article_preamble_lines,
                article_number=current_article["number"],
                article_title=current_article["title"]
            )

            if chunk:
                chunks.append(chunk)

        article_preamble_lines = []

    def flush_preamble():

        nonlocal preamble_lines

        if not preamble_lines:
            return

        chunk = build_chunk_from_lines(
            chunk_type="preamble",
            lines=preamble_lines
        )

        if chunk:
            chunks.append(chunk)

        preamble_lines = []

    def flush_execution():

        nonlocal execution_lines

        if not execution_lines:
            return

        chunk = build_chunk_from_lines(chunk_type="execution", lines=execution_lines)
        if chunk:
            chunks.append(chunk)

        execution_lines = []

    for item in extracted_lines:

        text = normalize_text(item["text"])

        if not text:
            continue

        # -----------------------------------------
        # 1. Execution/signature section detection
        # -----------------------------------------
        if EXECUTION_PATTERN.match(text):
            flush_clause()
            flush_article_preamble()
            flush_preamble()
            in_execution = True
            execution_lines.append(item)
            continue

        if in_execution:
            execution_lines.append(item)
            continue
        # -----------------------------------------
        # 2. Article / section / chapter detection
        # -----------------------------------------

        article_match = ARTICLE_PATTERN.match(text)
        section_match = SECTION_PATTERN.match(text)

        heading_match = article_match or section_match

        if heading_match:
            flush_clause()
            flush_article_preamble()
            flush_preamble()
            current_article = {"number": heading_match.group(1), "title": heading_match.group(2).strip()}
            continue

        # -----------------------------------------
        # 3. Article title on following line
        # -----------------------------------------

        if ( current_article and not current_article["title"] and is_probable_heading(text)):
            current_article["title"] = text
            continue
        # -----------------------------------------
        # 4. Clause detection
        # -----------------------------------------

        clause_match = NUMBERED_CLAUSE_PATTERN.match(text)
        if not clause_match:
            clause_match = SIMPLE_CLAUSE_PATTERN.match(text)

        if clause_match:
            flush_clause()
            flush_article_preamble()
            flush_preamble()

            clause_number = clause_match.group(1)
            # Determine whether the text after the number
            # is a short title or the actual clause opening.
            clause_title = get_clause_title(clause_match.group(2))

            current_clause = {
                "article_number": ( current_article["number"] if current_article else None),
                "article_title": ( current_article["title"] if current_article else None ),
                "clause_number": clause_number,
                "clause_title": clause_title,
                "lines": [item]
            }

            continue
        # -----------------------------------------
        # 5. Normal content
        # -----------------------------------------
        if current_clause:
            current_clause["lines"].append(item)
        elif current_article:
            article_preamble_lines.append(item)
        else:
            preamble_lines.append(item)

    # -----------------------------------------
    # 6. Flush remaining content
    # -----------------------------------------
    flush_clause()
    flush_article_preamble()
    flush_preamble()
    flush_execution()
    # -----------------------------------------
    # 7. Split large chunks
    # -----------------------------------------
    chunks = split_large_chunks(
        chunks,
        max_words=MAX_CHUNK_WORDS
    )
    # -----------------------------------------
    # 8. Generate sequential IDs
    # -----------------------------------------
    for index, chunk in enumerate(chunks, start=1):
        chunk["chunk_id"] = f"CH-{index:04d}"
        chunk["sequence_number"] = index + 1

    return chunks
# ---------------------------------------------------------
# LARGE CHUNK HANDLING
# ---------------------------------------------------------

def split_large_chunks(chunks, max_words=500):
    """
    Split exceptionally large chunks at paragraph boundaries.

    Preserve the original article/clause metadata.
    """

    result = []
    for chunk in chunks:
        content = chunk["text"]
        if count_words(content) <= max_words:
            result.append(chunk)
            continue

        paragraphs = re.split(r"\n\s*\n", content)
        current_parts = []
        current_words = 0
        part_index = 1

        def save_part(parts):

            nonlocal part_index

            if not parts:
                return

            new_chunk = dict(chunk)

            new_chunk["chunk_id"] = (
                f"{chunk['chunk_id']}-P{part_index}"
            )

            new_chunk["text"] = "\n\n".join(parts)

            result.append(new_chunk)

            part_index += 1

        for paragraph in paragraphs:

            paragraph = paragraph.strip()

            if not paragraph:
                continue

            paragraph_words = count_words(paragraph)

            if (
                current_parts
                and current_words + paragraph_words > max_words
            ):

                save_part(current_parts)

                current_parts = []
                current_words = 0

            current_parts.append(paragraph)
            current_words += paragraph_words

        save_part(current_parts)

    return result


def extract_document_lines(file_path):
    """
    Common extraction interface for PDF and DOCX.
    """

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(file_path)

    extension = file_path.suffix.lower()

    if extension == ".pdf":
        return extract_pdf_lines(file_path)

    if extension == ".docx":
        return extract_docx_lines(file_path)

    if extension == ".doc":
        raise ValueError(
            "Legacy .doc files are not supported directly. "
            "Convert them to .docx first."
        )

    raise ValueError(
        f"Unsupported document format: {extension}"
    )


# ---------------------------------------------------------
# MAIN PUBLIC FUNCTION
# ---------------------------------------------------------

def chunk_contract_pdf(pdf_path, document_id):

    extracted_lines = extract_document_lines(pdf_path)

    if not extracted_lines:
        raise ValueError(
            "No text extracted from PDF. "
            "The document may require OCR."
        )
    extracted_lines = clean_extracted_lines(extracted_lines)
    chunks = detect_contract_structure(extracted_lines)

    if not chunks:
        raise ValueError(
            "No contract chunks detected. "
            "Check the PDF text extraction and structure patterns."
        )

    return {
        "document_id": document_id,
        "total_pages": max(
            item["page_no"] for item in extracted_lines
        ),
        "total_chunks": len(chunks),
        "chunks": chunks
    }
