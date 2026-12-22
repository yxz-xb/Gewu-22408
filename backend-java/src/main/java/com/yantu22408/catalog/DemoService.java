package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.context.annotation.Lazy;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/** 演示账号与演示学习数据初始化（幂等，真实判分生成错题与报告）。 */
@Service
public class DemoService {

    private static final String[] NOTE_1_CONTENT = {
            "## 单链表核心操作\n\n### 1. 插入（先连后断）\n```c\ns->next = p->next;\np->next = s;\n```\n> 两句顺序不能反，否则会丢失 p 后面的整条链。\n\n### 2. 删除 p 的后继 q\n```c\nq = p->next;\np->next = q->next;\nfree(q);\n```\n\n### 3. 就地逆置（三指针）\n- `pre = NULL; cur = L->next;`\n- 循环中先用 `next` 保存后继，再令 `cur->next = pre`\n- 结束后 `L->next = pre`\n\n### 4. 快慢指针\n- 找中间结点：慢指针走一步，快指针走两步\n- 判断有环：快慢指针相遇则有环\n- 找倒数第 k 个：快指针先走 k 步，再同步走\n\n### 易错点\n- 平均移动次数：等概率插入为 n/2，删除为 (n-1)/2\n- 带头结点判空：`head->next == NULL`"
    };

    private static final String NOTE_2_CONTENT = "## 三种映射方式\n\n| 方式 | 主存块放置位置 | 地址划分 | 冲突 | 比较器 |\n| --- | --- | --- | --- | --- |\n| 直接映射 | 固定行：块号 mod 行数 | 标记 + 行号 + 块内地址 | 高 | 1 个 |\n| 全相联 | 任意行 | 标记 + 块内地址 | 低 | 全部行 |\n| k 路组相联 | 组号定位组，组内任意 | 标记 + 组号 + 块内地址 | 中 | k 个 |\n\n### 计算步骤\n1. 块内地址位 = log₂(块大小)\n2. 行数 = Cache 数据区 ÷ 块大小\n3. 组数 = 行数 ÷ 路数，组号位 = log₂(组数)\n4. 标记位 = 主存地址位 − 组号位 − 块内地址位\n\n### 例题\n32 位主存，32KB Cache，块 64B，4 路组相联：\n- 行数 = 512，组数 = 128 → 组号 7 位\n- 块内 6 位 → 标记 32 − 7 − 6 = **19 位**\n\n### 写策略\n- 写直达：同时写 Cache 与主存，不需要脏位\n- 写回：只写 Cache，被替换且脏位为 1 时写回主存，需要 1 位脏位";

    private static final String NOTE_3_CONTENT = "## 极限题固定流程\n\n**先定型 → 再化简 → 后选法**\n\n### 常用等价无穷小（x→0）\n- sin x ~ x\n- tan x ~ x\n- 1 − cos x ~ x²/2\n- ln(1+x) ~ x\n- e^x − 1 ~ x\n\n### 泰勒展开（加减法优先）\n- e^x = 1 + x + x²/2 + x³/6 + o(x³)\n- sin x = x − x³/6 + o(x³)\n- cos x = 1 − x²/2 + x⁴/24 + o(x⁴)\n\n### 1^∞ 型\nlim u^v = e^{lim v(u−1)}（u→1，v→∞）\n\n### 错题提醒\n- (tan x − sin x)/x³ = tan x(1−cos x)/x³ → 1/2\n- 加减项不能随意替换等价无穷小，首项抵消时改用泰勒\n- 非零因子先算出来，不要卷进洛必达";

    private static final String NOTE_4_CONTENT = "## 阅读做题流程\n1. 读题干，划定位词（人名、地名、数字、核心名词）\n2. 回原文定位到句，再扩展到句群\n3. 选项与原文逐词比对，正确答案多是**同义改写**\n\n## 主旨题\n- 首段转折句（but / however / yet）之后常是全文主旨\n- 各段首句串联，看是否围绕同一中心\n- 选项排除：过窄、过宽、偷换概念\n\n## 四类干扰项\n- **绝对化**：all, never, only, must\n- **反向干扰**：与原文相反，或因果颠倒\n- **无中生有**：原文未提或强加因果\n- **过度推断**：原文说“可能”，选项说“必然”\n\n> 看到与原文一模一样的句子要警惕；看到 never 等绝对词先打问号。";

