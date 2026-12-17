import json
import os
import numpy as np
import re
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5
from src.logger import getLogger
import pymupdf
from pypdf import PdfReader
from collections import Counter
import pandas as pd

logger = getLogger(__name__, "chunker.log")

FOOTNOTE_PREFIX = re.compile(
    r"^(?:Subs?\.|Ins?\.|Added\b|See\b|Cf\.|Rep\.|"
    r"The\s+words\b|The\s+Chapters\b|For\s+the\b|"
    r"This\s+Act\b|Paragraph\b|The\s+second\s+Illustration\b)",
    re.IGNORECASE
)

CHAPTER_RE = re.compile(
    r"^CHAPTER\s+([IVXLCDM]+)\b",
    re.IGNORECASE
)

ILLUSTRATION_HEADING_RE = re.compile(
    r"^\s*Illustrations?\s*[:.—-]?\s*$",
    re.IGNORECASE
)

LETTERED_ILLUSTRATION_RE = re.compile(
    r"(?m)^\s*\(([a-z])\)\s*"
)

def normalize_line(line):
    line = line.replace("\x00", " ")
    line = re.sub(r"\s+", " ", line).strip()
    line = re.sub(
        r"^\s*1\s*\[\s*(\d{1,3}[A-Z]?)\s*\.",
        r"\1.",
        line
    )
    line = re.sub(r"^\s*1151\s*\.", "151.", line)
    return line


def section_candidate(line, section_start, section_end):
    """
    Return (section_number, heading_remainder), or None.
    Handles:
      16. "Undue influence" defined.—...
      [16. "Undue influence" defined.—...
      1[16. "Undue influence" defined.—...
    """

    m = re.match(r"^\s*(?:(\d+)\s*)?\[\s*(\d{1,3}[A-Z]?)\s*\.\s*(.*)$", line)
    if m:
        section_no = m.group(2)
        remainder = m.group(3)
    else:
        m = re.match(r"^\s*(\d{1,3}[A-Z]?)\s*\.\s*(.*)$", line)

        if not m:
            return None
        section_no = m.group(1)
        remainder = m.group(2)

    if FOOTNOTE_PREFIX.match(remainder):
        return None

    number = int(re.match(r"\d+", section_no).group())

    if not section_start <= number <= section_end:
        return None

    if len(remainder.strip()) < 3:
        return None

    return section_no, remainder

def section_sort_key(section_no):
    m = re.fullmatch(r"(\d+)([A-Z]?)", section_no)
    return int(m.group(1)), m.group(2)

def chapter_at_record(page_records, record_index):
    chapter_no = None
    chapter_title = None

    for record in page_records[:record_index + 1]:
        text = record["text"]
        match = CHAPTER_RE.match(text)

        if match:
            chapter_no = match.group(1).upper()
            chapter_title = None

        elif chapter_no and chapter_title is None:
            if not text.upper().startswith("CHAPTER "):
                chapter_title = text

    if chapter_no is None:
        return {
            "chapter_number": None,
            "chapter_title": "Preliminary"
        }

    return {
        "chapter_number": chapter_no,
        "chapter_title": chapter_title
    }
    
def split_illustrations(section_text):
    """
    Return:
        core_text
        illustration_items

    Lettered illustrations (a), (b), etc. are split individually.
    Unlettered illustrations remain one child chunk.
    """

    lines = section_text.splitlines()

    heading_positions = [
        i for i, line in enumerate(lines)
        if ILLUSTRATION_HEADING_RE.match(line.strip())
    ]

    if not heading_positions:
        return section_text.strip(), []

    core_parts = []
    illustration_items = []
    cursor = 0

    for block_no, heading_idx in enumerate(heading_positions):

        next_heading = (
            heading_positions[block_no + 1]
            if block_no + 1 < len(heading_positions)
            else len(lines)
        )

        core_before = "\n".join(
            lines[cursor:heading_idx]
        ).strip()

        if core_before:
            core_parts.append(core_before)

        block_text = "\n".join(
            lines[heading_idx + 1:next_heading]
        ).strip()

        if block_text:
            labels = list(
                LETTERED_ILLUSTRATION_RE.finditer(block_text)
            )

            if labels:
                for i, label_match in enumerate(labels):

                    start = label_match.start()

                    end = (
                        labels[i + 1].start()
                        if i + 1 < len(labels)
                        else len(block_text)
                    )

                    item_text = block_text[start:end].strip()

                    if item_text:
                        illustration_items.append({
                            "label": label_match.group(1),
                            "text": item_text
                        })

            else:
                illustration_items.append({
                    "label": None,
                    "text": block_text
                })

        cursor = next_heading

    trailing = "\n".join(lines[cursor:]).strip()

    if trailing:
        core_parts.append(trailing)

    return "\n\n".join(core_parts).strip(), illustration_items


def split_subsections(core_text):
    """
    Split statutory content at markers such as:
        (1), (2), (a), (b)

    Any text before the first marker remains a section_body chunk.
    """

    marker_re = re.compile(
        r"(?m)(?<!\w)\((\d{1,2}|[a-z])\)\s*"
    )

    matches = list(marker_re.finditer(core_text))

    if not matches:
        return [{
            "label": None,
            "text": core_text.strip(),
            "kind": "section_body"
        }]

    parts = []

    prefix = core_text[:matches[0].start()].strip()

    if prefix:
        parts.append({
            "label": None,
            "text": prefix,
            "kind": "section_body"
        })

    for idx, match in enumerate(matches):

        start = match.start()

        end = (
            matches[idx + 1].start()
            if idx + 1 < len(matches)
            else len(core_text)
        )

        text_part = core_text[start:end].strip()
        label = match.group(1)

        kind = (
            "subsection"
            if label.isdigit()
            else "clause"
        )

        if text_part:
            parts.append({
                "label": label,
                "text": text_part,
                "kind": kind
            })

    return parts


