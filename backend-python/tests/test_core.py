# -*- coding: utf-8 -*-
"""核心逻辑单元测试（不依赖 Redis / MySQL / 外网）：python -m unittest discover -s tests"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import ai_engine  # noqa: E402
from app import practice as pg  # noqa: E402


class GradeQuestionTests(unittest.TestCase):
    def test_single_correct_and_wrong(self):
        q = {"id": "q1", "type": "single", "answer": "B", "score": 2,
             "options": [{"key": "A", "text": "a"}, {"key": "B", "text": "b"}]}
        self.assertTrue(pg.grade_question(q, "B")["isCorrect"])
        self.assertFalse(pg.grade_question(q, "A")["isCorrect"])
        self.assertEqual(pg.grade_question(q, "B")["scoreAwarded"], 2.0)

    def test_fill_and_essay(self):
        q = {"id": "q2", "type": "fill", "answer": "栈", "score": 4}
        self.assertTrue(pg.grade_question(q, "栈")["isCorrect"])
        q3 = {"id": "q3", "type": "essay", "answer": "先序遍历根左右", "score": 10,
              "scorePoints": ["先访问根结点", "再遍历左子树", "最后遍历右子树"]}
        res = pg.grade_question(q3, "先访问根结点，再遍历左子树，最后遍历右子树")
        self.assertTrue(res["isCorrect"])


class LocalTutorTests(unittest.TestCase):
    ctx = {"stats": {}, "weakPoints": [], "weakDirections": [], "daysToExam": 100, "user": {}}

    def test_math_answers(self):
        reply, _ = ai_engine.generate_local_reply("1+1", self.ctx)
        self.assertIn("1+1 = 2", reply)
        reply, _ = ai_engine.generate_local_reply("2的10次方", self.ctx)
        self.assertIn("1024", reply)

    def test_known_knowledge(self):
        reply, _ = ai_engine.generate_local_reply("帮我总结redis相关的知识点", self.ctx)
        self.assertIn("Redis", reply)
        self.assertIn("缓存", reply)
        reply, _ = ai_engine.generate_local_reply("栈和队列的区别是什么", self.ctx)
        self.assertIn("LIFO", reply)
        self.assertIn("FIFO", reply)

    def test_anthropic_payload_and_extract(self):
        system, conv = ai_engine._anthropic_payload([
            {"role": "system", "content": "你是助教"},
            {"role": "user", "content": "你好"},
            {"role": "assistant", "content": "你好！"},
        ])
        self.assertEqual(system, "你是助教")
        self.assertEqual([m["role"] for m in conv], ["user", "assistant"])
        text = ai_engine._extract_anthropic_text({"content": [
            {"type": "thinking", "thinking": "内部思考"},
            {"type": "text", "text": "正式回答"},
        ]})
        self.assertEqual(text, "正式回答")

    def test_valid_reply_filters_bad_gateway_text(self):
        self.assertFalse(ai_engine._valid_reply("我是 Semalt FreeAI 模型，来自网站 keysapiaifree.com。"))
        self.assertFalse(ai_engine._valid_reply("**结论先"))
        self.assertTrue(ai_engine._valid_reply("Redis 是基于内存的键值数据库，常用于缓存、会话和排行榜等场景。"))


if __name__ == "__main__":
    unittest.main()