    private static final String NOTE_5_CONTENT = "## 矛盾普遍性与特殊性\n\n- 普遍性 = 共性，特殊性 = 个性\n- **共性寓于个性之中**，并通过个性表现出来\n- 方法论：具体问题具体分析；一切从实际出发、实事求是\n\n### 分析题答题结构\n1. 原理：矛盾的普遍性与特殊性辩证统一\n2. 方法论：具体问题具体分析\n3. 结合材料：共同任务（普遍性）+ 各地差异（特殊性）\n4. 结论：因地制宜，反对一刀切\n\n### 易错点\n- ❌ 特殊性寓于普遍性之中\n- ✅ 普遍性寓于特殊性之中\n- 内因是事物发展的根据，外因是条件，外因通过内因起作用\n\n### 关联错题\n2026 政治分析题「因地制宜发展新质生产力」——已收录错题本。";

    private final RedisStore store;
    private final DbService db;
    private final PersistenceService persistence;
    private final CatalogService catalog;
    private final LearningService learning;
    private final AppProps props;
    private final AuthService auth;

    public DemoService(RedisStore store, DbService db, PersistenceService persistence, CatalogService catalog,
                       LearningService learning, AppProps props, @Lazy AuthService auth) {
        this.store = store;
        this.db = db;
        this.persistence = persistence;
        this.catalog = catalog;
        this.learning = learning;
        this.props = props;
        this.auth = auth;
    }

    public void ensurePlainUser(ObjectNode user) {
        if (!"admin".equals(JsonUtil.str(user, "role"))) return;
        user.put("role", "user");
        user.put("updatedAt", TimeUtil.nowIso());
        auth.saveUser(user);
    }