def get_page_records(file_path, start=0, end=None): 
    page_records = []
    reader = PdfReader(file_path) 
    if end is None or end <= 0:
        end = len(reader.pages)
        
    for page_index in range(start, end):
        page_text = reader.pages[page_index].extract_text() or ""

        for raw_line in page_text.splitlines():
            line = normalize_line(raw_line)

            if not line:
                continue

            # Ignore standalone printed page numbers.
            if re.fullmatch(r"\d{1,2}", line):
                continue

            page_records.append({
                "pdf_page": page_index + 1,
                "text": line
            })

    return page_records


def get_section_records(page_records, start, end) :
    section_starts = []
    last_key = (0, "")
    
    for index, record in enumerate(page_records):
        candidate = section_candidate(record["text"], start, end)

        if not candidate:
            continue

        section_no, remainder = candidate
        key = section_sort_key(section_no)

        # Reject candidates that move backwards in the statutory sequence.
        # This filters footnote references such as "1. See section 135".
        if key <= last_key:
            continue

        section_starts.append({
            "record_index": index,
            "section_number": section_no,
            "heading_remainder": remainder,
            "pdf_page": record["pdf_page"]
        })

        last_key = key
    
    return section_starts
    
    
def get_chunks(source, file_path, start_sec, end_sec):
    st_page_no = source.get('start_page')
    en_page_no = source.get('end_page')
    doc_id     = source.get('document_id')
    doc_name   = source.get('name')
    doc_year   = source.get('year')
    doc_type   = source.get('document_type')
    source_file = Path(file_path).name
    st_index = 0
    en_index = 0;
    if st_page_no and int(st_page_no) > 0:
        st_index = int(st_page_no)-1
    if en_page_no and int(en_page_no) > 0:
        en_index = int(en_page_no) - 1
        
    page_records = get_page_records(file_path, st_index, en_index)
    
    if len(page_records) == 0 :
        return [];
    
    section_starts = get_section_records(page_records, start_sec, end_sec)
    
    
    parent_chunks = []
    child_chunks = []
    
    for position, start in enumerate(section_starts):
        begin = start["record_index"]
        
        end = (
            section_starts[position + 1]["record_index"]
            if position + 1 < len(section_starts)
            else len(page_records)
        )

        section_records = page_records[begin:end]

        full_text = "\n".join(
            record["text"] for record in section_records
        ).strip()

        if not full_text:
            continue

        section_no = start["section_number"]
        heading = start["heading_remainder"].strip()

        # Best-effort title extraction from the heading line.
        title = re.split(r"\s*[.]\s*[—–-]\s*|\s*[—–-]\s*", heading, maxsplit=1)[0].strip(" .—–-")
        
        logger.info("section_starts st: %s, en: %s", begin, end)
        
        chapter = chapter_at_record(page_records, begin)

        page_start = min(
            record["pdf_page"] for record in section_records
        )

        page_end = max(
            record["pdf_page"] for record in section_records
        )

        parent_id = f"{doc_id}_s{section_no}"

        core_text, illustrations = split_illustrations(full_text)

        # Parent: complete section text, including illustrations.
        parent = {
            "chunk_id": parent_id,
            "parent_chunk_id": None,
            "chunk_type": "section",
            "document_id": doc_id,
            "document_name": doc_name,
            "document_year": doc_year,
            "document_type":doc_type,
            "chapter_number": chapter["chapter_number"],
            "chapter_title": chapter["chapter_title"],
            "section_number": section_no,
            "section_title": title,
            "text": full_text,
            "page_start": page_start,
            "page_end": page_end,
            "source_file": source_file,
            "source_link": source.get('link'),
            "has_illustrations": bool(illustrations),
            "illustration_count": len(illustrations)
        }

        parent_chunks.append(parent)       

        if core_text:

            provision_parts = split_subsections(core_text)

            for part_index, part in enumerate(provision_parts, start=1):

                if part["kind"] == "section_body":
                    child_id = f"{parent_id}_body"

                else:
                    child_id = (
                        f"{parent_id}_{part['kind']}_"
                        f"{part['label']}_{part_index}"
                    )

                child_chunks.append({
                    **{k: parent[k] for k in [
                        "document_id",
                        "document_name",
                        "document_year",
                        "chapter_number",
                        "chapter_title",
                        "section_number",
                        "section_title",
                        "page_start",
                        "page_end",
                        "source_file",
                        "source_link"
                    ]},

                    "chunk_id": child_id,
                    "parent_chunk_id": parent_id,
                    "chunk_type": part["kind"],
                    "subsection_label": part["label"],
                    "text": part["text"]
                })


        # Illustration children.
        for illustration_index, illustration in enumerate(illustrations, start=1):

            suffix = (illustration["label"] or str(illustration_index))

            child_chunks.append({
                **{k: parent[k] for k in [
                    "document_id",
                    "document_name",
                    "document_year",
                    "document_type",
                    "chapter_number",
                    "chapter_title",
                    "section_number",
                    "section_title",
                    "page_start",
                    "page_end",
                    "source_file",
                    "source_link"
                ]},

                "chunk_id": f"{parent_id}_illustration_{suffix}",
                "parent_chunk_id": parent_id,
                "chunk_type": "illustration",
                "illustration_label": illustration["label"],
                "text": illustration["text"]
            })
    
    return parent_chunks + child_chunks
