import os
import tempfile
import unittest

from assistant import RepoAssistant
from indexer import index_repo


def make_repo():
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, "src"))
    os.makedirs(os.path.join(d, "node_modules"))
    open(os.path.join(d, "src", "billing.py"), "w").write("def calculate_invoice_total(items):\n    return sum(i.price for i in items)\n")
    open(os.path.join(d, "src", "auth.py"), "w").write("def verify_password(user, password):\n    return hash(password) == user.hash\n")
    open(os.path.join(d, "node_modules", "junk.js"), "w").write("function calculateInvoiceTotal(){}")
    open(os.path.join(d, ".env"), "w").write("SECRET=do-not-index")
    return d


class T(unittest.TestCase):
    def test_skips_junk_and_secrets(self):
        refs = {c.path for c in index_repo(make_repo())}
        self.assertEqual(refs, {"src/billing.py", "src/auth.py"})

    def test_finds_by_identifier_words(self):
        a = RepoAssistant(make_repo())
        r = a.ask("where is the invoice total calculated?")
        self.assertTrue(r["citations"][0].startswith("src/billing.py:"))

    def test_nothing_relevant(self):
        r = RepoAssistant(make_repo()).ask("kubernetes ingress controller")
        self.assertEqual(r["citations"], [])

    def test_llm_receives_context(self):
        seen = []
        a = RepoAssistant(make_repo(), llm=lambda p: seen.append(p) or "ok")
        a.ask("verify password")
        self.assertIn("src/auth.py", seen[0])


if __name__ == "__main__":
    unittest.main()