    public ObjectNode ensureDemo() {
        String demoUid = props.getDemoUid();
        String demoStudentId = props.getDemoStudentId();
        String demoEmail = props.getDemoEmail();
        String existingUid = store.get("student:" + demoStudentId);
        if (existingUid == null || existingUid.isEmpty()) existingUid = store.get("email:" + demoEmail);
        if (existingUid != null && !existingUid.isEmpty()) {
            ObjectNode user = store.getJson("user:" + existingUid);
            if (user != null) {
                ensurePlainUser(user);
                return user;
            }
        }
        ObjectNode dbUser = auth.findUserByStudentId(demoStudentId);
        if (dbUser != null) {
            ensurePlainUser(dbUser);
            return dbUser;
        }
        if (!props.isSeedDemo()) throw ApiException.forbidden("演示账号已被禁用（SEED_DEMO=false）");

        String uid = demoUid;
        ObjectNode user = auth.newUserDocument(uid, "林知远", demoStudentId, props.getDemoSchool(),
                props.getDemoPassword(), demoEmail, true);
        user.put("avatarColor", "#C9502C");
        user.put("bio", "目标华科计专。408 与数学二稳步推进，英语阅读每天不断，政治稳步积累。");
        user.put("targetMajor", "计算机技术（085404）");
        user.put("examYear", 2028);
        user.put("examDate", "2027-12-25");
        user.put("dailyGoalMinutes", 300);
        user.put("weeklyGoalQuestions", 120);

        // 目标院校：华中科技大学
        try {
            ObjectNode schools = catalog.listSchools("华中科技大学", null, null, null, null, null, "default");
            JsonNode items = schools.path("items");
            if (items.isArray() && items.size() > 0) {
                JsonNode s = items.get(0);
                user.put("targetSchoolId", JsonUtil.str(s, "id"));
                user.put("targetSchoolName", JsonUtil.str(s, "name"));
            }
        } catch (Exception ignored) {
            // ignore
        }

        store.setJson("user:" + uid, user);
        store.set("student:" + demoStudentId, uid);
        store.set("email:" + demoEmail, uid);
        auth.saveUser(user);

        LocalDateTime base = LocalDateTime.now();

        // ---------------- 路线进度 ----------------
        Map<String, Integer> doneCounts = Map.of(
                "ds", 7, "co", 4, "os", 3, "cn", 2, "math", 8, "english", 6, "politics", 4
        );
        JsonNode tracks = catalog.routes().path("tracks");
        for (JsonNode track : tracks) {
            List<ObjectNode> nodes = catalog.flattenTrackNodes(track);
            int cnt = doneCounts.getOrDefault(JsonUtil.str(track, "id"), 3);
            for (int idx = 0; idx < nodes.size() && idx < cnt; idx++) {
                LocalDateTime ts = base.minusDays(Math.max(0, 12 - idx / 2)).minusHours(3);
                store.hPut("u:" + uid + ":route_progress", JsonUtil.str(nodes.get(idx), "id"), TimeUtil.dtIso(ts));
            }
        }

        // ---------------- 视频进度 ----------------
        Object[][] videoDone = {
                {"v-ds-01", 100, 3, 3, 6},
                {"v-co-01", 67, 2, 3, 5},
                {"v-math-01", 100, 3, 3, 4},
                {"v-eng-01", 67, 2, 3, 3},
                {"v-pol-01", 100, 3, 3, 2},
        };
        for (Object[] row : videoDone) {
            String vid = (String) row[0];
            LocalDateTime ts = base.minusDays((Integer) row[4]).minusHours(2);
            ObjectNode vp = JsonUtil.obj();
            vp.put("videoId", vid);
            vp.put("completed", true);
            vp.put("quizScore", (Integer) row[1]);
            vp.put("correctCount", (Integer) row[2]);
            vp.put("totalCount", (Integer) row[3]);
            vp.put("completedAt", TimeUtil.dtIso(ts));
            vp.put("watchedAt", TimeUtil.dtIso(ts));
            store.hPutJson("u:" + uid + ":video_progress", vid, vp);
        }

        // ---------------- 笔记 ----------------
        Object[][] noteSpecs = {
                {"note_demo_1", "数据结构 · 单链表与双指针模板", "408",
                        new String[]{"数据结构", "单链表", "双指针", "算法模板"},
                        "video", "v-ds-01", "线性表与链表：头结点、插入删除与常考变形", NOTE_1_CONTENT[0], -6, -1},
                {"note_demo_2", "计组 · Cache 三种映射方式对比", "408",
                        new String[]{"计组", "Cache", "组相联", "地址划分"},
                        "video", "v-co-01", "Cache 映射方式、地址划分与命中率计算", NOTE_2_CONTENT, -5, -2},
                {"note_demo_3", "高数 · 极限计算：先定型，再选法", "math",
                        new String[]{"高数", "极限", "等价无穷小", "泰勒"},
                        "video", "v-math-01", "高数 · 极限计算七大方法：先定型，再选法", NOTE_3_CONTENT, -4, -2},
                {"note_demo_4", "英语二 · 阅读主旨题与干扰项特征", "english",
                        new String[]{"英语二", "阅读", "主旨题", "干扰项"},
                        "video", "v-eng-01", "英语二阅读 · 主旨题、段落逻辑与干扰项特征", NOTE_4_CONTENT, -3, -1},
                {"note_demo_5", "政治 · 马原易混概念：普遍性寓于特殊性之中", "politics",
                        new String[]{"政治", "马原", "矛盾观", "易混点"},
                        "paper", "paper-politics-2026", "2026 年思想政治理论真题精编", NOTE_5_CONTENT, -2, 0},
        };
        for (Object[] spec : noteSpecs) {
            String nid = (String) spec[0];
            LocalDateTime created = base.plusDays((Integer) spec[8]).plusHours(1);
            LocalDateTime updated = base.plusDays((Integer) spec[9]).plusHours(2);
            ObjectNode doc = JsonUtil.obj();
            doc.put("id", nid);
            doc.put("userId", uid);
            doc.put("title", (String) spec[1]);
            doc.put("subject", (String) spec[2]);
            ArrayNode tags = doc.putArray("tags");
            for (String t : (String[]) spec[3]) tags.add(t);
            doc.put("content", (String) spec[7]);
            ObjectNode src = doc.putObject("source");
            src.put("type", (String) spec[4]);
            src.put("id", (String) spec[5]);
            src.put("title", (String) spec[6]);
            doc.put("createdAt", TimeUtil.dtIso(created));
            doc.put("updatedAt", TimeUtil.dtIso(updated));
            store.hPutJson("u:" + uid + ":notes", nid, doc);
            persistence.persistDoc(uid, "note", nid, doc, JsonUtil.str(doc, "updatedAt"));
        }

        // ---------------- 生词本 ----------------
        Object[][] vocabSeed = {
                {"eng-2026-text1", "spring to mind", "熟悉", 3, 2},
                {"eng-2026-text1", "quaint", "生疏", 1, 0},
                {"eng-2026-text1", "commission", "生疏", 0, 0},
                {"eng-2026-text1", "instinctively", "熟悉", 2, 2},
                {"eng-2026-text2", "guidance", "掌握", 4, 3},
                {"eng-2026-text2", "engage with", "生疏", 1, 1},
                {"eng-2026-text2", "isolated", "熟悉", 2, 1},
                {"eng-2026-text2", "confidential", "生疏", 0, 0},
                {"eng-2026-text3", "launch", "掌握", 3, 2},
                {"eng-2026-text3", "sustainable", "熟悉", 2, 1},
                {"eng-2025-text1", "anchor", "生疏", 0, 0},
                {"eng-2025-text1", "ubiquity", "生疏", 1, 0},
        };
        Map<String, Map<String, JsonNode>> paperPassageCache = new java.util.HashMap<>();
        for (Object[] row : vocabSeed) {
            String passageId = (String) row[0];
            String word = (String) row[1];
            String status = (String) row[2];
            int reviewCount = (Integer) row[3];
            int daysAgo = (Integer) row[4];
            String[] parts = passageId.split("-");
            String paperId = (parts.length > 1 && "eng".equals(parts[0]))
                    ? "paper-english-" + parts[1]
                    : passageId.replace("passage-", "paper-").replace("paper-en-", "paper-english-");
            if (!paperPassageCache.containsKey(paperId)) {
                Map<String, JsonNode> passageMap = new java.util.HashMap<>();
                try {
                    ObjectNode full = catalog.paperFull(paperId);
                    for (JsonNode ps : full.path("passages")) {
                        passageMap.put(JsonUtil.str(ps, "id"), ps);
                    }
                } catch (Exception ignored) {
                    // ignore
                }
                paperPassageCache.put(paperId, passageMap);
            }
            JsonNode passage = paperPassageCache.get(paperId).get(passageId);
            if (passage == null) continue;
            JsonNode vocab = passage.path("vocab");
            JsonNode info = vocab.get(word);
            if (info == null || !info.isObject()) continue;
            ObjectNode mergedInfo = ((ObjectNode) info).deepCopy();
            mergedInfo.put("displayWord", word);
            ObjectNode source = JsonUtil.obj();
            source.put("type", "paper");
            source.put("id", paperId);
            source.put("title", "英语二真题精编 · " + JsonUtil.str(passage, "title"));
            source.put("passageId", passageId);
            ObjectNode doc = learning.addOrUpdateVocab(uid, word, mergedInfo, source);
            LocalDateTime ts = base.minusDays(daysAgo).minusHours(5);
            doc.put("status", status);
            doc.put("reviewCount", reviewCount);
            if (reviewCount > 0) doc.put("lastReviewedAt", TimeUtil.dtIso(ts));
            else doc.putNull("lastReviewedAt");
            doc.put("addedAt", TimeUtil.dtIso(ts));
            store.hPutJson("u:" + uid + ":vocab", word, doc);
            persistence.persistDoc(uid, "vocab", word, doc, TimeUtil.dtIso(ts));
        }

        // ---------------- 做题记录（真实判分） ----------------
        Map<String, String> videoTitles = catalog.videoTitles();
        Object[][] attemptSpecs = {
                // id, paperId, daysAgo, elapsed, answers
                {"att_demo_math_2025", "paper-math-2025", 4, 4260, answersMath2025()},
                {"att_demo_408_2026", "paper-408-2026", 2, 5460, answers4082026()},
                {"att_demo_english_2026", "paper-english-2026", 1, 4980, answersEnglish2026()},
        };
        for (Object[] spec : attemptSpecs) {
            String aid = (String) spec[0];
            String paperId = (String) spec[1];
            int daysAgo = (Integer) spec[2];
            int elapsed = (Integer) spec[3];
            ObjectNode answers = (ObjectNode) spec[4];
            ObjectNode paper;
            try {
                paper = catalog.paperFull(paperId);
            } catch (Exception e) {
                continue;
            }
            LocalDateTime submitted = base.minusDays(daysAgo).minusHours(3);
            LocalDateTime started = submitted.minusSeconds(elapsed);
            ObjectNode att = JsonUtil.obj();
            att.put("id", aid);
            att.put("userId", uid);
            att.put("paperId", JsonUtil.str(paper, "id"));
            att.put("paperTitle", JsonUtil.str(paper, "title"));
            att.put("subject", JsonUtil.str(paper, "subject"));
            att.put("subjectName", JsonUtil.str(paper, "subjectName"));
            att.put("mode", "paper");
            att.putNull("questionId");
            att.putNull("questionNumber");
            att.put("startedAt", TimeUtil.dtIso(started));
            att.put("submittedAt", TimeUtil.dtIso(submitted));
            att.put("durationSec", JsonUtil.intOf(paper, "durationMin", 180) * 60);
            att.put("elapsedSec", elapsed);
            att.put("status", "completed");
            att.set("answers", answers);
            att.putNull("result");
            ObjectNode result = learning.gradeAttempt(paper, att, answers, elapsed, videoTitles);
            att.set("result", result);
            store.setJson("attempt:" + aid, att);
            store.lPush("u:" + uid + ":attempts", aid);
            persistence.persistDoc(uid, "attempt", aid, att, JsonUtil.str(att, "submittedAt"));
            learning.applyResultEffects(uid, att, result, submitted.toLocalDate().toString(), false);
        }

        // ---------------- 每日活动 ----------------
        Object[][] activitySeed = {
                {0, 165, 18, 1, 2}, {1, 230, 26, 1, 1}, {2, 185, 22, 0, 0}, {3, 260, 30, 1, 0},
                {4, 150, 16, 0, 1}, {5, 205, 24, 1, 0}, {6, 95, 10, 0, 0},
        };
        for (Object[] row : activitySeed) {
            ObjectNode day = JsonUtil.obj();
            day.put("minutes", (Integer) row[1]);
            day.put("questions", (Integer) row[2]);
            day.put("videos", (Integer) row[3]);
            day.put("notes", (Integer) row[4]);
            store.hPutJson("u:" + uid + ":activity", TimeUtil.dateStr(-(Integer) row[0]), day);
        }

        // ---------------- 今日计划（基于演示数据生成） ----------------
        store.delete("u:" + uid + ":plan:" + TimeUtil.todayStr());

        // ---------------- AI 会话种子 ----------------
        try {
            List<ObjectNode> attempts = learning.listAttempts(uid, 30, true);
            ObjectNode agg = learning.aggregateAttempts(attempts);
            List<String> names = new ArrayList<>();
            for (JsonNode wp : agg.path("weakPoints")) {
                if (names.size() >= 3) break;
                names.add(JsonUtil.str(wp, "name"));
            }
            String focus = names.isEmpty() ? "真题精编与错题复盘" : String.join("、", names);
            String reply = "根据你最近三套真题的作答记录，当前需要优先补强的知识点是：" + focus
                    + "。建议按「回看对应精讲视频 → 重做错题本同类题 → 完成 5 道专项练习」的节奏推进，"
                    + "每天保持 1—2 小时限时训练，并在做完后对照解析整理方法卡。";
            String sid = "ai_demo_1";
            String created = TimeUtil.dtIso(base.minusHours(5));
            ObjectNode session = JsonUtil.obj();
            session.put("id", sid);
            session.put("title", "最近薄弱点诊断");
            session.put("createdAt", created);
            session.put("updatedAt", created);
            session.put("preview", reply.replace("\n", " ").substring(0, Math.min(80, reply.length())));
            store.hPutJson("u:" + uid + ":ai:sessions", sid, session);
            ObjectNode userMsg = JsonUtil.obj();
            userMsg.put("role", "user");
            userMsg.put("content", "分析我最近的薄弱点");
            userMsg.put("createdAt", created);
            ObjectNode assistantMsg = JsonUtil.obj();
            assistantMsg.put("role", "assistant");
            assistantMsg.put("content", reply);
            assistantMsg.put("createdAt", created);
            assistantMsg.put("mode", "local");
            assistantMsg.put("suggestions", JsonUtil.arr());
            store.rPush("u:" + uid + ":ai:messages:" + sid, JsonUtil.write(userMsg), JsonUtil.write(assistantMsg));
        } catch (Exception ignored) {
            // ignore
        }

        return user;
    }

