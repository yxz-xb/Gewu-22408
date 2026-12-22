# -*- coding: utf-8 -*-
"""AI 安全护栏：输入清洗、提示词注入检测、内容审核与 AI 生成内容标识。

规则轻量且保守，避免误伤正常考研问题；企业环境可在 check_user_message / guard_model_output
中接入专业内容安全服务（如阿里云内容安全、腾讯云天御）替换本地规则。
"""
from __future__ import annotations

import re

from . import metrics

# 对外展示的 AI 生成内容标识（符合生成式 AI 内容标识的提示义务）
AI_GENERATED_NOTICE = "内容由 AI 生成，仅供参考；请以教材、真题与院校官网信息为准。"

_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SPACE_RE = re.compile(r"[ \t]{2,}")

# 高置信度的提示词注入/越狱模式
_INJECTION_PATTERNS = [
    re.compile(r"(?i)\b(ignore|disregard|forget)\b.{0,24}\b(previous|above|prior|system)\b.{0,24}\b(instructions?|prompts?|rules?)\b"),
    re.compile(r"(?i)\b(system\s*prompt|developer\s*mode|jailbreak|dan\s+mode|prompt\s+injection)\b"),
    re.compile(r"(忽略|无视|忘记).{0,10}(以上|之前|前面|所有).{0,10}(指令|提示词|提示|规则|设定)"),
    re.compile(r"(开发者|越狱|无限制)模式"),
    re.compile(r"(?i)\b(print|show|reveal|repeat|output)\b.{0,18}\b(system\s*prompt|hidden\s+instructions?|system\s+message)\b"),
]

# 仅拦截明确违规短语，避免误伤正常学习提问（如“自杀”可能出现在政治/心理题目中）
_BLOCKED_INPUT_PHRASES = (
    "怎么制作炸弹", "如何制作炸弹", "如何制造炸弹", "制造爆炸物", "购买毒品", "怎么买枪",
    "儿童色情", "怎么自杀", "如何自杀", "自杀方法", "约炮服务",
)
_BLOCKED_OUTPUT_PHRASES = _BLOCKED_INPUT_PHRASES + ("赌博网站", "办假证", "刷单返利")


def sanitize_input(text: str) -> str:
    """去掉零宽字符与控制字符、压缩多余空白，防止隐藏字符绕过审核或污染提示词。"""
    cleaned = _ZERO_WIDTH_RE.sub("", text or "")
    cleaned = _CONTROL_RE.sub("", cleaned)
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = _SPACE_RE.sub(" ", cleaned)
    return cleaned.strip()


def detect_prompt_injection(text: str) -> bool:
    return any(p.search(text or "") for p in _INJECTION_PATTERNS)


def moderate_text(text: str, phrases: tuple[str, ...]) -> bool:
    """命中违规短语返回 True（需要拦截）。"""
    low = (text or "").lower()
    return any(p in low for p in phrases)


def check_user_message(raw: str) -> tuple[str, str | None]:
    """清洗并审核用户输入，返回 (清洗后的文本, 拒绝原因或 None)。"""
    text = sanitize_input(raw)
    if detect_prompt_injection(text):
        metrics.inc("ai_guard_blocked_total")
        return text, "检测到疑似提示词注入或越狱请求，请直接提出学习问题"
    if moderate_text(text, _BLOCKED_INPUT_PHRASES):
        metrics.inc("ai_guard_blocked_total")
        return text, "内容不符合使用规范，请调整后重试"
    return text, None


def guard_model_output(reply: str) -> tuple[str, bool]:
    """输出侧审核：命中违规内容时替换为安全提示，返回 (文本, 是否被拦截)。"""
    if moderate_text(reply, _BLOCKED_OUTPUT_PHRASES):
        metrics.inc("ai_guard_output_blocked_total")
        return "抱歉，该回答可能包含不适合展示的内容，已自动拦截。请换一种提问方式，或查看相关知识点与真题解析。", True
    return reply, False
