import re
import shutil
import subprocess
import tempfile
from pathlib import Path
import pymupdf
from docx import Document
from pdf2docx import Converter

class RevisionCancelledError(Exception):
    """Raised when document revision is cancelled via cancel_event."""

def _revised_path(source: Path, suffix: str) -> Path:
    return source.with_name(f"{source.stem}_revised{suffix}")

def _check_cancelled(cancel_event) -> None:
    if cancel_event and cancel_event.is_set():
        raise RevisionCancelledError("Document revision cancelled by user.")
    
def _document_format(source: Path) -> str:
    with source.open("rb") as file:
        header = file.read(8)

    if header.startswith(b"%PDF-"):
        return ".pdf"

    suffix = source.suffix.lower()
    if suffix == ".docx":
        return ".docx"

    return suffix


def _normalized(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _replace_across_runs(runs, original: str, replacement: str) -> bool:
    combined = "".join(run.text for run in runs)
    start = combined.find(original)

    if start == -1:
        normalized_original = _normalized(original)
        normalized = re.sub(r"\s+", " ", combined).strip()
        match = re.search(re.escape(normalized_original), normalized)
        if not match:
            return False

        # Map normalized offsets back to offsets in the original run text.
        mapping = []
        pending_space = False
        for index, char in enumerate(combined):
            if char.isspace():
                if mapping and not pending_space:
                    pending_space = True
            else:
                if pending_space:
                    mapping.append(" ")
                    pending_space = False
                mapping.append(char)

        # Find the corresponding character range by rebuilding a mapping of
        # normalized characters to source offsets.
        source_mapping = []
        output = []
        pending_space_index = None
        for index, char in enumerate(combined):
            if char.isspace():
                if output and pending_space_index is None:
                    pending_space_index = index
                continue
            if pending_space_index is not None:
                output.append(" ")
                source_mapping.append(pending_space_index)
                pending_space_index = None
            output.append(char)
            source_mapping.append(index)

        normalized_text = "".join(output)
        match = re.search(re.escape(normalized_original), normalized_text)
        if not match:
            return False
        start = source_mapping[match.start()] 
        end = source_mapping[match.end() - 1] + 1
    else:
        end = start + len(original)

    offsets = []
    position = 0
    for run in runs:
        offsets.append((position, position + len(run.text)))
        position += len(run.text)

    replaced = False
    for run, (run_start, run_end) in zip(runs, offsets):
        overlap_start = max(run_start, start)
        overlap_end = min(run_end, end)
        if overlap_start >= overlap_end:
            continue

        if not replaced:
            left = run.text[:overlap_start - run_start]
            right = combined[end:run_end] if run_end > end else ""
            run.text = left + replacement + right
            replaced = True
        else:
            if run_end <= end:
                run.text = ""
            else:
                run.text = run.text[end - run_start:]

    return replaced


def _replace_docx_paragraph(paragraph, original: str, replacement: str) -> bool:
    return _replace_across_runs(paragraph.runs, original, replacement)


def _replace_docx(source: Path, destination: Path, patches: list[dict], cancel_event=None) -> dict:
    _check_cancelled(cancel_event)
    if source.resolve() != destination.resolve():
        shutil.copy2(source, destination)
    try :        
        document = Document(destination)
        replaced_count = 0
    
        containers = [document]
        containers.extend(document.sections)
    
        def paragraphs_in(container):
            if hasattr(container, "paragraphs"):
                yield from container.paragraphs
            if hasattr(container, "tables"):
                for table in container.tables:
                    for row in table.rows:
                        for cell in row.cells:
                            yield from cell.paragraphs
                            for nested in cell.tables:
                                yield from paragraphs_in(nested)
    
        paragraphs = list(paragraphs_in(document))
        for section in document.sections:
            paragraphs.extend(section.header.paragraphs)
            paragraphs.extend(section.footer.paragraphs)
    
        for patch in patches:
            if patch.get("success") is not True:
                continue
            original = patch.get("original_clause")
            replacement = patch.get("patched_clause")
            if not isinstance(original, str) or not isinstance(replacement, str):
                continue
            if not original:
                continue
    
            found = False
            for paragraph in paragraphs:
                if _replace_docx_paragraph(paragraph, original, replacement):
                    found = True
            if found:
                replaced_count += 1
    
        _check_cancelled(cancel_event)
        document.save(destination)
        return {"replaced_count": replaced_count}       
        
    except RevisionCancelledError:
        # Clean up partial destination file if it was newly created
        if source.resolve() != destination.resolve() and destination.exists():
            destination.unlink(missing_ok=True)
        raise   


def _is_blank_pdf_page(page) -> bool:
    """Return whether a PDF page has no text or visible drawing/image content."""
    if _normalized(page.get_text("text")):
        return False

    page_dict = page.get_text("dict")
    for block in page_dict.get("blocks", []):
        if block.get("type") == 1:
            return False

    drawings = page.get_drawings()
    return not drawings


def _remove_blank_pdf_pages(pdf_path: Path, cancel_event=None) -> int:
   
    with pymupdf.open(str(pdf_path)) as document:
        blank_pages = [
            page_index
            for page_index in range(document.page_count)
            if _is_blank_pdf_page(document.load_page(page_index))
        ]

        for page_index in reversed(blank_pages): 
            _check_cancelled(cancel_event)
            document.delete_page(page_index)

        if blank_pages: 
            _check_cancelled(cancel_event)
            document.saveIncr()

    return len(blank_pages)


def _replace_pdf(source: Path, destination: Path, patches: list[dict], cancel_event=None) -> dict: 
    _check_cancelled(cancel_event)
    with tempfile.TemporaryDirectory(prefix="legal_ai_revision_") as temp_directory:
        temp_dir = Path(temp_directory)
        intermediate_docx = temp_dir / "converted.docx"

        converter = Converter(str(source))
        try:
            converter.convert(str(intermediate_docx), start=0, end=None) 
        except RevisionCancelledError:
            raise
        except Exception as exc:
            raise RuntimeError(f"Failed to convert PDF to DOCX: {exc}") from exc
        finally:
            converter.close()

        if not intermediate_docx.is_file():
            raise RuntimeError("PDF to DOCX conversion did not create a document")

        patched_docx = temp_dir / "patched.docx"
        shutil.copy2(intermediate_docx, patched_docx)
        details = _replace_docx(patched_docx, patched_docx, patches)

        _check_cancelled(cancel_event)
        
        libreoffice = shutil.which("libreoffice") or shutil.which("soffice")
        if not libreoffice:
            raise RuntimeError("LibreOffice is required to convert the revised DOCX back to PDF")

        result = subprocess.run(
            [
                libreoffice,
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                str(temp_dir),
                str(patched_docx),
            ],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        converted_pdf = temp_dir / "patched.pdf"
        if result.returncode != 0 or not converted_pdf.is_file():
            message = result.stderr.strip() or result.stdout.strip() or "Unknown LibreOffice conversion error"
            raise RuntimeError(f"Failed to convert revised DOCX to PDF: {message}")

        removed_blank_pages = _remove_blank_pdf_pages(converted_pdf) 
        _check_cancelled(cancel_event)
        
        shutil.copy2(converted_pdf, destination)
        details["removed_blank_pages"] = removed_blank_pages
        return details


def create_revised_document(source_path: str | Path, patches: list[dict], cancel_event = None) -> tuple[Path, dict]:
    
    _check_cancelled(cancel_event)
    source = Path(source_path)
    if not source.is_file():
        raise FileNotFoundError(f"Source document does not exist: {source}")

    suffix = _document_format(source)
    if suffix not in {".pdf", ".docx"}:
        raise ValueError("Only PDF and DOCX documents are supported")
    
    destination = _revised_path(source, suffix)
    
    try:
        if suffix == ".pdf":
            details = _replace_pdf(source, destination, patches, cancel_event=cancel_event)
        else:
            details = _replace_docx(source, destination, patches, cancel_event=cancel_event)
    except RevisionCancelledError:
        if destination.exists():
            destination.unlink(missing_ok=True)
            return None, {"status": "cancelled", "message": "Document revision cancelled by user."}
    
    return destination, details
