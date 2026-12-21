from unittest import TestCase
from unittest.mock import patch

from src.chunker import get_chunks


class GetChunksTests(TestCase):
    @patch(
        "src.chunker.get_section_records",
        return_value=[
            {
                "record_index": 0,
                "section_number": "1",
                "heading_remainder": "Test heading",
            }
        ],
    )
    @patch(
        "src.chunker.get_page_records",
        return_value=[
            {"pdf_page": 10, "text": "1. Test heading. - Some statutory text."}
        ],
    )
    @patch(
        "src.chunker.split_illustrations",
        return_value=(
            "Core statutory text.",
            [{"label": "a", "text": "Illustration text."}],
        ),
    )
    def test_uses_document_id_from_knowledge_source(
        self, _get_page_records, _get_section_records, _split_illustrations
    ):
        document_id = "india_contract_act_1872"

        chunks = get_chunks(
            {
                "document_id": document_id,
                "name": "The Indian Contract Act, 1872",
                "document_type": "Act",
            },
            "unused.pdf",
            1,
            266,
        )

        self.assertEqual(chunks[0]["document_id"], document_id)
        self.assertTrue(all(chunk["document_id"] == document_id for chunk in chunks))
        chunk_ids = [chunk["chunk_id"] for chunk in chunks]
        self.assertEqual(len(set(chunk_ids)), len(chunk_ids))
        self.assertTrue(
            all(
                chunk_id.isalnum() and len(chunk_id) <= 10
                for chunk_id in chunk_ids
            )
        )
        self.assertTrue(
            all(
                chunk["parent_chunk_id"] == chunks[0]["chunk_id"]
                for chunk in chunks[1:]
            )
        )
