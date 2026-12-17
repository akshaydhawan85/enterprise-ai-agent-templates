import unittest

from chunker import chunk_text
from pipeline import RagPipeline


class T(unittest.TestCase):
    def test_chunk_overlap_and_validation(self):
        cs = chunk_text("d", "a" * 1000, size=500, overlap=100)
        self.assertEqual(len(cs), 3)
        with self.assertRaises(ValueError):
            chunk_text("d", "x", size=10, overlap=10)

    def test_retrieval_cites_right_doc(self):
        p = RagPipeline()
        p.ingest_text("space", "The telescope observed a distant galaxy and measured its redshift.")
        p.ingest_text("food", "Bake the sourdough bread with flour, water and salt for an hour.")
        r = p.query("How do I bake sourdough bread?")
        self.assertEqual(r["citations"][0]["doc_id"], "food")

    def test_no_context_says_so(self):
        r = RagPipeline().query("anything")
        self.assertEqual(r["citations"], [])
        self.assertIn("don't have enough", r["answer"])

    def test_reingest_replaces(self):
        p = RagPipeline()
        p.ingest_text("d", "alpha beta gamma")
        n = p.store.count()
        p.ingest_text("d", "alpha beta gamma")
        self.assertEqual(p.store.count(), n)

    def test_image_needs_captioner_and_uses_it(self):
        p = RagPipeline()
        with self.assertRaises(RuntimeError):
            p.ingest_image("img", b"x")
        p = RagPipeline(captioner=lambda b: "a red bicycle leaning on a wall")
        p.ingest_image("img", b"x")
        r = p.query("red bicycle")
        self.assertEqual(r["citations"][0]["modality"], "image")


if __name__ == "__main__":
    unittest.main()
