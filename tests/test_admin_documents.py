import io
import unittest
from unittest.mock import AsyncMock, Mock

from backend.utils.admin_auth import AdminSessions
from backend.utils.admin_documents import catalog, clean_filename, copy_upload, document_chunks


class AdminTests(unittest.IsolatedAsyncioTestCase):
    def test_login_capacity_logout_and_expiry(self):
        clock = Mock(return_value=1)
        sessions = AdminSessions(10, 2, clock)
        for token in ("a", "b", "c"):
            sessions.add(token)
        self.assertNotIn("a", sessions)
        self.assertIn("b", sessions)
        sessions.discard("b")
        self.assertNotIn("b", sessions)
        clock.return_value = 11
        self.assertNotIn("c", sessions)

    def test_metadata_only_across_batches(self):
        collection = Mock()
        doc = {"document_id": "one", "file_name": "A.pdf"}
        collection.get.side_effect = [{"metadatas": [doc, None]}, {"metadatas": [doc]}]
        docs, count = catalog(collection, 2)
        self.assertEqual((len(docs), docs[0]["chunk_count"], count), (1, 2, 3))
        collection.get.assert_called_with(include=["metadatas"], limit=2, offset=2)

    def test_scoped_chunks_sorted(self):
        collection = Mock()
        collection.get.return_value = {"documents": ["b", "a"],
                                       "metadatas": [{"chunk_index": 1}, {"chunk_index": 0}]}
        self.assertEqual([r["content"] for r in document_chunks(collection, "a")], ["a", "b"])
        collection.get.assert_called_once_with(where={"document_id": "a"}, include=["documents", "metadatas"])

    async def test_upload_boundary(self):
        self.assertEqual(clean_filename(r"folder\sub/file.txt"), "file.txt")
        stream = AsyncMock()
        stream.read.side_effect = [b"abc", b"", b"abc", b"d"]
        self.assertEqual(await copy_upload(stream, io.BytesIO(), 3), 3)
        with self.assertRaises(OverflowError):
            await copy_upload(stream, io.BytesIO(), 3)
