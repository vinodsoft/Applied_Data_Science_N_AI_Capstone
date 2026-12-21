import json
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import MagicMock, patch

from src.config import settings
from src.pipeline import collect_documents, run_ingestion_pipeline


class CollectDocumentsTests(TestCase):
    def test_regenerates_cached_chunks_with_missing_document_id(self):
        document_id = "india_contract_act_1872"
        source = {
            "document_id": document_id,
            "name": "The Indian Contract Act, 1872",
            "document_type": "Act",
            "start_section_no": 1,
            "end_section_no": 266,
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            processed_dir = Path(temp_dir) / "processed"
            chunk_file = (
                processed_dir
                / "acts"
                / "the_indian_contract_act_1872_processed.json"
            )
            chunk_file.parent.mkdir(parents=True)
            chunk_file.write_text(
                json.dumps([{"chunk_id": "None_s1", "document_id": None}]),
                encoding="utf-8",
            )
            pdf_path = Path(temp_dir) / "source.pdf"
            pdf_path.touch()
            regenerated_chunks = [
                {
                    "chunk_id": f"{document_id}_s1",
                    "document_id": document_id,
                }
            ]

            with (
                patch.object(settings, "PROCESSED_DIR", processed_dir),
                patch("src.pipeline._download_source", return_value=pdf_path),
                patch("src.pipeline.pymupdf.open", return_value=MagicMock()),
                patch(
                    "src.pipeline.get_chunks",
                    return_value=regenerated_chunks,
                ) as get_chunks,
            ):
                report = collect_documents([source])

            get_chunks.assert_called_once()
            self.assertEqual(report["total_chunks"], 1)
            self.assertEqual(report["sources"][0]["chunks"], 1)
            saved_chunks = json.loads(chunk_file.read_text(encoding="utf-8"))
            self.assertEqual(saved_chunks[0]["document_id"], document_id)


class SelectedIngestionTests(TestCase):
    def test_ingests_only_selected_sources_without_resetting_the_collection(self):
        selected_source = {
            "source_id": "selected-source",
            "document_id": "selected-document",
            "name": "Selected Document",
            "document_type": "Act",
        }
        other_source = {
            "source_id": "other-source",
            "document_id": "other-document",
            "name": "Other Document",
            "document_type": "Act",
        }
        data_manager = MagicMock()
        data_manager.get_knowledge_sources_for_ingestion.return_value = [
            selected_source,
            other_source,
        ]
        collected_source = {
            **selected_source,
            "chunks": 1,
            "chunk_file": "selected_processed.json",
        }

        with (
            patch("src.pipeline.clear_knowledge_source_artifacts") as clear_artifacts,
            patch("src.pipeline.delete_points_by_document_ids") as delete_points,
            patch(
                "src.pipeline.collect_documents",
                return_value={"sources": [collected_source]},
            ) as collect,
            patch(
                "src.pipeline.create_embeddings",
                return_value=[{**collected_source, "embedding_created": True}],
            ),
            patch(
                "src.pipeline.save_vectors",
                return_value=[{**collected_source, "vector_saved": True}],
            ),
        ):
            result = run_ingestion_pipeline(
                data_manager,
                selected_document_ids=["selected-document"],
            )

        data_manager.reset_knowledge_source_ingestion.assert_not_called()
        clear_artifacts.assert_called_once_with([selected_source])
        delete_points.assert_called_once()
        self.assertEqual(delete_points.call_args.args[1], ["selected-document"])
        collect.assert_called_once_with([selected_source])
        self.assertEqual(result["total_sources"], 1)
        self.assertEqual(result["processed_sources"], 1)
