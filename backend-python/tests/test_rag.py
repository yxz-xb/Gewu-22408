# -*- coding: utf-8 -*-
"""RAG 检索单元测试：向量化、文档构建、排序与用户私有文档召回。"""
import asyncio
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import rag  # noqa: E402


class EvalCaseTests(unittest.TestCase):
    def test_default_eval_cases_cover_all_subjects(self):
        from app import rag_eval

        cases = rag_eval.DEFAULT_CASES
        self.assertGreaterEqual(len(cases), 30)
        self.assertEqual({c["subject"] for c in cases}, {"408", "math", "english", "politics"})
        for case in cases:
            self.assertTrue(case["query"])
            self.assertTrue(case["keywords"])
            self.assertTrue(case["expectTypes"])


class EmbedTests(unittest.TestCase):
    def test_embed_deterministic_and_normalized(self):
        v1 = rag.embed("栈和队列的区别")
        v2 = rag.embed("栈和队列的区别")
        self.assertEqual(len(v1), rag._EMBED_DIM)
        self.assertEqual(v1, v2)
        norm = sum(x * x for x in v1) ** 0.5
        self.assertAlmostEqual(norm, 1.0, places=6)
        self.assertNotEqual(v1, rag.embed("操作系统 PV 操作"))

    def test_empty_text_zero_vector(self):
        vec = rag.embed("")
        self.assertEqual(len(vec), rag._EMBED_DIM)
        self.assertEqual(sum(vec), 0.0)


class DocBuildTests(unittest.TestCase):
    def test_build_global_docs(self):
        papers = [{
            "id": "paper-test", "shortTitle": "2026 测试卷", "subject": "408",
            "_full": {"questions": [{
                "id": "q-1", "number": 1, "stem": "栈的特点是什么？", "type": "single",
                "options": [{"key": "A", "text": "先进先出"}, {"key": "B", "text": "后进先出"}],
                "answer": "B", "knowledgePoints": ["栈"], "module": "数据结构",
                "explanation": {"approach": "LIFO"},
            }]},
        }]
        videos = [{"id": "v-test", "title": "栈与队列精讲", "subject": "408", "summary": "对比栈和队列", "tags": ["栈"]}]
        docs = rag._build_docs(papers, videos)
        types = {d["type"] for d in docs}
        self.assertIn("knowledge", types)
        self.assertIn("video", types)
        self.assertIn("question", types)
        qdoc = next(d for d in docs if d["type"] == "question")
        self.assertEqual(qdoc["url"], "/papers/paper-test/practice?mode=single&q=q-1")
        self.assertEqual(qdoc["paperId"], "paper-test")

    def test_build_user_docs(self):
        docs = rag.build_user_docs(
            notes=[{"id": "n1", "title": "红黑树插入调整", "subject": "408", "tags": ["红黑树"],
                    "content": "叔结点为红时变色，为黑时旋转。"}],
            wrongs=[{"questionId": "q-9", "paperId": "paper-test", "subject": "408",
                     "stem": "红黑树插入后最多旋转几次？", "knowledgePoints": ["红黑树"],
                     "correctAnswer": "2", "explanation": {"approach": "最多两次旋转"}}],
        )
        self.assertEqual({d["type"] for d in docs}, {"note", "wrong"})
        note = next(d for d in docs if d["type"] == "note")
        self.assertEqual(note["url"], "/notes?open=n1")
        wrong = next(d for d in docs if d["type"] == "wrong")
        self.assertEqual(wrong["url"], "/wrongs/q-9/redo")
        self.assertEqual(len(note["vector"]), rag._EMBED_DIM)


class RetrieveTests(unittest.TestCase):
    def setUp(self):
        docs = rag._build_docs([], [])
        for d in docs:
            d["vector"] = rag.embed(d["title"] + " " + d["text"])
        rag._INDEX["docs"] = docs
        rag._INDEX["built_at"] = time.time()

    def tearDown(self):
        rag.invalidate()

    def test_retrieve_known_knowledge(self):
        hits = asyncio.run(rag.retrieve("栈和队列的区别是什么", k=3))
        self.assertTrue(hits)
        top = hits[0]
        self.assertIn("栈", top["title"] + top["snippet"])
        self.assertIn(top["type"], {"knowledge", "video", "question"})
        self.assertTrue(top["url"].startswith("/"))

    def test_retrieve_returns_empty_for_short_query(self):
        self.assertEqual(asyncio.run(rag.retrieve("a", k=3)), [])

    def test_user_docs_are_retrieved(self):
        user_docs = rag.build_user_docs(
            notes=[{"id": "n-rb", "title": "红黑树插入调整笔记", "subject": "408", "tags": ["红黑树"],
                    "content": "红黑树插入后通过变色与旋转调整：叔结点为红时变色，叔结点为黑时旋转。"}],
        )
        hits = asyncio.run(rag.retrieve("红黑树插入调整怎么做", k=5, user_docs=user_docs))
        self.assertTrue(any(h["type"] == "note" and h["noteId"] == "n-rb" for h in hits))

    def test_invalidate_clears_index(self):
        rag.invalidate()
        stats = rag.index_stats()
        self.assertFalse(stats["built"])
        self.assertEqual(stats["docs"], 0)


if __name__ == "__main__":
    unittest.main()
