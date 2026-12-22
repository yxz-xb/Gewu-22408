# -*- coding: utf-8 -*-
"""从公开整理的历年真题数据重建 papers.json（2009—2026 全量）。

数据来源（均保存在 scripts/_tmp，仅构建时使用）：
- 408：43aquarius/cs408（2009—2026，47 题/年，含答案与逐题解析）
- 数学二：SolitaryJune/math302-zhenti（2009—2026，22—23 题/年，含解析）
- 政治：Nishino0525Nanase/kaoyan-politics（2009—2026，38 题/年）
- 英语二：zhaoyang51/ZY_English（2010—2026 阅读/完形/新题型/翻译）+ LIziak112/structured-kaoyan-english（2010—2025 写作范文与解析）
"""
import glob
import json
import os
import re
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = os.path.join(ROOT, "scripts", "_tmp")
OUT = os.path.join(ROOT, "backend-java", "src", "main", "resources", "data", "papers.json")
TODAY = "2026-12-16"

SUBJECT_NAMES = {
    "politics": "思想政治理论",
    "english": "英语二",
    "math": "数学二",
    "408": "408 计算机学科专业基础",
}
SUBJECT_TITLES = {
    "politics": "思想政治理论",
    "english": "英语（二）",
    "math": "数学（二）",
    "408": "408 计算机学科专业基础",
}
SUB_SUBJECT_NAMES = {
    "ds": "数据结构",
    "co": "计算机组成原理",
    "os": "操作系统",
    "cn": "计算机网络",
    "calculus": "高等数学",
    "linear": "线性代数",
    "cloze": "完形填空",
    "reading": "阅读理解",
    "partb": "新题型",
    "translation": "翻译",
    "writing": "写作",
    "marxism": "马克思主义基本原理",
    "mao": "毛泽东思想和中国特色社会主义理论体系概论",
    "history": "中国近现代史纲要",
    "ethics": "思想道德与法治",
    "current": "形势与政策",
    "newthought": "习近平新时代中国特色社会主义思想",
}


def video_for(subject, sub, module, text):
    t = f"{module} {text}"
    if subject == "408":
        if sub == "ds":
            if re.search(r"树|二叉|森林|哈夫曼|线索|遍历|堆", t):
                return "v-ds-02"
            if re.search(r"图|最短路径|Dijkstra|Floyd|拓扑|生成树|关键路径|邻接|AOE|AOV", t):
                return "v-ds-03"
            return "v-ds-01"
        if sub == "co":
            if re.search(r"浮点|IEEE|补码|原码|反码|移码|定点|溢出|表示", t):
                return "v-co-02"
            if re.search(r"流水线|指令|CPU|冒险|转发|控制器|微程序|总线", t):
                return "v-co-03"
            return "v-co-01"
        if sub == "os":
            if re.search(r"PV|信号量|同步|互斥|死锁|银行家|调度", t):
                return "v-os-03" if re.search(r"调度|死锁|银行家", t) else "v-os-01"
            if re.search(r"页|虚拟|内存|地址|TLB|分段|分页|置换|文件|磁盘", t):
                return "v-os-02"
            return "v-os-01"
        if sub == "cn":
            if re.search(r"TCP|UDP|传输|拥塞|握手|挥手|流量控制", t):
                return "v-cn-01"
            if re.search(r"IP|子网|CIDR|路由|网络层|ARP|ICMP|NAT|IPv6", t):
                return "v-cn-02"
            return "v-cn-01"
    if subject == "math":
        if re.search(r"行列式|矩阵|向量|线性方程组|特征值|特征向量|二次型|相似|线性相关|线性无关|秩", t):
            return "v-math-03"
        if re.search(r"中值定理|罗尔|拉格朗日|柯西|泰勒|证明|不等式|辅助函数", t):
            return "v-math-02"
        return "v-math-01"
    if subject == "english":
        if re.search(r"写作|writing", t, re.I):
            return "v-eng-03"
        if re.search(r"翻译|translation|长难句", t, re.I):
            return "v-eng-02"
        return "v-eng-01"
    if subject == "politics":
        if re.search(r"史纲|近代史|1840|1949|洋务|辛亥|抗战|新中国", t):
            return "v-pol-03"
        if re.search(r"政经|资本|剩余价值|商品|价值规律|垄断|经济", t):
            return "v-pol-02"
        return "v-pol-01"
    return ""