    private static ObjectNode answersMath2025() {
        ObjectNode a = JsonUtil.obj();
        a.put("math-2025-01", "A");
        a.put("math-2025-02", "x^2+1");
        a.put("math-2025-03", "B");
        a.put("math-2025-04", "B");
        a.put("math-2025-05", "联立得交点为 x=0 与 x=2。面积 S = ∫₀²(2x−x²)dx = 4/3。绕 x 轴旋转，外半径 2x，内半径 x²，V = π∫₀²(2x−x²)²dx。");
        a.put("math-2025-06", "特征值为 1 和 3，对应特征向量分别为 (1,-1) 与 (1,1)。令 P 为特征向量组成的矩阵，则 A^10 = P·diag(1,3^10)·P^{-1}。");
        return a;
    }

    private static ObjectNode answers4082026() {
        ObjectNode a = JsonUtil.obj();
        a.put("408-2026-01", "A");
        a.put("408-2026-02", "C");
        a.put("408-2026-03", "B");
        a.put("408-2026-04", "B");
        a.put("408-2026-05", "C");
        a.put("408-2026-06", "B");
        a.put("408-2026-07", "可以用摩尔投票法：维护两个候选元素和对应计数，遍历数组，遇到相同元素计数加一，否则计数减一抵消；第一遍结束后对候选元素再验证出现次数是否超过 n/3。时间复杂度 O(n)，空间复杂度 O(1)。");
        a.put("408-2026-08", "Cache 共有 256 组，组号 8 位，标记 11 位。页内偏移 12 位，虚拟页号 20 位。LRU 置换的缺页次数为 7 次。");
        return a;
    }

    private static ObjectNode answersEnglish2026() {
        ObjectNode a = JsonUtil.obj();
        a.put("english-2026-01", "B");
        a.put("english-2026-02", "A");
        a.put("english-2026-03", "B");
        a.put("english-2026-04", "C");
        a.put("english-2026-05", "真正的进步取决于管理者以结果来评价员工，也取决于员工能否安心下线。");
        a.put("english-2026-06", "Dear Director,\n\nI am writing to suggest two improvements to our library. First, we should add more quiet study areas with power outlets, because many students have to compete for seats near sockets. Second, it would be helpful to set up small group discussion rooms that can be booked online, since group projects are becoming increasingly common. I would appreciate it if you could take my suggestions into consideration.\n\nYours sincerely,\nLi Ming");
        return a;
    }
}