def clean_text(s):
    if s is None:
        return ""
    s = str(s).replace("\r\n", "\n").replace("\r", "\n")
    s = re.sub(r"[ \t]+\n", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def first_sentence(text, limit=180):
    text = re.sub(r"\s+", " ", clean_text(text))
    m = re.match(r"(.+?[。！？!?\.])(?:\s|$)", text)
    s = m.group(1) if m and len(m.group(1)) < limit else text[:limit]
    return s.strip()


def math_plain(s):
    s = str(s or "")
    s = s.replace("$", "")
    for a, b in [("\\left", ""), ("\\right", ""), ("\\,", ""), ("\\;", ""), ("\\!", ""), ("\\ ", ""), ("\\displaystyle", "")]:
        s = s.replace(a, b)
    s = re.sub(r"\\(?:dfrac|frac)\s*\{([^{}]*)\}\s*\{([^{}]*)\}", r"(\1)/(\2)", s)
    for _ in range(3):
        s = re.sub(r"\\(?:dfrac|frac)\s*\{([^{}]*)\}\s*\{([^{}]*)\}", r"(\1)/(\2)", s)
    s = re.sub(r"\\sqrt(?:\s*\{([^{}]*)\}|\s*([^\s]))", lambda m: "sqrt(" + (m.group(1) or m.group(2) or "") + ")", s)
    for a, b in [("\\pi", "pi"), ("\\ln", "ln"), ("\\log", "log"), ("\\sin", "sin"), ("\\cos", "cos"),
                 ("\\tan", "tan"), ("\\arcsin", "arcsin"), ("\\arccos", "arccos"), ("\\arctan", "arctan"),
                 ("\\cdot", "*"), ("\\times", "*"), ("\\div", "/"), ("\\leqslant", "<="), ("\\geqslant", ">="),
                 ("\\leq", "<="), ("\\geq", ">="), ("\\neq", "!="), ("\\to", "->"), ("\\infty", "inf"),
                 ("\\alpha", "alpha"), ("\\beta", "beta"), ("\\gamma", "gamma"), ("\\lambda", "lambda"),
                 ("\\theta", "theta"), ("\\xi", "xi"), ("\\eta", "eta"), ("\\mathrm{d}", "d"), ("\\mathrm{e}", "e"),
                 ("\\text", ""), ("\\mathrm", ""), ("\\quad", " "), ("\\qquad", " ")]:
        s = s.replace(a, b)
    s = re.sub(r"\\[a-zA-Z]+", "", s)
    s = s.replace("{", "").replace("}", "").replace("\\", "")
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def essay_points(text, max_n=5):
    t = clean_text(text)
    if not t:
        return []
    # 优先按 (1)(2)... / （1）（2） 拆分
    parts = re.split(r"\n?\s*(?:\*\*)?[（(]\s*[1-9一二三四五六七八九]\s*[）)]\s*(?:\*\*)?", t)
    parts = [p.strip(" \n*") for p in parts if len(p.strip(" \n*")) >= 6]
    if len(parts) <= 1:
        parts = [p.strip() for p in re.split(r"\n{2,}|\n", t) if len(p.strip()) >= 8]
    if len(parts) <= 1:
        parts = [p.strip() for p in re.split(r"(?<=[。；;！？!?])\s*", t) if len(p.strip()) >= 8]
    if len(parts) <= 1 and len(t) > 30:
        # 按长度切分长段落
        seg = re.split(r"[。；;]", t)
        parts = [x.strip() for x in seg if len(x.strip()) >= 8]
    parts = parts[:max_n]
    return [p[:220] for p in parts] or [t[:220]]


def make_exp(answer, approach, process, pitfalls, answer_text=None):
    return {
        "answer": clean_text(answer_text if answer_text is not None else answer),
        "approach": clean_text(approach),
        "process": clean_text(process),
        "pitfalls": clean_text(pitfalls) or "先圈画题干限定词，再对照选项或步骤逐条核验，避免只凭印象作答。",
    }


def question_base(**kw):
    q = OrderedDict()
    for k in ("id", "number", "section", "subject", "subSubject", "module", "type", "score", "stem", "options",
              "answer", "passageId", "explanation", "knowledgePoints", "difficulty", "errorType", "videoId", "paperId"):
        if k in kw and kw[k] is not None:
            q[k] = kw[k]
        elif k in ("options",):
            q[k] = []
    for k, v in kw.items():
        if k not in q:
            q[k] = v
    return q


# ------------------------------------------------------------------ 408
def build_408():
    raw = json.load(open(os.path.join(TMP, "cs408_extracted.json"), encoding="utf-8"))
    by_year = {}
    for q in raw:
        by_year.setdefault(q["year"], []).append(q)
    papers = []
    for year in sorted(by_year):
        qs = sorted(by_year[year], key=lambda x: x["number"])
        out_qs = []
        sec1_name, sec2_name = "一、单项选择题", "二、综合应用题"
        sec1_ids, sec2_ids = [], []
        dif_map = {1: "基础", 2: "中等", 3: "较难"}
        for q in qs:
            num = int(q["number"])
            sub = q.get("subject", "ds")
            module = SUB_SUBJECT_NAMES.get(sub, "408")
            topic = clean_text(q.get("topic")) or module
            stem = clean_text(q.get("question"))
            if q.get("code") and q["code"].get("text"):
                stem += "\n\n" + clean_text(q["code"]["text"])
            is_single = q.get("type") == "single"
            qid = f"408-{year}-{num:02d}"
            section = sec1_name if is_single else sec2_name
            if is_single:
                opts = [{"key": chr(65 + i), "text": clean_text(o)} for i, o in enumerate(q.get("options") or [])]
                ans = str(q.get("answer", "")).strip().upper()
                exp_text = clean_text(q.get("explanation"))
                first = first_sentence(exp_text, 170)
                rest = exp_text[len(first):].strip() if exp_text.startswith(first) else exp_text
                explanation = make_exp(ans, first, exp_text, rest or "对照解析逐项核对干扰项。")
                out_qs.append(question_base(
                    id=qid, number=num, section=section, subject="408", subSubject=sub, module=module,
                    type="single", score=int(q.get("score", 2)), stem=stem, options=opts, answer=ans,
                    explanation=explanation, knowledgePoints=[topic, module], difficulty=dif_map.get(q.get("difficulty"), "中等"),
                    errorType="概念混淆", videoId=video_for("408", sub, module, topic + " " + stem), paperId=f"paper-408-{year}",
                ))
                sec1_ids.append(qid)
            else:
                answer_text = clean_text(q.get("answerText"))
                exp_text = clean_text(q.get("explanation"))
                approach = first_sentence(exp_text, 170)
                pitfalls = "按小问分点作答，写清关键步骤、公式/结构、复杂度或结论；只写结果不写过程会丢步骤分。"
                explanation = make_exp(answer_text, approach, exp_text + "\n\n【参考答案】\n" + answer_text, pitfalls, answer_text=answer_text)
                out_qs.append(question_base(
                    id=qid, number=num, section=section, subject="408", subSubject=sub, module=module,
                    type="essay", score=int(q.get("score", 10)), stem=stem, answer=answer_text,
                    explanation=explanation, knowledgePoints=[topic, module], difficulty=dif_map.get(q.get("difficulty"), "中等"),
                    errorType="步骤不完整", videoId=video_for("408", sub, module, topic + " " + stem), paperId=f"paper-408-{year}",
                    scorePoints=essay_points(answer_text, 5),
                ))
                sec2_ids.append(qid)
        paper = OrderedDict(
            id=f"paper-408-{year}", year=year, subject="408", subjectName=SUBJECT_NAMES["408"],
            title=f"{year} 年全国统考 408 计算机学科专业基础真题",
            shortTitle=f"{year} · 408",
            durationMin=180, difficulty="中等", exam="22408",
            source="43aquarius/cs408 · 2009—2026 年 408 统考真题与逐题解析",
            tags=["408", "计算机学科专业基础", "历年真题", "2009—2026"],
            description=f"{year} 年 408 统考完整真题：单项选择题 40 题（80 分）+ 综合应用题 7 题（70 分），覆盖数据结构、组成原理、操作系统、计算机网络；图示题已文字化还原。",
            sections=[
                {"name": sec1_name, "type": "objective", "questionIds": sec1_ids},
                {"name": sec2_name, "type": "essay", "questionIds": sec2_ids},
            ],
            passages=[],
            questions=out_qs,
        )
        papers.append(paper)
    return papers


# ------------------------------------------------------------------ 数学二
def build_math():
    papers = []
    for f in sorted(glob.glob(os.path.join(TMP, "math302", "**", "data", "questions", "*.json"), recursive=True)):
        d = json.load(open(f, encoding="utf-8"))
        year = int(d["year"])
        raw = sorted(d["questions"], key=lambda x: x["number"])
        sec_obj, sec_essay = "一、选择题与填空题", "二、解答题"
        obj_ids, essay_ids, out_qs = [], [], []
        for q in raw:
            num = int(q["number"])
            typ_cn = q["type"]
            stem = clean_text(q.get("stem"))
            tags = [clean_text(t) for t in (q.get("tags") or []) if clean_text(t)]
            if any(re.search(r"行列式|矩阵|向量|线性方程组|特征值|特征向量|二次型|相似", t) for t in tags):
                sub, module = "linear", "线性代数"
            else:
                sub, module = "calculus", "高等数学"
            qid = f"math-{year}-{num:02d}"
            ans_raw = clean_text(q.get("answer"))
            ref = clean_text(q.get("refAnalysis"))
            m = re.split(r"【解答】", ref, maxsplit=1)
            if len(m) == 2:
                approx, process = m[0], m[1]
            else:
                approx, process = "", ref
            approx = re.sub(r"^【分析】\s*", "", approx).strip()
            wrong = q.get("wrongOptions") or []
            pit = "；".join(f"{w.get('letter')}. {re.sub(r'<[^>]+>', '', w.get('html', ''))}" for w in wrong)
            kp = tags[:3] or [module]
            if typ_cn == "选择题":
                opts = []
                ans_letter = str(q.get("answer", "")).strip().upper()
                for o in q.get("options") or []:
                    opts.append({"key": o["letter"], "text": clean_text(o.get("html"))})
                explanation = make_exp(ans_letter, approx or first_sentence(process, 160), process, pit or "先判断考点与适用条件，再计算并核对选项。", answer_text=ans_letter)
                out_qs.append(question_base(
                    id=qid, number=num, section=sec_obj, subject="math", subSubject=sub, module=module,
                    type="single", score=int(q.get("points", 5)), stem=stem, options=opts, answer=ans_letter,
                    explanation=explanation, knowledgePoints=kp, difficulty="基础" if int(q.get("points", 5)) <= 4 else "中等",
                    errorType="计算失误", videoId=video_for("math", sub, module, " ".join(tags) + " " + stem[:80]), paperId=f"paper-math-{year}",
                ))
                obj_ids.append(qid)
            elif typ_cn == "填空题":
                ans_display = ans_raw or "见解析"
                explanation = make_exp(ans_display, approx or first_sentence(process, 160), process, pit or "注意定义域、符号与等价变形条件，结果需化简。", answer_text=ans_display)
                out_qs.append(question_base(
                    id=qid, number=num, section=sec_obj, subject="math", subSubject=sub, module=module,
                    type="fill", score=int(q.get("points", 5)), stem=stem, answer=ans_display,
                    acceptedAnswers=[ans_raw, math_plain(ans_raw)] if ans_raw else ["见解析"],
                    explanation=explanation, knowledgePoints=kp, difficulty="中等",
                    errorType="计算失误", videoId=video_for("math", sub, module, " ".join(tags) + " " + stem[:80]), paperId=f"paper-math-{year}",
                ))
                obj_ids.append(qid)
            else:
                if ans_raw:
                    answer_text = ans_raw
                    pts = [f"{math_plain(ans_raw)}|{ans_raw}"] + essay_points(process, 4)
                else:
                    answer_text = "证明见解析"
                    pts = essay_points(process or ref, 5)
                explanation = make_exp(answer_text, approx or first_sentence(process, 160), process, pit or "写出关键定理的验证条件与完整推导，注意分类讨论和最终结论。", answer_text=answer_text)
                out_qs.append(question_base(
                    id=qid, number=num, section=sec_essay, subject="math", subSubject=sub, module=module,
                    type="essay", score=int(q.get("points", 10)), stem=stem, answer=answer_text,
                    explanation=explanation, knowledgePoints=kp, difficulty="中等" if int(q.get("points", 10)) <= 9 else "较难",
                    errorType="步骤不完整", videoId=video_for("math", sub, module, " ".join(tags) + " " + stem[:80]), paperId=f"paper-math-{year}",
                    scorePoints=pts[:5],
                ))
                essay_ids.append(qid)
        papers.append(OrderedDict(
            id=f"paper-math-{year}", year=year, subject="math", subjectName=SUBJECT_NAMES["math"],
            title=f"{year} 年全国硕士研究生招生考试 数学（二）真题",
            shortTitle=f"{year} · 数学二",
            durationMin=180, difficulty="中等", exam="22408",
            source="SolitaryJune/math302-zhenti · 2009—2026 年数学二真题与逐题解析",
            tags=["数学二", "高等数学", "线性代数", "历年真题", "2009—2026"],
            description=f"{year} 年数学二完整真题与逐题解析：选择题、填空题、解答题，满分 150 分，覆盖高等数学与线性代数全部考点。",
            sections=[
                {"name": sec_obj, "type": "objective", "questionIds": obj_ids},
                {"name": sec_essay, "type": "essay", "questionIds": essay_ids},
            ],
            passages=[],
            questions=out_qs,
        ))
    return papers


# ------------------------------------------------------------------ 政治
SUBJECT_TO_MODULE = {
    "马原": "马克思主义基本原理",
    "毛中特": "毛泽东思想和中国特色社会主义理论体系概论",
    "史纲": "中国近现代史纲要",
    "思法": "思想道德与法治",
    "思修": "思想道德与法治",
    "时政": "形势与政策",
    "新思想": "习近平新时代中国特色社会主义思想",
    "综合": "综合",
}


def build_politics():
    d = json.load(open(os.path.join(TMP, "politics", "kaoyan-politics-main", "dist", "questions.json"), encoding="utf-8"))
    raw = [x for x in d["questions"] if 2009 <= int(x["year"]) <= 2026]
    by_year = {}
    for x in raw:
        by_year.setdefault(int(x["year"]), []).append(x)
    type_score = {"single": 1, "multiple": 2, "analysis": 10}
    type_name = {"single": "一、单项选择题", "multiple": "二、多项选择题", "analysis": "三、材料分析题"}
    papers = []
    for year in sorted(by_year):
        qs = sorted(by_year[year], key=lambda x: x["number"])
        sec_names = {"single": type_name["single"], "multiple": type_name["multiple"], "analysis": type_name["analysis"]}
        sec_ids = {k: [] for k in sec_names}
        out_qs = []
        for x in qs:
            num = int(x["number"])
            typ = x.get("type")
            module = SUBJECT_TO_MODULE.get(x.get("subject", ""), x.get("subject") or "综合")
            sub = {"马原": "marxism", "史纲": "history", "思法": "ethics", "思修": "ethics",
                   "时政": "current", "新思想": "newthought", "毛中特": "mao", "综合": "marxism"}.get(x.get("subject", ""), "marxism")
            kp = [clean_text(x.get("knowledgePoint") or x.get("topic"))] + [clean_text(t) for t in (x.get("tags") or [])[:2]]
            kp = list(dict.fromkeys([k for k in kp if k]))
            stem = clean_text(x.get("stem"))
            qid = f"politics-{year}-{num:02d}"
            sec = sec_names[typ]
            base = dict(id=qid, number=num, section=sec, subject="politics", subSubject=sub, module=module,
                        knowledgePoints=kp or [module],
                        videoId=video_for("politics", sub, module, " ".join(kp) + " " + stem[:90]), paperId=f"paper-politics-{year}")
            if typ in ("single", "multiple"):
                opts = [{"key": k, "text": clean_text(v)} for k, v in (x.get("options") or {}).items()]
                ans_list = x.get("answer") or []
                if typ == "single":
                    ans = "".join(ans_list)[:1] if isinstance(ans_list, list) else str(ans_list)[:1]
                    qtype = "single"
                else:
                    ans = "".join(sorted(set("".join(ans_list) if isinstance(ans_list, list) else str(ans_list))))
                    qtype = "multi"
                exp_text = clean_text(x.get("explanation")) or clean_text(x.get("topic"))
                approach = f"考点：{x.get('knowledgePoint') or x.get('topic') or module}。{first_sentence(exp_text, 150)}"
                process = exp_text
                if x.get("sourceNote"):
                    process += "\n\n【来源说明】" + clean_text(x["sourceNote"])
                explanation = make_exp(ans, approach, process, "先判断题干关键词与限定范围，再逐项对照；多选题漏选、多选、错选均不得分。")
                out_qs.append(question_base(**base, type=qtype, score=type_score[typ], stem=stem, options=opts,
                                            answer=ans, explanation=explanation, difficulty="基础" if typ == "single" else "中等",
                                            errorType="概念混淆"))
                sec_ids[typ].append(qid)
            else:
                ref = clean_text(x.get("referenceAnswer"))
                topic = clean_text(x.get("knowledgePoint") or x.get("topic"))
                src_note = clean_text(x.get("sourceNote"))
                process = ref + (f"\n\n【来源说明】{src_note}" if src_note else "")
                explanation = make_exp(ref, f"本题为材料分析题，考查「{topic or module}」。先概括材料信息，再调用对应原理分点作答：原理表述 + 材料结合 + 结论。",
                                       process, "按小问分点、先原理后结合材料；只抄材料或只背原理都会失分，注意每问的分值与作答篇幅匹配。", answer_text=ref)
                out_qs.append(question_base(**base, type="essay", score=type_score[typ], stem=stem, answer=ref,
                                            explanation=explanation, difficulty="中等", errorType="要点遗漏",
                                            scorePoints=essay_points(ref, 5)))
                sec_ids[typ].append(qid)
        papers.append(OrderedDict(
            id=f"paper-politics-{year}", year=year, subject="politics", subjectName=SUBJECT_NAMES["politics"],
            title=f"{year} 年全国硕士研究生招生考试 思想政治理论真题",
            shortTitle=f"{year} · 政治",
            durationMin=180, difficulty="中等", exam="22408",
            source="Nishino0525Nanase/kaoyan-politics · 2009—2026 年考研政治真题（含参考答案）",
            tags=["政治", "马原", "毛中特", "史纲", "思法", "时政", "历年真题", "2009—2026"],
            description=f"{year} 年考研政治完整真题：单项选择题 16 题（16 分）、多项选择题 17 题（34 分）、材料分析题 5 题（50 分），满分 100 分。",
            sections=[
                {"name": sec_names["single"], "type": "objective", "questionIds": sec_ids["single"]},
                {"name": sec_names["multiple"], "type": "objective", "questionIds": sec_ids["multiple"]},
                {"name": sec_names["analysis"], "type": "essay", "questionIds": sec_ids["analysis"]},
            ],
            passages=[],
            questions=out_qs,
        ))
    return papers


# ------------------------------------------------------------------ 英语二
def build_english():
    wp = json.load(open(os.path.join(TMP, "english2", "ZY_English-main", "data", "writing_prompts.json"), encoding="utf-8"))
    # 写作范文与详细解析：2010—2025
    writing_liz = {}
    for f in sorted(glob.glob(os.path.join(TMP, "liziak", "**", "data", "*-2", "*.json"), recursive=True)):
        d = json.load(open(f, encoding="utf-8"))
        yr = int(d["year"])
        item = {}
        for sec in d.get("sections", []):
            if "Writing" in sec.get("title", ""):
                q = (sec.get("groups") or [{}])[0].get("questions", [{}])[0]
                part = "A" if "Part A" in sec.get("title", "") else "B"
                item[part] = q
        writing_liz[yr] = item

    papers = []
    for year in range(2010, 2027):
        f = os.path.join(TMP, "english2", "ZY_English-main", "data", f"{year}.json")
        d = json.load(open(f, encoding="utf-8"))
        sec_names = {
            "cloze": "Section I  Use of English（完形填空）",
            "reading": "Section II  Reading Comprehension — Part A（阅读理解）",
            "partb": "Section II  Reading Comprehension — Part B（新题型）",
            "translation": "Section III  Translation（英译汉）",
            "writing_a": "Section IV  Writing — Part A（小作文）",
            "writing_b": "Section IV  Writing — Part B（大作文）",
        }
        sec_ids = {k: [] for k in sec_names}
        passages = []
        out_qs = []

        # --- 完形填空
        uoe = d["use_of_english"]
        cloze_pid = f"eng-{year}-cloze"
        cloze_paras = []
        for p in uoe.get("paragraphs", []):
            cloze_paras.append({"en": clean_text(p.get("text")), "zh": clean_text(p.get("translation"))})
        passages.append({
            "id": cloze_pid, "title": f"{year} 英语二 · 完形填空",
            "source": f"{year} 年考研英语（二）真题 · Section I Use of English",
            "topic": "完形填空", "paragraphs": cloze_paras, "vocab": {},
        })
        for q in uoe.get("questions", []):
            num = int(q["qid"])
            opts = [{"key": k, "text": clean_text(v)} for k, v in (q.get("options") or {}).items()]
            ans = str(q.get("answer", "")).strip().upper()
            clue = clean_text(q.get("context_clue"))
            cat = clean_text(q.get("category")) or "语境词义辨析"
            cn_opts = q.get("options_cn") or {}
            pitfall = "；".join(f"{k}. {v}" for k, v in cn_opts.items())
            analysis = clean_text(q.get("analysis"))
            stem = f"第 {num} 空：根据上下文，选择最恰当的选项填入空白处。"
            exp = make_exp(ans, f"考点：{cat}。{clue}" if clue else f"考点：{cat}。", analysis or clue, pitfall or "结合上下文逻辑关系与固定搭配判断词义。")
            qid = f"english-{year}-{num:02d}"
            out_qs.append(question_base(
                id=qid, number=num, section=sec_names["cloze"], subject="english", subSubject="cloze", module="完形填空",
                type="single", score=0.5, stem=stem, options=opts, answer=ans, passageId=cloze_pid,
                explanation=exp, knowledgePoints=[cat], difficulty="中等", errorType="逻辑推理",
                videoId="v-eng-01", paperId=f"paper-english-{year}",
            ))
            sec_ids["cloze"].append(qid)

        # --- 阅读理解 Part A
        for ti, text in enumerate(d.get("texts", []), 1):
            pid = f"eng-{year}-text{ti}"
            title = clean_text(text.get("title")) or f"Text {ti}"
            paras, vocab = [], {}
            for p in text.get("paragraphs", []):
                paras.append({"en": clean_text(p.get("text")), "zh": clean_text(p.get("translation"))})
                for v in p.get("vocabulary") or []:
                    w = clean_text(v.get("word")).lower()
                    if w and w not in vocab:
                        vocab[w] = {"phonetic": "", "pos": clean_text(v.get("pos")), "meaning": clean_text(v.get("definition")), "example": ""}
            topic = re.sub(r"^Text\s*\d+\s*[:：]\s*", "", title)
            passages.append({
                "id": pid, "title": f"Text {ti}", "source": f"{year} 年考研英语（二）真题 · 阅读理解 Text {ti}",
                "topic": topic, "paragraphs": paras, "vocab": vocab,
            })
            for q in text.get("questions", []):
                num = int(q["qid"])
                opts = []
                correct_key = ""
                wrong_notes = []
                for o in q.get("options") or []:
                    opts.append({"key": o["key"], "text": clean_text(o.get("text"))})
                    if o.get("is_correct"):
                        correct_key = o["key"]
                    else:
                        an = o.get("analysis") or {}
                        wrong_notes.append(f"{o['key']}项：{o.get('trap_type', '干扰项')}；{clean_text(o.get('text_cn'))}。{clean_text(an.get('logic_check'))}")
                locate = clean_text(q.get("locate_sentence"))
                locate_cn = clean_text(q.get("locate_sentence_cn"))
                summary = clean_text(q.get("summary"))
                exp = make_exp(
                    correct_key,
                    f"题型：{q.get('type', '阅读理解')}。定位原文：" + (locate[:180] if locate else (q.get("stem_cn") or "")),
                    f"【定位句】{locate}\n【定位句译文】{locate_cn}\n【解析】{summary}",
                    "\n".join(wrong_notes[:3]) or "注意同义替换与偷换概念，回原文核对选项表述。",
                )
                exp["stemCn"] = clean_text(q.get("stem_cn"))
                qid = f"english-{year}-{num:02d}"
                out_qs.append(question_base(
                    id=qid, number=num, section=sec_names["reading"], subject="english", subSubject="reading", module="阅读理解",
                    type="single", score=2, stem=clean_text(q.get("stem")), options=opts, answer=correct_key, passageId=pid,
                    explanation=exp, knowledgePoints=[clean_text(q.get("type")) or "阅读理解", topic], difficulty="中等",
                    errorType="定位偏差" if q.get("type") != "主旨大意题" else "主旨把握偏差",
                    videoId="v-eng-01", paperId=f"paper-english-{year}",
                ))
                sec_ids["reading"].append(qid)

        # --- 新题型 Part B
        pb = d["part_b"]
        pb_pid = f"eng-{year}-partb"
        pb_title = clean_text(pb.get("article_title")) or clean_text(pb.get("title")) or "Part B"
        pb_paras = [{"en": clean_text(p.get("text")), "zh": clean_text(p.get("translation"))} for p in pb.get("paragraphs", [])]
        passages.append({
            "id": pb_pid, "title": "Part B 新题型", "source": f"{year} 年考研英语（二）真题 · 新题型（{pb.get('subtype', '')}）",
            "topic": pb_title, "paragraphs": pb_paras, "vocab": {},
        })
        pbopts = pb.get("options") or {}
        pbopts_cn = pb.get("options_cn") or {}
        pb_answers = pb.get("answers") or {}
        for item in pb.get("items") or []:
            qid_num = int(item["qid"])
            num = qid_num
            ans = str(pb_answers.get(str(qid_num)) or pb_answers.get(qid_num) or "").strip().upper()
            opts = [{"key": k, "text": clean_text(v)} for k, v in pbopts.items()]
            stem = f"为第 {qid_num} 空选择最合适的小标题：\n{clean_text(item.get('title'))}\n（{clean_text(item.get('title_cn'))}）"
            ans_text = f"{ans}. {clean_text(pbopts.get(ans))}（{clean_text(pbopts_cn.get(ans))}）"
            distractors = pb.get("distractors") or []
            pitfall = "两个多余选项：" + "、".join(f"{k}. {clean_text(pbopts.get(k))}" for k in distractors)
            da = pb.get("distractor_analysis") or {}
            if da:
                pitfall += "；" + "；".join(f"{k}：{clean_text(v)}" for k, v in list(da.items())[:2])
            qid = f"english-{year}-{num:02d}"
            out_qs.append(question_base(
                id=qid, number=num, section=sec_names["partb"], subject="english", subSubject="partb", module="新题型",
                type="single", score=2, stem=stem, options=opts, answer=ans, passageId=pb_pid,
                explanation=make_exp(ans_text, f"题型：{pb.get('subtype', '小标题匹配')}。先概括待匹配段落的核心含义，再与选项逐一比对关键词与同义替换。",
                                      f"【对应段落】{clean_text(item.get('title'))}\n【参考答案】{ans_text}\n【段落说明】{clean_text(item.get('title_cn'))}",
                                      pitfall or "先排除明显无关或范围过大的选项，再核对段落主题句。"),
                knowledgePoints=["新题型", clean_text(pb.get("subtype")) or "小标题匹配"], difficulty="中等",
                errorType="主旨把握偏差", videoId="v-eng-01", paperId=f"paper-english-{year}",
            ))
            sec_ids["partb"].append(qid)

        # --- 翻译
        tr = d["translation"]
        tr_num = int(tr.get("qid", 46))
        ref_trans = clean_text(tr.get("reference_translation")) or clean_text(tr.get("full_refined_translation")) or clean_text(tr.get("full_literal_translation"))
        source_text = clean_text(tr.get("source_text"))
        tr_opts = []
        stem = "Translate the following text into Chinese. Write your translation on the ANSWER SHEET. (15 points)\n\n" + source_text
        sents = tr.get("sentences") or []
        proc_lines = []
        for s in sents[:10]:
            en = clean_text(s.get("en"))
            cn = clean_text(s.get("cn") or s.get("refined_cn") or s.get("literal_cn"))
            if en and cn:
                proc_lines.append(f"· {en}\n  → {cn}")
        expl = make_exp(ref_trans,
                        "英译汉按句处理：先切分长句、找主干，再处理定语/状语与词义选择，最后按中文语序重组并检查术语一致性。",
                        "\n".join(proc_lines) + ("\n\n【参考译文】\n" + ref_trans if proc_lines else ""),
                        "避免逐词硬译和漏译；定语从句过长时可后置或分句，注意时态、逻辑连接与专有名词。",
                        answer_text=ref_trans)
        qid = f"english-{year}-{tr_num:02d}"
        out_qs.append(question_base(
            id=qid, number=tr_num, section=sec_names["translation"], subject="english", subSubject="translation", module="翻译",
            type="essay", score=15, stem=stem, answer=ref_trans, explanation=expl,
            knowledgePoints=["英译汉", "长难句拆分"], difficulty="中等", errorType="要点遗漏",
            videoId="v-eng-02", paperId=f"paper-english-{year}",
            scorePoints=essay_points(ref_trans, 5),
        ))
        sec_ids["translation"].append(qid)

        # --- 写作 Part A / Part B
        liz = writing_liz.get(year, {})
        for part, key, sec_key, num, score, prompt_key in [
            ("A", "for Part A", "writing_a", 47, 10, "e2_part_a"),
            ("B", "for Part B", "writing_b", 48, 15, "e2_part_b"),
        ]:
            zy = wp.get(prompt_key, {}).get(str(year), {})
            lq = liz.get(part, {})
            if lq.get("answer"):
                answer_text = clean_text(lq.get("answer"))
                explanation_md = clean_text(lq.get("explanation"))
                stem = clean_text(lq.get("stem"))
                process = explanation_md
                approach = first_sentence(re.sub(r"[#*`>|\-]", " ", explanation_md), 170) or "先审题确定文体、对象与要点，再按段落组织内容并检查语法与衔接。"
                pitfalls = ("小作文注意书信/邮件格式、称呼与落款，覆盖全部内容要点并在 100 词左右完成。"
                            if part == "A" else "大作文先准确描述图表数据与变化趋势，再分析原因并给出结论，三段式结构清晰，150 词以上。")
                pts = essay_points(answer_text, 4)
            else:
                # 2026 年写作暂无公开范文，保留原题要求与写作思路
                directions = clean_text(zy.get("directionsEn"))
                stem = directions
                if part == "A":
                    answer_text = f"参考写作要点：{clean_text(zy.get('pointsSummary'))}\n体裁：{clean_text(zy.get('form'))}；词数：{clean_text(zy.get('wordRequirement'))}。"
                    approach = "审题：回复 Jack 分享的在华家庭旅行视频，需覆盖“表达观看感受”与“希望进一步了解旅行见闻”两个要点。"
                    process = ("建议结构：\n1) 开头：Dear Jack, 感谢分享视频并表达喜爱；\n2) 主体：具体描述视频中让你印象深刻的画面及感受，表达对中国文化与家庭旅行的兴趣；\n3) 结尾：询问更多旅行见闻，表达期待见面/交流，署名 Li Ming。\n"
                               "常用表达：What a delightful video! / I was deeply impressed by... / I'd love to learn more about...")
                    pitfalls = "注意邮件格式、语气亲切自然，两个要点都要展开，约 100 词，不要写成议论文。"
                    pts = ["Dear Jack|email", "feelings|impressed|impression|enjoy", "learn more about|more details|travel", "Li Ming|Yours|Best wishes"]
                else:
                    answer_text = f"参考写作要点：{clean_text(zy.get('summary'))}\n图表类型：{clean_text(zy.get('chartType'))}；词数：{clean_text(zy.get('wordRequirement'))}。"
                    approach = "图表作文按“描述图表—分析原因/意义—总结评论”三段展开，准确转述数据并突出主要变化趋势。"
                    process = ("建议结构：\n1) 首段：概括图表主题（城市居民低碳出行与绿色消费），选取代表性数据描述上升趋势与结构差异；\n2) 主体：分析原因——生态文明理念、公共交通与共享单车完善、绿色消费品供给增加等；\n3) 结尾：总结意义并提出个人/社会层面的建议。\n"
                               "常用表达：As is illustrated in the chart... / A striking increase can be seen in... / This trend can be attributed to... / In conclusion...")
                    pitfalls = "图表数据要客观准确，避免只罗列数字；原因分析与主题呼应，注意时态与衔接词，150 词以上。"
                    pts = ["chart|figure|As is shown|As is illustrated", "increase|rise|grow|percentage|proportion", "reasons|because|due to|attribute", "In conclusion|In my view|Therefore"]
            qid = f"english-{year}-{num:02d}"
            expl = make_exp("参考范文见解析", approach, process + ("\n\n【参考范文】\n" + answer_text if part in ("A", "B") and year <= 2025 else ""), pitfalls, answer_text=answer_text)
            out_qs.append(question_base(
                id=qid, number=num, section=sec_names[sec_key], subject="english", subSubject="writing", module="写作",
                type="essay", score=score, stem=stem, answer=answer_text, explanation=expl,
                knowledgePoints=["小作文" if part == "A" else "大作文", clean_text(zy.get("form") or zy.get("chartType"))[:20] or "应用文/图表作文"],
                difficulty="中等", errorType="结构不完整", videoId="v-eng-03", paperId=f"paper-english-{year}",
                scorePoints=pts[:5],
            ))
            sec_ids[sec_key].append(qid)

        out_qs.sort(key=lambda x: x["number"])
        papers.append(OrderedDict(
            id=f"paper-english-{year}", year=year, subject="english", subjectName=SUBJECT_NAMES["english"],
            title=f"{year} 年全国硕士研究生招生考试 英语（二）真题",
            shortTitle=f"{year} · 英语二",
            durationMin=180, difficulty="中等", exam="22408",
            source="zhaoyang51/ZY_English（2010—2026 真题精读）+ LIziak112/structured-kaoyan-english（2010—2025 写作范文）",
            tags=["英语二", "阅读理解", "完形填空", "新题型", "翻译", "写作", "历年真题", "2010—2026"],
            description=f"{year} 年考研英语二完整真题：完形填空 20 题（10 分）、阅读理解 20 题（40 分）、新题型 5 题（10 分）、翻译 1 题（15 分）、写作 2 题（25 分），满分 100 分；阅读配原文、逐段译文与重点词汇。",
            sections=[
                {"name": sec_names["cloze"], "type": "objective", "questionIds": sec_ids["cloze"]},
                {"name": sec_names["reading"], "type": "objective", "questionIds": sec_ids["reading"]},
                {"name": sec_names["partb"], "type": "objective", "questionIds": sec_ids["partb"]},
                {"name": sec_names["translation"], "type": "essay", "questionIds": sec_ids["translation"]},
                {"name": sec_names["writing_a"], "type": "essay", "questionIds": sec_ids["writing_a"]},
                {"name": sec_names["writing_b"], "type": "essay", "questionIds": sec_ids["writing_b"]},
            ],
            passages=passages,
            questions=out_qs,
        ))
    return papers


def main():
    all_papers = build_408() + build_math() + build_politics() + build_english()
    all_papers.sort(key=lambda p: (-p["year"], {"politics": 0, "english": 1, "math": 2, "408": 3}[p["subject"]]))
    years = sorted({p["year"] for p in all_papers}, reverse=True)
    total_q = sum(len(p["questions"]) for p in all_papers)
    meta = OrderedDict(
        title="22408 历年真题全库（2009—2026）",
        updatedAt=TODAY,
        exam="22408",
        combination="101 思想政治理论 + 204 英语（二）+ 302 数学（二）+ 408 计算机学科专业基础",
        years=years,
        coverage={
            "politics": {"from": 2009, "to": 2026, "papers": len([p for p in all_papers if p["subject"] == "politics"])},
            "english": {"from": 2010, "to": 2026, "papers": len([p for p in all_papers if p["subject"] == "english"]), "note": "英语（二）自 2010 年开考，已收录全部 17 届"},
            "math": {"from": 2009, "to": 2026, "papers": len([p for p in all_papers if p["subject"] == "math"])},
            "408": {"from": 2009, "to": 2026, "papers": len([p for p in all_papers if p["subject"] == "408"]), "note": "408 统考自 2009 年首考，已收录全部 18 届"},
        },
        totals={"papers": len(all_papers), "questions": total_q},
        note="收录 2009—2026 年 22408 组合可获取的全部历年统考真题（英语二 2010 年开考，共 17 届）；408 图示题按公开整理版本文字化还原，政治分析题与英语写作为公开参考答案/范文，仅供学习参考。",
    )
    out = OrderedDict(meta=meta, papers=all_papers)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print("wrote", OUT, "papers", len(all_papers), "questions", total_q)
    for sub in ("politics", "english", "math", "408"):
        ps = [p for p in all_papers if p["subject"] == sub]
        print(sub, len(ps), "papers, years", min(p["year"] for p in ps), "-", max(p["year"] for p in ps),
              "questions", sum(len(p["questions"]) for p in ps))


if __name__ == "__main__":
    main()
