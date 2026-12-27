package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.NullNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.stereotype.Service;

import java.time.Duration;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

/** 个人学习业务：做题、错题本、笔记、生词本、学习路线、计划与仪表盘统计。 */
@Service
public class LearningService {

    private static final List<String> SUBJECT_ORDER = List.of("politics", "english", "math", "408");
    private static final List<String> WEEKDAYS = List.of("周一", "周二", "周三", "周四", "周五", "周六", "周日");
    public static final List<String> VOCAB_STATUSES = List.of("生疏", "熟悉", "掌握");
    private static final Map<String, Integer> DIFFICULTY_RANK = Map.ofEntries(
            Map.entry("基础", 0), Map.entry("简单", 0), Map.entry("容易", 0),
            Map.entry("中等", 1), Map.entry("适中", 1),
            Map.entry("较难", 2), Map.entry("困难", 2), Map.entry("难", 2)
    );
    private static final Map<String, String> WRONG_TYPE_NAMES = Map.of(
            "single", "单选题", "multi", "多选题", "fill", "填空题", "essay", "主观题"
    );

    private final RedisStore store;
    private final PersistenceService persistence;
    private final CatalogService catalog;
    private final AppProps props;
    private final DbService db;

    public LearningService(RedisStore store, PersistenceService persistence, CatalogService catalog,
                           AppProps props, DbService db) {
        this.store = store;
        this.persistence = persistence;
        this.catalog = catalog;
        this.props = props;
        this.db = db;
    }

    // ---------------------------------------------------------------- keys

    private static String kAttempts(String uid) { return "u:" + uid + ":attempts"; }
    private static String kAttempt(String aid) { return "attempt:" + aid; }
    private static String kWrongs(String uid) { return "u:" + uid + ":wrongs"; }
    private static String kNotes(String uid) { return "u:" + uid + ":notes"; }
    private static String kVocab(String uid) { return "u:" + uid + ":vocab"; }
    private static String kRouteProgress(String uid) { return "u:" + uid + ":route_progress"; }
    private static String kVideoProgress(String uid) { return "u:" + uid + ":video_progress"; }
    private static String kActivity(String uid) { return "u:" + uid + ":activity"; }
    private static String kPlan(String uid) { return "u:" + uid + ":plan:" + TimeUtil.todayStr(); }

    // ---------------------------------------------------------------- activity

    public void recordActivity(String uid, double minutes, int questions, int videos, int notes, String day) {
        String d = (day == null || day.isBlank()) ? TimeUtil.todayStr() : day;
        String key = kActivity(uid);
        ObjectNode current = store.hGetJson(key, d);
        if (current == null) {
            current = JsonUtil.obj();
            current.put("minutes", 0);
            current.put("questions", 0);
            current.put("videos", 0);
            current.put("notes", 0);
        }
        double curMin = JsonUtil.doubleOf(current, "minutes", 0);
        current.put("minutes", Math.round((curMin + minutes) * 10.0) / 10.0);
        current.put("questions", JsonUtil.intOf(current, "questions", 0) + questions);
        current.put("videos", JsonUtil.intOf(current, "videos", 0) + videos);
        current.put("notes", JsonUtil.intOf(current, "notes", 0) + notes);
        store.hPutJson(key, d, current);
    }

    // ---------------------------------------------------------------- attempts

    public ObjectNode attemptSummary(ObjectNode att) {
        ObjectNode res = JsonUtil.objOf(att, "result");
        ObjectNode out = JsonUtil.obj();
        out.put("id", JsonUtil.str(att, "id"));
        putNullableStr(out, "paperId", att.get("paperId"));
        putNullableStr(out, "paperTitle", att.get("paperTitle"));
        putNullableStr(out, "subject", att.get("subject"));
        putNullableStr(out, "subjectName", att.get("subjectName"));
        putNullableStr(out, "mode", att.get("mode"));
        putNullableStr(out, "questionId", att.get("questionId"));
        if (att.has("questionNumber") && !att.get("questionNumber").isNull()) out.put("questionNumber", att.get("questionNumber").asInt());
        else out.putNull("questionNumber");
        putNullableStr(out, "status", att.get("status"));
        putNullableStr(out, "startedAt", att.get("startedAt"));
        putNullableStr(out, "submittedAt", att.get("submittedAt"));
        out.put("elapsedSec", JsonUtil.intOf(att, "elapsedSec", 0));
        if (res != null) {
            putNullableNum(out, "score", res.get("score"));
            putNullableNum(out, "totalScore", res.get("totalScore"));
            putNullableNum(out, "accuracy", res.get("accuracy"));
            putNullableNum(out, "correctCount", res.get("correctCount"));
            putNullableNum(out, "totalCount", res.get("totalCount"));
            putNullableNum(out, "scoreRate", res.get("scoreRate"));
        } else {
            for (String f : List.of("score", "totalScore", "accuracy", "correctCount", "totalCount", "scoreRate")) out.putNull(f);
        }
        String scoreLevel = null;
        if ("paper".equals(JsonUtil.str(att, "mode")) && res != null) {
            ObjectNode report = JsonUtil.objOf(res, "report");
            if (report != null) scoreLevel = JsonUtil.str(report, "scoreLevel");
        }
        if (scoreLevel != null) out.put("scoreLevel", scoreLevel);
        else out.putNull("scoreLevel");
        return out;
    }

    private static void putNullableStr(ObjectNode out, String field, JsonNode v) {
        if (v == null || v.isNull()) out.putNull(field);
        else out.put(field, v.asText());
    }

    private static void putNullableNum(ObjectNode out, String field, JsonNode v) {
        if (v == null || v.isNull()) out.putNull(field);
        else if (v.isIntegralNumber()) out.put(field, v.asLong());
        else out.put(field, v.asDouble());
    }

    public List<ObjectNode> listAttempts(String uid, int limit, boolean completedOnly) {
        persistence.hydrateAttempts(uid);
        List<String> ids = store.lRange(kAttempts(uid), 0, limit * 2L - 1);
        List<ObjectNode> out = new ArrayList<>();
        for (String aid : ids) {
            ObjectNode att = store.getJson(kAttempt(aid));
            if (att == null) continue;
            if (completedOnly && !"completed".equals(JsonUtil.str(att, "status"))) continue;
            out.add(att);
            if (out.size() >= limit) break;
        }
        return out;
    }

    public ObjectNode getAttempt(String uid, String aid) {
        ObjectNode att = store.getJson(kAttempt(aid));
        if (att == null && props.mysqlActive()) {
            try {
                String raw = db.docGet(uid, "attempt", aid);
                if (raw != null) {
                    att = JsonUtil.parseObject(raw);
                    if (att != null) store.setJson(kAttempt(aid), att);
                }
            } catch (Exception ignored) {
                // ignore
            }
        }
        if (att == null || !uid.equals(JsonUtil.str(att, "userId"))) {
            throw ApiException.notFound("做题记录不存在");
        }
        return att;
    }

    private JsonNode paperQ(JsonNode paper, String qid) {
        JsonNode questions = paper.path("questions");
        if (questions.isArray()) {
            for (JsonNode q : questions) {
                if (qid != null && qid.equals(JsonUtil.str(q, "id"))) return q;
            }
        }
        throw ApiException.notFound("题目不存在");
    }

    public ObjectNode gradeAttempt(JsonNode paper, ObjectNode attempt, ObjectNode answers, int elapsedSec,
                                   Map<String, String> videoTitles) {
        String mode = JsonUtil.str(attempt, "mode");
        String singleQid = JsonUtil.str(attempt, "questionId");
        ArrayNode items = JsonUtil.arr();
        for (JsonNode q : paper.path("questions")) {
            String qid = JsonUtil.str(q, "id");
            if ("single".equals(mode) && !qid.equals(singleQid)) continue;
            JsonNode rawNode = answers == null ? null : answers.get(qid);
            Object raw = rawNode == null ? "" : rawNode;
            ObjectNode grade = Grader.gradeQuestion(q, raw);
            String userDisplay = Grader.formatUserAnswer(q, raw);
            String videoId = JsonUtil.str(q, "videoId");
            ObjectNode analysis = Grader.analyzeError(q, raw, grade, videoTitles.getOrDefault(videoId, ""));
            ObjectNode item = items.addObject();
            item.put("questionId", qid);
            if (q.has("number") && !q.get("number").isNull()) item.put("number", q.get("number").asInt());
            else item.putNull("number");
            putNullableStr(item, "section", q.get("section"));
            item.put("type", JsonUtil.str(q, "type"));
            item.put("stem", JsonUtil.str(q, "stem"));
            item.set("options", q.path("options").isArray() ? q.path("options").deepCopy() : JsonUtil.arr());
            putNullableStr(item, "passageId", q.get("passageId"));
            item.put("subSubject", JsonUtil.str(q, "subSubject"));
            String subSubject = JsonUtil.str(q, "subSubject");
            item.put("subSubjectName", CatalogService.SUB_SHORT.getOrDefault(subSubject, JsonUtil.str(q, "module")));
            item.put("module", JsonUtil.str(q, "module"));
            item.set("knowledgePoints", q.path("knowledgePoints").isArray() ? q.path("knowledgePoints").deepCopy() : JsonUtil.arr());
            item.put("difficulty", JsonUtil.str(q, "difficulty"));
            item.put("videoId", videoId);
            item.put("videoTitle", videoTitles.getOrDefault(videoId, ""));
            item.put("userAnswer", userDisplay);
            item.put("correctAnswer", Grader.rawText(q.get("answer")));
            item.put("isCorrect", JsonUtil.boolOf(grade, "isCorrect", false));
            item.put("scoreAwarded", JsonUtil.doubleOf(grade, "scoreAwarded", 0));
            item.put("maxScore", JsonUtil.doubleOf(grade, "maxScore", 0));
            item.put("coverage", JsonUtil.doubleOf(grade, "coverage", 0));
            item.set("matchedPoints", JsonUtil.arrOf(grade, "matchedPoints") == null ? JsonUtil.arr() : JsonUtil.arrOf(grade, "matchedPoints").deepCopy());
            item.set("missedPoints", JsonUtil.arrOf(grade, "missedPoints") == null ? JsonUtil.arr() : JsonUtil.arrOf(grade, "missedPoints").deepCopy());
            item.set("explanation", JsonUtil.objOf(q, "explanation") == null ? JsonUtil.obj() : JsonUtil.objOf(q, "explanation").deepCopy());
            item.put("errorType", JsonUtil.str(analysis, "errorType"));
            item.set("aiAnalysis", analysis);
        }

        int totalCount = items.size();
        int correctCount = 0;
        double totalScore = 0, score = 0;
        for (JsonNode i : items) {
            if (JsonUtil.boolOf(i, "isCorrect", false)) correctCount++;
            totalScore += JsonUtil.doubleOf(i, "maxScore", 0);
            score += JsonUtil.doubleOf(i, "scoreAwarded", 0);
        }
        totalScore = Math.round(totalScore * 10.0) / 10.0;
        score = Math.round(score * 10.0) / 10.0;
        ObjectNode result = JsonUtil.obj();
        result.put("mode", mode);
        result.put("score", score);
        result.put("totalScore", totalScore);
        result.put("correctCount", correctCount);
        result.put("totalCount", totalCount);
        result.put("accuracy", totalCount > 0 ? Math.round((double) correctCount / totalCount * 1000.0) / 1000.0 : 0.0);
        result.put("scoreRate", totalScore > 0 ? Math.round(score / totalScore * 1000.0) / 1000.0 : 0.0);
        result.put("durationSec", elapsedSec);
        result.set("items", items);
        if ("paper".equals(mode)) {
            List<ObjectNode> itemList = new ArrayList<>();
            for (JsonNode i : items) itemList.add((ObjectNode) i);
            result.set("report", Grader.buildPaperReport(paper, itemList, elapsedSec, videoTitles));
            result.putNull("microLesson");
        } else {
            result.putNull("report");
            result.set("microLesson", Grader.buildMicroLesson(paperQ(paper, singleQid)));
        }
        return result;
    }

    public void applyResultEffects(String uid, ObjectNode attempt, ObjectNode result, String activityDay, boolean addActivity) {
        String wrongKey = kWrongs(uid);
        String ts = JsonUtil.str(attempt, "submittedAt");
        if (ts.isEmpty()) ts = TimeUtil.nowIso();
        JsonNode items = result.path("items");
        if (items.isArray()) {
            for (JsonNode itemNode : items) {
                if (!(itemNode instanceof ObjectNode item)) continue;
                boolean isCorrect = JsonUtil.boolOf(item, "isCorrect", false);
                String qid = JsonUtil.str(item, "questionId");
                if (qid.isEmpty()) continue;
                ObjectNode prev = store.hGetJson(wrongKey, qid);
                if (!isCorrect) {
                    ObjectNode doc = prev != null ? prev : JsonUtil.obj();
                    doc.put("questionId", qid);
                    doc.put("paperId", JsonUtil.str(attempt, "paperId"));
                    doc.put("paperTitle", JsonUtil.str(attempt, "paperTitle"));
                    doc.put("subject", JsonUtil.str(attempt, "subject"));
                    doc.put("type", JsonUtil.str(item, "type"));
                    doc.put("difficulty", JsonUtil.str(item, "difficulty"));
                    doc.put("subSubject", JsonUtil.str(item, "subSubject"));
                    doc.put("subSubjectName", JsonUtil.str(item, "subSubjectName"));
                    doc.put("module", JsonUtil.str(item, "module"));
                    if (item.has("number") && !item.get("number").isNull()) doc.put("number", item.get("number").asInt());
                    doc.set("knowledgePoints", item.path("knowledgePoints").isArray() ? item.path("knowledgePoints").deepCopy() : JsonUtil.arr());
                    doc.put("stem", JsonUtil.str(item, "stem"));
                    doc.set("options", item.path("options").isArray() ? item.path("options").deepCopy() : JsonUtil.arr());
                    doc.put("userAnswer", JsonUtil.str(item, "userAnswer"));
                    doc.put("correctAnswer", JsonUtil.str(item, "correctAnswer"));
                    doc.set("explanation", item.path("explanation").isObject() ? item.path("explanation").deepCopy() : JsonUtil.obj());
                    doc.put("errorType", JsonUtil.str(item, "errorType"));
                    doc.put("occurrenceCount", JsonUtil.intOf(doc, "occurrenceCount", 0) + 1);
                    doc.put("practiceCount", JsonUtil.intOf(doc, "practiceCount", 0) + 1);
                    doc.put("correctStreak", 0);
                    doc.put("mastered", false);
                    String firstWrong = JsonUtil.str(doc, "firstWrongAt");
                    doc.put("firstWrongAt", firstWrong.isEmpty() ? ts : firstWrong);
                    doc.put("lastWrongAt", ts);
                    doc.put("lastPracticedAt", ts);
                    ReviewSchedule.apply(doc, false, ts);
                    if (!doc.has("note")) doc.put("note", "");
                    store.hPutJson(wrongKey, qid, doc);
                    persistence.persistDoc(uid, "wrong", qid, doc, ts);
                } else if (prev != null) {
                    prev.put("practiceCount", JsonUtil.intOf(prev, "practiceCount", 0) + 1);
                    prev.put("correctStreak", JsonUtil.intOf(prev, "correctStreak", 0) + 1);
                    prev.put("lastPracticedAt", ts);
                    prev.put("userAnswer", JsonUtil.str(item, "userAnswer"));
                    if (JsonUtil.intOf(prev, "correctStreak", 0) >= 2) prev.put("mastered", true);
                    ReviewSchedule.apply(prev, true, ts);
                    store.hPutJson(wrongKey, qid, prev);
                    persistence.persistDoc(uid, "wrong", qid, prev, ts);
                }
            }
        }
        if (addActivity) {
            double minutes = Math.round(JsonUtil.doubleOf(result, "durationSec", 0) / 60.0 * 10.0) / 10.0;
            recordActivity(uid, minutes, items.isArray() ? items.size() : 0, 0, 0, activityDay);
        }
    }

    // ---------------------------------------------------------------- wrong book

    private static int difficultyRank(String value) {
        return DIFFICULTY_RANK.getOrDefault(value == null ? "" : value.trim(), 1);
    }

    private ObjectNode normalizeWrong(ObjectNode raw) {
        ObjectNode out = JsonUtil.obj();
        String lastAt = JsonUtil.str(raw, "lastAt");
        out.put("questionId", JsonUtil.str(raw, "questionId"));
        out.put("paperId", JsonUtil.str(raw, "paperId"));
        out.put("paperTitle", JsonUtil.str(raw, "paperTitle"));
        out.put("subject", JsonUtil.str(raw, "subject"));
        out.put("type", JsonUtil.str(raw, "type"));
        out.put("difficulty", JsonUtil.str(raw, "difficulty"));
        out.put("subSubject", JsonUtil.str(raw, "subSubject"));
        out.put("subSubjectName", JsonUtil.str(raw, "subSubjectName"));
        out.put("module", JsonUtil.str(raw, "module"));
        out.set("knowledgePoints", raw.path("knowledgePoints").isArray() ? raw.path("knowledgePoints").deepCopy() : JsonUtil.arr());
        out.put("stem", JsonUtil.str(raw, "stem"));
        out.set("options", raw.path("options").isArray() ? raw.path("options").deepCopy() : JsonUtil.arr());
        out.put("userAnswer", JsonUtil.str(raw, "userAnswer"));
        out.put("correctAnswer", JsonUtil.str(raw, "correctAnswer"));
        out.set("explanation", raw.path("explanation").isObject() ? raw.path("explanation").deepCopy() : JsonUtil.obj());
        out.put("errorType", JsonUtil.str(raw, "errorType"));
        int occ = JsonUtil.intOf(raw, "occurrenceCount", 0);
        out.put("occurrenceCount", occ);
        out.put("practiceCount", raw.has("practiceCount") && !raw.get("practiceCount").isNull()
                ? JsonUtil.intOf(raw, "practiceCount", occ) : occ);
        out.put("correctStreak", JsonUtil.intOf(raw, "correctStreak", 0));
        out.put("mastered", JsonUtil.boolOf(raw, "mastered", false));
        String fw = JsonUtil.str(raw, "firstWrongAt");
        String lw = JsonUtil.str(raw, "lastWrongAt");
        String lp = JsonUtil.str(raw, "lastPracticedAt");
        out.put("firstWrongAt", fw.isEmpty() ? lastAt : fw);
        out.put("lastWrongAt", lw.isEmpty() ? lastAt : lw);
        out.put("lastPracticedAt", lp.isEmpty() ? lastAt : lp);
        out.put("note", JsonUtil.str(raw, "note"));
        out.put("reviewReps", JsonUtil.intOf(raw, "reviewReps", 0));
        out.put("reviewInterval", JsonUtil.intOf(raw, "reviewInterval", 0));
        String lastReviewed = JsonUtil.str(raw, "lastReviewedAt");
        out.put("lastReviewedAt", lastReviewed.isEmpty() ? out.path("lastPracticedAt").asText("") : lastReviewed);
        out.put("nextReviewAt", JsonUtil.str(raw, "nextReviewAt"));
        out.put("due", ReviewSchedule.isDue(out, TimeUtil.now()));
        return out;
    }

    public ObjectNode listWrongs(String uid, String subject, String q, String qtype, String difficulty,
                                 String mastered, String sort) {
        persistence.hydrateHash(uid, "wrong", kWrongs(uid));
        Map<String, ObjectNode> raw = store.hGetAllJson(kWrongs(uid));
        String source = "redis";
        List<ObjectNode> rows = new ArrayList<>();
        if (!raw.isEmpty()) {
            for (ObjectNode v : raw.values()) rows.add(normalizeWrong(v));
            if (subject != null && !subject.isEmpty()) {
                rows.removeIf(r -> !subject.equals(JsonUtil.str(r, "subject")));
            }
        } else {
            source = "mysql";
            if (props.mysqlActive()) {
                try {
                    for (String s : db.docsList(uid, "wrong", 0)) {
                        ObjectNode r = JsonUtil.parseObject(s);
                        if (r != null) rows.add(normalizeWrong(r));
                    }
                } catch (Exception ignored) {
                    // ignore
                }
            }
            if (subject != null && !subject.isEmpty()) {
                rows.removeIf(r -> !subject.equals(JsonUtil.str(r, "subject")));
            }
        }
        if (q != null && !q.trim().isEmpty()) {
            String kw = q.trim().toLowerCase();
            rows.removeIf(r -> {
                StringBuilder hay = new StringBuilder();
                hay.append(JsonUtil.str(r, "stem")).append(' ').append(JsonUtil.str(r, "paperTitle")).append(' ')
                        .append(JsonUtil.str(r, "module")).append(' ');
                for (JsonNode k : r.path("knowledgePoints")) hay.append(k.asText()).append(' ');
                hay.append(JsonUtil.str(r, "note"));
                return !hay.toString().toLowerCase().contains(kw);
            });
        }
        if (qtype != null && !qtype.isEmpty()) rows.removeIf(r -> !qtype.equals(JsonUtil.str(r, "type")));
        if (difficulty != null && !difficulty.isEmpty()) rows.removeIf(r -> !difficulty.equals(JsonUtil.str(r, "difficulty")));
        if (mastered != null) {
            if (List.of("true", "1", "yes").contains(mastered)) rows.removeIf(r -> !JsonUtil.boolOf(r, "mastered", false));
            else if (List.of("false", "0", "no").contains(mastered)) rows.removeIf(r -> JsonUtil.boolOf(r, "mastered", false));
        }
        String sortMode = sort == null ? "default" : sort;
        if ("recent".equals(sortMode)) {
            rows.sort((a, b) -> JsonUtil.str(b, "lastWrongAt").compareTo(JsonUtil.str(a, "lastWrongAt")));
        } else if ("due".equals(sortMode)) {
            rows.sort((a, b) -> {
                int da = JsonUtil.boolOf(a, "due", false) ? 0 : 1;
                int db = JsonUtil.boolOf(b, "due", false) ? 0 : 1;
                if (da != db) return Integer.compare(da, db);
                int byNext = JsonUtil.str(a, "nextReviewAt").compareTo(JsonUtil.str(b, "nextReviewAt"));
                if (byNext != 0) return byNext;
                return JsonUtil.str(a, "questionId").compareTo(JsonUtil.str(b, "questionId"));
            });
        } else if ("wrong".equals(sortMode)) {
            rows.sort(Comparator.comparingInt((ObjectNode r) -> -JsonUtil.intOf(r, "occurrenceCount", 0))
                    .thenComparingInt(r -> difficultyRank(JsonUtil.str(r, "difficulty"))));
        } else if ("practice".equals(sortMode)) {
            rows.sort(Comparator.comparingInt((ObjectNode r) -> -JsonUtil.intOf(r, "practiceCount", 0))
                    .thenComparingInt(r -> difficultyRank(JsonUtil.str(r, "difficulty"))));
        } else {
            rows.sort(Comparator.comparingInt((ObjectNode r) -> {
                        String s = JsonUtil.str(r, "subject");
                        int idx = SUBJECT_ORDER.indexOf(s);
                        return idx >= 0 ? idx : 9;
                    })
                    .thenComparingInt(r -> difficultyRank(JsonUtil.str(r, "difficulty")))
                    .thenComparingInt(r -> -JsonUtil.intOf(r, "occurrenceCount", 0))
                    .thenComparing(r -> JsonUtil.str(r, "questionId")));
        }

        ObjectNode stats = JsonUtil.obj();
        int masteredCount = 0, totalWrongTimes = 0, totalPractice = 0, dueCount = 0;
        Map<String, Integer> bySubject = new LinkedHashMap<>();
        for (String s : SUBJECT_ORDER) bySubject.put(s, 0);
        Map<String, Integer> byType = new LinkedHashMap<>();
        Map<String, Integer> byDifficulty = new LinkedHashMap<>();
        for (ObjectNode r : rows) {
            boolean m = JsonUtil.boolOf(r, "mastered", false);
            if (m) masteredCount++;
            if (JsonUtil.boolOf(r, "due", false)) dueCount++;
            totalWrongTimes += JsonUtil.intOf(r, "occurrenceCount", 0);
            totalPractice += JsonUtil.intOf(r, "practiceCount", 0);
            bySubject.merge(JsonUtil.str(r, "subject"), 1, Integer::sum);
            byType.merge(JsonUtil.str(r, "type"), 1, Integer::sum);
            String d = JsonUtil.str(r, "difficulty");
            byDifficulty.merge(d.isEmpty() ? "未标注" : d, 1, Integer::sum);
        }
        stats.put("total", rows.size());
        stats.put("mastered", masteredCount);
        stats.put("unmastered", rows.size() - masteredCount);
        stats.put("dueCount", dueCount);
        stats.put("totalWrongTimes", totalWrongTimes);
        stats.put("totalPractice", totalPractice);
        stats.set("bySubject", mapToObjInt(bySubject));
        stats.set("byType", mapToObjInt(byType));
        stats.set("byDifficulty", mapToObjInt(byDifficulty));

        ObjectNode out = JsonUtil.obj();
        ArrayNode items = out.putArray("items");
        for (ObjectNode r : rows) items.add(r);
        out.put("total", rows.size());
        out.set("stats", stats);
        out.set("typeNames", mapToObj(WRONG_TYPE_NAMES));
        out.put("sortedBy", sortMode);
        out.put("source", source);
        return out;
    }

    private static ObjectNode mapToObj(Map<String, String> m) {
        ObjectNode out = JsonUtil.obj();
        m.forEach(out::put);
        return out;
    }

    private static ObjectNode mapToObjInt(Map<String, Integer> m) {
        ObjectNode out = JsonUtil.obj();
        m.forEach(out::put);
        return out;
    }

    private static ObjectNode mapToObjNodes(Map<String, ObjectNode> m) {
        ObjectNode out = JsonUtil.obj();
        m.forEach(out::set);
        return out;
    }

    public ObjectNode getWrong(String uid, String questionId) {
        ObjectNode raw = store.hGetJson(kWrongs(uid), questionId);
        if (raw != null) return normalizeWrong(raw);
        persistence.hydrateHash(uid, "wrong", kWrongs(uid));
        raw = store.hGetJson(kWrongs(uid), questionId);
        if (raw != null) return normalizeWrong(raw);
        if (props.mysqlActive()) {
            try {
                String doc = db.docGet(uid, "wrong", questionId);
                ObjectNode r = JsonUtil.parseObject(doc);
                if (r != null) return normalizeWrong(r);
                for (String s : db.docsList(uid, "wrong", 0)) {
                    ObjectNode n = JsonUtil.parseObject(s);
                    if (n != null && questionId.equals(JsonUtil.str(n, "questionId"))) return normalizeWrong(n);
                }
            } catch (Exception ignored) {
                // ignore
            }
        }
        throw ApiException.notFound("错题不存在");
    }

    public ObjectNode patchWrong(String uid, String questionId, Boolean mastered, String note) {
        ObjectNode local = getWrong(uid, questionId);
        if (mastered != null) {
            local.put("mastered", mastered);
            local.put("correctStreak", mastered ? Math.max(JsonUtil.intOf(local, "correctStreak", 0), 2) : 0);
            if (!mastered) {
                local.put("reviewReps", 0);
                local.put("reviewInterval", 0);
                local.put("nextReviewAt", TimeUtil.nowIso());
            }
        }
        if (note != null) local.put("note", note.length() > 500 ? note.substring(0, 500) : note);
        store.hPutJson(kWrongs(uid), questionId, local);
        persistence.persistDoc(uid, "wrong", questionId, local, TimeUtil.nowIso());
        return normalizeWrong(local);
    }

    public void removeWrong(String uid, String questionId) {
        boolean existed = store.hExists(kWrongs(uid), questionId);
        if (!existed) {
            try {
                getWrong(uid, questionId);
                existed = true;
            } catch (ApiException e) {
                throw e;
            }
        }
        store.hDel(kWrongs(uid), questionId);
        persistence.deleteDoc(uid, "wrong", questionId);
    }

    public ObjectNode redoWrong(String uid, String questionId, JsonNode answer, Integer elapsedSec) {
        ObjectNode item = getWrong(uid, questionId);
        String qtype = JsonUtil.str(item, "type");
        if (qtype.isEmpty()) qtype = item.path("options").isArray() && item.path("options").size() > 0 ? "single" : "essay";
        ObjectNode question = JsonUtil.obj();
        question.put("id", questionId);
        question.put("type", qtype);
        question.put("stem", JsonUtil.str(item, "stem"));
        question.set("options", item.path("options").isArray() ? item.path("options").deepCopy() : JsonUtil.arr());
        question.put("answer", JsonUtil.str(item, "correctAnswer"));
        question.set("explanation", item.path("explanation").isObject() ? item.path("explanation").deepCopy() : JsonUtil.obj());
        question.set("knowledgePoints", item.path("knowledgePoints").isArray() ? item.path("knowledgePoints").deepCopy() : JsonUtil.arr());
        question.put("score", "single".equals(qtype) ? 2 : ("fill".equals(qtype) ? 4 : 10));
        Object rawAnswer = answer == null || answer.isNull() ? "" : answer;
        ObjectNode grade = Grader.gradeQuestion(question, rawAnswer);
        String userDisplay = Grader.formatUserAnswer(question, rawAnswer);
        ObjectNode analysis = Grader.analyzeError(question, rawAnswer, grade, null);
        String ts = TimeUtil.nowIso();
        ObjectNode effectItem = JsonUtil.obj();
        effectItem.put("questionId", questionId);
        effectItem.put("isCorrect", JsonUtil.boolOf(grade, "isCorrect", false));
        effectItem.put("type", qtype);
        String diff = JsonUtil.str(item, "difficulty");
        effectItem.put("difficulty", diff.isEmpty() ? "中等" : diff);
        effectItem.put("subSubject", JsonUtil.str(item, "subSubject"));
        effectItem.put("subSubjectName", JsonUtil.str(item, "subSubjectName"));
        effectItem.put("module", JsonUtil.str(item, "module"));
        effectItem.set("knowledgePoints", item.path("knowledgePoints").isArray() ? item.path("knowledgePoints").deepCopy() : JsonUtil.arr());
        effectItem.put("stem", JsonUtil.str(item, "stem"));
        effectItem.set("options", item.path("options").isArray() ? item.path("options").deepCopy() : JsonUtil.arr());
        effectItem.put("userAnswer", userDisplay);
        effectItem.put("correctAnswer", JsonUtil.str(item, "correctAnswer"));
        effectItem.set("explanation", item.path("explanation").isObject() ? item.path("explanation").deepCopy() : JsonUtil.obj());
        effectItem.put("errorType", JsonUtil.str(analysis, "errorType", "概念不清"));
        String subject = JsonUtil.str(item, "subject");
        ObjectNode fakeAttempt = JsonUtil.obj();
        String pid = JsonUtil.str(item, "paperId");
        fakeAttempt.put("paperId", pid.isEmpty() ? "wrong:" + questionId : pid);
        String ptitle = JsonUtil.str(item, "paperTitle");
        fakeAttempt.put("paperTitle", ptitle.isEmpty() ? "错题重做" : ptitle);
        fakeAttempt.put("subject", subject);
        fakeAttempt.put("subjectName", CatalogService.SUBJECT_NAMES.getOrDefault(subject, ""));
        fakeAttempt.put("submittedAt", ts);
        ObjectNode effectResult = JsonUtil.obj();
        ArrayNode effectItems = effectResult.putArray("items");
        effectItems.add(effectItem);
        applyResultEffects(uid, fakeAttempt, effectResult, null, false);
        ObjectNode updated = getWrong(uid, questionId);
        ObjectNode out = JsonUtil.obj();
        out.put("questionId", questionId);
        out.put("isCorrect", JsonUtil.boolOf(grade, "isCorrect", false));
        out.put("scoreAwarded", JsonUtil.doubleOf(grade, "scoreAwarded", 0));
        out.put("maxScore", JsonUtil.doubleOf(grade, "maxScore", 0));
        out.put("userAnswer", userDisplay);
        out.put("correctAnswer", JsonUtil.str(item, "correctAnswer"));
        out.set("explanation", item.path("explanation").isObject() ? item.path("explanation").deepCopy() : JsonUtil.obj());
        out.set("aiAnalysis", analysis);
        out.put("elapsedSec", elapsedSec == null ? 0 : elapsedSec);
        out.set("item", updated);
        return out;
    }

    // ---------------------------------------------------------------- notes

    public List<ObjectNode> listNotes(String uid, String subject, String q, String sourceType) {
        persistence.hydrateHash(uid, "note", kNotes(uid));
        Map<String, ObjectNode> raw = store.hGetAllJson(kNotes(uid));
        List<ObjectNode> notes = new ArrayList<>(raw.values());
        if (subject != null && !subject.isEmpty()) notes.removeIf(n -> !subject.equals(JsonUtil.str(n, "subject")));
        if (sourceType != null && !sourceType.isEmpty()) {
            notes.removeIf(n -> {
                ObjectNode src = JsonUtil.objOf(n, "source");
                return src == null || !sourceType.equals(JsonUtil.str(src, "type"));
            });
        }
        if (q != null && !q.trim().isEmpty()) {
            String kw = q.trim().toLowerCase();
            notes.removeIf(n -> {
                ObjectNode src = JsonUtil.objOf(n, "source");
                StringBuilder hay = new StringBuilder();
                hay.append(JsonUtil.str(n, "title")).append(' ').append(JsonUtil.str(n, "content")).append(' ');
                for (JsonNode t : n.path("tags")) hay.append(t.asText()).append(' ');
                if (src != null) hay.append(JsonUtil.str(src, "title"));
                return !hay.toString().toLowerCase().contains(kw);
            });
        }
        notes.sort((a, b) -> JsonUtil.str(b, "updatedAt").compareTo(JsonUtil.str(a, "updatedAt")));
        return notes;
    }

    public ObjectNode getNote(String uid, String noteId) {
        ObjectNode note = store.hGetJson(kNotes(uid), noteId);
        if (note == null) {
            persistence.hydrateHash(uid, "note", kNotes(uid));
            note = store.hGetJson(kNotes(uid), noteId);
        }
        if (note == null) throw ApiException.notFound("笔记不存在");
        return note;
    }

    private ArrayNode cleanTags(JsonNode tags) {
        ArrayNode out = JsonUtil.arr();
        if (tags != null && tags.isArray()) {
            for (JsonNode t : tags) {
                if (out.size() >= 8) break;
                String s = t == null || t.isNull() ? "" : t.asText().trim();
                if (!s.isEmpty()) out.add(s);
            }
        }
        return out;
    }

    public ObjectNode createNote(String uid, ObjectNode body) {
        String title = JsonUtil.str(body, "title").trim();
        if (title.isEmpty()) throw ApiException.badRequest("笔记标题不能为空");
        if (title.length() > 80) throw ApiException.badRequest("笔记标题不能超过 80 个字符");
        String subject = body.has("subject") && !body.get("subject").isNull() ? JsonUtil.str(body, "subject") : "408";
        if (!CatalogService.SUBJECT_NAMES.containsKey(subject)) throw ApiException.badRequest("学科参数不合法");
        String content = JsonUtil.str(body, "content").trim();
        String ts = TimeUtil.nowIso();
        ObjectNode doc = JsonUtil.obj();
        String id = TimeUtil.newId("note", 12);
        doc.put("id", id);
        doc.put("userId", uid);
        doc.put("title", title);
        doc.put("subject", subject);
        doc.put("content", content);
        doc.set("tags", cleanTags(body.get("tags")));
        if (body.has("source") && body.get("source").isObject()) doc.set("source", body.get("source").deepCopy());
        else doc.putNull("source");
        doc.put("createdAt", ts);
        doc.put("updatedAt", ts);
        store.hPutJson(kNotes(uid), id, doc);
        persistence.persistDoc(uid, "note", id, doc, ts);
        recordActivity(uid, 0, 0, 0, 1, null);
        return doc;
    }

    public ObjectNode updateNote(String uid, String noteId, ObjectNode body) {
        ObjectNode note = getNote(uid, noteId);
        if (body.has("title") && !body.get("title").isNull()) {
            String title = JsonUtil.str(body, "title").trim();
            if (title.isEmpty()) throw ApiException.badRequest("笔记标题不能为空");
            note.put("title", title.length() > 80 ? title.substring(0, 80) : title);
        }
        if (body.has("subject") && !body.get("subject").isNull()) {
            String subject = JsonUtil.str(body, "subject");
            if (!CatalogService.SUBJECT_NAMES.containsKey(subject)) throw ApiException.badRequest("学科参数不合法");
            note.put("subject", subject);
        }
        if (body.has("content") && !body.get("content").isNull()) {
            note.put("content", JsonUtil.str(body, "content").trim());
        }
        if (body.has("tags") && body.get("tags").isArray()) {
            note.set("tags", cleanTags(body.get("tags")));
        }
        if (body.has("source") && !body.get("source").isNull()) {
            note.set("source", body.get("source").deepCopy());
        }
        String ts = TimeUtil.nowIso();
        note.put("updatedAt", ts);
        store.hPutJson(kNotes(uid), noteId, note);
        persistence.persistDoc(uid, "note", noteId, note, ts);
        return note;
    }

    public void deleteNote(String uid, String noteId) {
        getNote(uid, noteId);
        store.hDel(kNotes(uid), noteId);
        persistence.deleteDoc(uid, "note", noteId);
    }

    // ---------------------------------------------------------------- vocab

    public ObjectNode vocabStats(Map<String, ObjectNode> vocab) {
        int sheng = 0, shu = 0, zhang = 0, due = 0;
        java.time.LocalDateTime now = TimeUtil.now();
        for (ObjectNode v : vocab.values()) {
            String st = JsonUtil.str(v, "status", "生疏");
            if ("生疏".equals(st)) sheng++;
            else if ("熟悉".equals(st)) shu++;
            else if ("掌握".equals(st)) zhang++;
            if (ReviewSchedule.isDue(v, now)) due++;
        }
        ObjectNode out = JsonUtil.obj();
        out.put("total", vocab.size());
        out.put("生疏", sheng);
        out.put("熟悉", shu);
        out.put("掌握", zhang);
        out.put("dueCount", due);
        return out;
    }

    public ObjectNode listVocab(String uid, String status, String q) {
        persistence.hydrateHash(uid, "vocab", kVocab(uid));
        Map<String, ObjectNode> raw = store.hGetAllJson(kVocab(uid));
        List<ObjectNode> items = new ArrayList<>(raw.values());
        if (status != null && !status.isEmpty()) items.removeIf(v -> !status.equals(JsonUtil.str(v, "status")));
        if (q != null && !q.trim().isEmpty()) {
            String kw = q.trim().toLowerCase();
            items.removeIf(v -> !JsonUtil.str(v, "word").toLowerCase().contains(kw)
                    && !JsonUtil.str(v, "meaning").toLowerCase().contains(kw));
        }
        java.time.LocalDateTime now = TimeUtil.now();
        for (ObjectNode v : items) v.put("due", ReviewSchedule.isDue(v, now));
        items.sort((a, b) -> JsonUtil.str(b, "addedAt").compareTo(JsonUtil.str(a, "addedAt")));
        ObjectNode out = JsonUtil.obj();
        ArrayNode arr = out.putArray("items");
        for (ObjectNode v : items) arr.add(v);
        out.set("stats", vocabStats(raw));
        return out;
    }

    public ObjectNode addOrUpdateVocab(String uid, String word, ObjectNode info, ObjectNode source) {
        String w = word == null ? "" : word.trim().toLowerCase();
        if (w.isEmpty()) throw ApiException.badRequest("单词不能为空");
        String key = kVocab(uid);
        ObjectNode existing = store.hGetJson(key, w);
        if (existing != null) {
            for (String f : List.of("phonetic", "pos", "meaning", "example", "common", "contextMeaning")) {
                String val = JsonUtil.str(info, f);
                if (!val.isEmpty()) existing.put(f, val);
            }
            ArrayNode cm = JsonUtil.arrOf(info, "commonMeanings");
            if (cm != null && cm.size() > 0) existing.set("commonMeanings", cm.deepCopy());
            if (source != null) {
                ArrayNode sources = JsonUtil.arrOf(existing, "sources");
                if (sources == null) {
                    sources = JsonUtil.arr();
                    existing.set("sources", sources);
                }
                boolean exists = false;
                for (JsonNode s : sources) {
                    if (s.equals(source)) {
                        exists = true;
                        break;
                    }
                }
                if (!exists) sources.add(source.deepCopy());
            }
            existing.put("lastSeenAt", TimeUtil.nowIso());
            store.hPutJson(key, w, existing);
            persistence.persistDoc(uid, "vocab", w, existing, TimeUtil.nowIso());
            return existing;
        }
        String ts = TimeUtil.nowIso();
        ObjectNode doc = JsonUtil.obj();
        doc.put("word", w);
        String display = JsonUtil.str(info, "displayWord");
        doc.put("displayWord", display.isEmpty() ? (word == null ? "" : word.trim()) : display);
        doc.put("phonetic", JsonUtil.str(info, "phonetic"));
        doc.put("pos", JsonUtil.str(info, "pos"));
        doc.put("meaning", JsonUtil.str(info, "meaning"));
        doc.put("example", JsonUtil.str(info, "example"));
        doc.put("common", JsonUtil.str(info, "common"));
        ArrayNode cm = JsonUtil.arrOf(info, "commonMeanings");
        doc.set("commonMeanings", cm != null ? cm.deepCopy() : JsonUtil.arr());
        doc.put("contextMeaning", JsonUtil.str(info, "contextMeaning"));
        doc.put("status", "生疏");
        doc.put("addedAt", ts);
        doc.put("lastSeenAt", ts);
        doc.put("reviewCount", 0);
        doc.putNull("lastReviewedAt");
        ReviewSchedule.init(doc, ts, true);
        ArrayNode sources = doc.putArray("sources");
        if (source != null) sources.add(source.deepCopy());
        store.hPutJson(key, w, doc);
        persistence.persistDoc(uid, "vocab", w, doc, ts);
        return doc;
    }

    public ObjectNode reviewVocab(String uid, String word, boolean known) {
        String key = kVocab(uid);
        String w = word == null ? "" : word.trim().toLowerCase();
        ObjectNode item = store.hGetJson(key, w);
        if (item == null) throw ApiException.notFound("生词不存在");
        String status = JsonUtil.str(item, "status", "生疏");
        if (known) {
            status = switch (status) {
                case "生疏" -> "熟悉";
                case "熟悉", "掌握" -> "掌握";
                default -> "熟悉";
            };
        } else {
            status = switch (status) {
                case "生疏" -> "生疏";
                case "熟悉" -> "生疏";
                case "掌握" -> "熟悉";
                default -> "生疏";
            };
        }
        item.put("status", status);
        item.put("reviewCount", JsonUtil.intOf(item, "reviewCount", 0) + 1);
        String ts = TimeUtil.nowIso();
        ReviewSchedule.apply(item, known, ts);
        store.hPutJson(key, w, item);
        persistence.persistDoc(uid, "vocab", w, item, ts);
        ObjectNode out = JsonUtil.obj();
        out.set("item", item);
        out.set("stats", vocabStats(store.hGetAllJson(key)));
        return out;
    }

    public ObjectNode patchVocab(String uid, String word, ObjectNode body) {
        String key = kVocab(uid);
        String w = word == null ? "" : word.trim().toLowerCase();
        ObjectNode item = store.hGetJson(key, w);
        if (item == null) throw ApiException.notFound("生词不存在");
        if (body.has("status") && !body.get("status").isNull()) {
            String status = JsonUtil.str(body, "status");
            if (!VOCAB_STATUSES.contains(status)) throw ApiException.badRequest("状态仅支持 生疏 / 熟悉 / 掌握");
            item.put("status", status);
            if ("生疏".equals(status)) {
                item.put("reviewReps", 0);
                item.put("reviewInterval", 0);
                item.put("nextReviewAt", TimeUtil.nowIso());
            }
        }
        for (String f : List.of("meaning", "phonetic", "example")) {
            if (body.has(f) && !body.get(f).isNull()) item.put(f, JsonUtil.str(body, f));
        }
        String ts = TimeUtil.nowIso();
        store.hPutJson(key, w, item);
        persistence.persistDoc(uid, "vocab", w, item, ts);
        ObjectNode out = JsonUtil.obj();
        out.set("item", item);
        out.set("stats", vocabStats(store.hGetAllJson(key)));
        return out;
    }

    public ObjectNode deleteVocab(String uid, String word) {
        String key = kVocab(uid);
        String w = word == null ? "" : word.trim().toLowerCase();
        if (!store.hExists(key, w)) {
            persistence.hydrateHash(uid, "vocab", key);
            if (!store.hExists(key, w)) throw ApiException.notFound("生词不存在");
        }
        store.hDel(key, w);
        persistence.deleteDoc(uid, "vocab", w);
        ObjectNode out = JsonUtil.obj();
        out.put("deleted", true);
        out.put("word", w);
        out.set("stats", vocabStats(store.hGetAllJson(key)));
        return out;
    }

    // ---------------------------------------------------------------- aggregates / dashboard

    private static class KpAgg {
        int total, correct, wrong;
        List<Integer> numbers = new ArrayList<>();
    }

    private static class ModuleAgg {
        int total, correct, wrong;
        List<Integer> numbers = new ArrayList<>();
        String subject = "";
    }

    public ObjectNode aggregateAttempts(List<ObjectNode> attempts) {
        Map<String, KpAgg> kpStats = new LinkedHashMap<>();
        Map<String, ModuleAgg> moduleStats = new LinkedHashMap<>();
        Map<String, Integer> errorCounter = new LinkedHashMap<>();
        List<ObjectNode> wrongItems = new ArrayList<>();
        for (ObjectNode att : attempts) {
            ObjectNode res = JsonUtil.objOf(att, "result");
            if (res == null) continue;
            JsonNode items = res.path("items");
            if (!items.isArray()) continue;
            for (JsonNode itemNode : items) {
                if (!(itemNode instanceof ObjectNode item)) continue;
                boolean ok = JsonUtil.boolOf(item, "isCorrect", false);
                String module = JsonUtil.str(item, "module");
                if (module.isEmpty()) module = JsonUtil.str(item, "subSubjectName");
                if (module.isEmpty()) module = "综合";
                ModuleAgg ms = moduleStats.computeIfAbsent(module, k -> new ModuleAgg());
                ms.total++;
                if (ms.subject.isEmpty()) ms.subject = JsonUtil.str(att, "subject");
                if (ok) ms.correct++;
                else {
                    ms.wrong++;
                    ms.numbers.add(JsonUtil.intOf(item, "number", 0));
                }
                List<String> kps = new ArrayList<>();
                JsonNode kpArr = item.path("knowledgePoints");
                if (kpArr.isArray() && kpArr.size() > 0) {
                    for (JsonNode k : kpArr) kps.add(k.asText());
                } else {
                    kps.add(module);
                }
                for (String kp : kps) {
                    KpAgg ks = kpStats.computeIfAbsent(kp, k -> new KpAgg());
                    ks.total++;
                    if (ok) ks.correct++;
                    else {
                        ks.wrong++;
                        ks.numbers.add(JsonUtil.intOf(item, "number", 0));
                    }
                }
                if (!ok) {
                    String et = JsonUtil.str(item, "errorType");
                    if (et.isEmpty()) et = "概念不清";
                    errorCounter.merge(et, 1, Integer::sum);
                    ObjectNode wi = JsonUtil.obj();
                    wi.put("attemptId", JsonUtil.str(att, "id"));
                    wi.put("paperId", JsonUtil.str(att, "paperId"));
                    wi.put("paperTitle", JsonUtil.str(att, "paperTitle"));
                    wi.put("subject", JsonUtil.str(att, "subject"));
                    wi.put("questionId", JsonUtil.str(item, "questionId"));
                    wi.put("number", JsonUtil.intOf(item, "number", 0));
                    wi.put("stem", JsonUtil.str(item, "stem"));
                    wi.put("userAnswer", JsonUtil.str(item, "userAnswer"));
                    wi.put("correctAnswer", JsonUtil.str(item, "correctAnswer"));
                    wi.put("errorType", et);
                    wi.set("knowledgePoints", item.path("knowledgePoints").isArray() ? item.path("knowledgePoints").deepCopy() : JsonUtil.arr());
                    ObjectNode exp = JsonUtil.objOf(item, "explanation");
                    ObjectNode ai = JsonUtil.objOf(item, "aiAnalysis");
                    wi.put("approach", exp == null ? "" : JsonUtil.str(exp, "approach"));
                    wi.put("pitfalls", exp == null ? "" : JsonUtil.str(exp, "pitfalls"));
                    wi.put("suggestion", ai == null ? "" : JsonUtil.str(ai, "suggestion"));
                    wrongItems.add(wi);
                }
            }
        }

        List<ObjectNode> weakPoints = new ArrayList<>();
        for (Map.Entry<String, KpAgg> e : kpStats.entrySet()) {
            KpAgg ks = e.getValue();
            if (ks.wrong > 0) {
                double acc = (double) ks.correct / ks.total;
                if (acc < 0.85) {
                    ObjectNode wp = JsonUtil.obj();
                    wp.put("name", e.getKey());
                    wp.put("accuracy", Math.round(acc * 1000.0) / 1000.0);
                    wp.put("wrongCount", ks.wrong);
                    wp.put("total", ks.total);
                    ArrayNode nums = wp.putArray("numbers");
                    for (int n : new TreeSet<>(ks.numbers)) nums.add(n);
                    weakPoints.add(wp);
                }
            }
        }
        weakPoints.sort(Comparator.comparingDouble((ObjectNode x) -> JsonUtil.doubleOf(x, "accuracy", 0))
                .thenComparingInt(x -> -JsonUtil.intOf(x, "wrongCount", 0)));

        List<ObjectNode> weakDirections = new ArrayList<>();
        for (Map.Entry<String, ModuleAgg> e : moduleStats.entrySet()) {
            ModuleAgg ms = e.getValue();
            double acc = ms.total > 0 ? (double) ms.correct / ms.total : 0.0;
            String level = acc >= 0.8 ? "稳固" : (acc >= 0.6 ? "待加强" : "薄弱");
            ObjectNode wd = JsonUtil.obj();
            wd.put("name", e.getKey());
            wd.put("accuracy", Math.round(acc * 1000.0) / 1000.0);
            wd.put("correct", ms.correct);
            wd.put("total", ms.total);
            ArrayNode nums = wd.putArray("wrongNumbers");
            for (int n : new TreeSet<>(ms.numbers)) nums.add(n);
            wd.put("level", level);
            wd.put("subject", ms.subject);
            weakDirections.add(wd);
        }
        weakDirections.sort(Comparator.comparingDouble((ObjectNode x) -> JsonUtil.doubleOf(x, "accuracy", 0)));

        List<Map.Entry<String, Integer>> errList = new ArrayList<>(errorCounter.entrySet());
        errList.sort((a, b) -> Integer.compare(b.getValue(), a.getValue()));
        ArrayNode errorTypes = JsonUtil.arr();
        for (Map.Entry<String, Integer> e : errList) {
            ObjectNode et = errorTypes.addObject();
            et.put("type", e.getKey());
            et.put("count", e.getValue());
        }

        ObjectNode out = JsonUtil.obj();
        ArrayNode wpArr = out.putArray("weakPoints");
        for (int i = 0; i < weakPoints.size() && i < 8; i++) wpArr.add(weakPoints.get(i));
        ArrayNode wdArr = out.putArray("weakDirections");
        for (int i = 0; i < weakDirections.size() && i < 8; i++) wdArr.add(weakDirections.get(i));
        out.set("errorTypes", errorTypes);
        ArrayNode wiArr = out.putArray("wrongItems");
        for (int i = 0; i < wrongItems.size() && i < 20; i++) wiArr.add(wrongItems.get(i));
        return out;
    }

    public int computeStreak(Map<String, ObjectNode> activity) {
        LocalDate today = LocalDate.now();
        LocalDate start = isActive(activity, today) ? today : today.minusDays(1);
        if (!isActive(activity, start)) return 0;
        int streak = 0;
        LocalDate cur = start;
        while (isActive(activity, cur)) {
            streak++;
            cur = cur.minusDays(1);
        }
        return streak;
    }

    private boolean isActive(Map<String, ObjectNode> activity, LocalDate day) {
        ObjectNode a = activity.get(day.toString());
        if (a == null) return false;
        return JsonUtil.doubleOf(a, "minutes", 0) > 0 || JsonUtil.doubleOf(a, "questions", 0) > 0;
    }

    public ArrayNode buildWeeklyActivity(Map<String, ObjectNode> activity) {
        LocalDate today = LocalDate.now();
        ArrayNode out = JsonUtil.arr();
        for (int offset = 6; offset >= 0; offset--) {
            LocalDate d = today.minusDays(offset);
            ObjectNode a = activity.get(d.toString());
            ObjectNode row = out.addObject();
            row.put("date", d.toString());
            row.put("label", offset == 0 ? "今天" : WEEKDAYS.get(d.getDayOfWeek().getValue() - 1));
            row.put("shortDate", d.getMonthValue() + "/" + d.getDayOfMonth());
            row.put("minutes", a == null ? 0 : JsonUtil.intOf(a, "minutes", 0));
            row.put("questions", a == null ? 0 : JsonUtil.intOf(a, "questions", 0));
            row.put("videos", a == null ? 0 : JsonUtil.intOf(a, "videos", 0));
        }
        return out;
    }

    public ArrayNode ensurePlan(String uid, ObjectNode user, JsonNode weakPoints, JsonNode weakDirections) {
        String key = kPlan(uid);
        String raw = store.get(key);
        if (raw != null) {
            JsonNode existing = JsonUtil.parse(raw);
            if (existing != null && existing.isArray() && existing.size() > 0) return (ArrayNode) existing;
        }
        JsonNode tracks = catalog.routes().path("tracks");
        List<ObjectNode> videos = catalog.videoSummaries();
        Set<String> routeProgress = store.hKeys(kRouteProgress(uid));
        Map<String, ObjectNode> videoProgress = store.hGetAllJson(kVideoProgress(uid));
        ArrayNode tasks = JsonUtil.arr();

        // 1) 学习路线：优先完成率最低路线中的下一个未完成节点
        JsonNode bestTrack = null;
        ObjectNode bestNode = null;
        double bestRatio = 2.0;
        for (JsonNode track : tracks) {
            List<ObjectNode> nodes = catalog.flattenTrackNodes(track);
            if (nodes.isEmpty()) continue;
            int done = 0;
            for (ObjectNode n : nodes) if (routeProgress.contains(JsonUtil.str(n, "id"))) done++;
            double ratio = (double) done / nodes.size();
            ObjectNode nextNode = null;
            for (ObjectNode n : nodes) {
                if (!routeProgress.contains(JsonUtil.str(n, "id"))) {
                    nextNode = n;
                    break;
                }
            }
            if (nextNode != null && ratio < bestRatio) {
                bestTrack = track;
                bestNode = nextNode;
                bestRatio = ratio;
            }
        }
        if (bestTrack != null && bestNode != null) {
            ObjectNode t = tasks.addObject();
            t.put("id", "plan-route");
            t.put("kind", "route");
            t.put("title", JsonUtil.str(bestNode, "title"));
            t.put("subtitle", JsonUtil.str(bestTrack, "shortName") + " · " + JsonUtil.str(bestNode, "stageName")
                    + " · " + JsonUtil.str(bestNode, "hours") + " 学时");
            t.put("subject", JsonUtil.str(bestTrack, "subject"));
            t.put("refId", JsonUtil.str(bestNode, "id"));
            t.put("routeId", JsonUtil.str(bestTrack, "id"));
            t.put("durationMin", 45);
            t.put("done", false);
        }

        // 2) 视频精讲：优先薄弱科目中尚未完成的视频
        List<String> weakSubjects = new ArrayList<>();
        if (weakDirections != null && weakDirections.isArray()) {
            for (JsonNode d : weakDirections) {
                String s = JsonUtil.str(d, "subject");
                if (!s.isEmpty()) weakSubjects.add(s);
            }
        }
        List<String> subjOrder = new ArrayList<>(weakSubjects);
        subjOrder.addAll(List.of("408", "math", "english", "politics"));
        Set<String> doneVideos = new TreeSet<>();
        videoProgress.forEach((vid, vp) -> {
            if (JsonUtil.boolOf(vp, "completed", false)) doneVideos.add(vid);
        });
        ObjectNode chosenVideo = null;
        for (String subj : subjOrder) {
            for (ObjectNode v : videos) {
                if (subj.equals(JsonUtil.str(v, "subject")) && !doneVideos.contains(JsonUtil.str(v, "id"))) {
                    chosenVideo = v;
                    break;
                }
            }
            if (chosenVideo != null) break;
        }
        if (chosenVideo != null) {
            ObjectNode t = tasks.addObject();
            t.put("id", "plan-video");
            t.put("kind", "video");
            t.put("title", JsonUtil.str(chosenVideo, "title"));
            t.put("subtitle", JsonUtil.str(chosenVideo, "instructor") + " · " + JsonUtil.str(chosenVideo, "durationLabel")
                    + " · 课后 " + JsonUtil.intOf(chosenVideo, "questionCount", 2) + " 题");
            t.put("subject", JsonUtil.str(chosenVideo, "subject"));
            t.put("refId", JsonUtil.str(chosenVideo, "id"));
            t.put("durationMin", Math.min(JsonUtil.intOf(chosenVideo, "durationMin", 25), 35));
            t.put("done", false);
        }

        // 3) 薄弱点专项
        JsonNode wp = (weakPoints != null && weakPoints.isArray() && weakPoints.size() > 0) ? weakPoints.get(0) : null;
        if (wp != null) {
            String wpName = JsonUtil.str(wp, "name");
            String wpSubject = "408";
            List<ObjectNode> attempts = listAttempts(uid, 10, true);
            outer:
            for (ObjectNode att : attempts) {
                ObjectNode res = JsonUtil.objOf(att, "result");
                if (res == null) continue;
                for (JsonNode item : res.path("items")) {
                    if (JsonUtil.boolOf(item, "isCorrect", false)) continue;
                    for (JsonNode kp : item.path("knowledgePoints")) {
                        if (wpName.equals(kp.asText())) {
                            String s = JsonUtil.str(att, "subject");
                            if (!s.isEmpty()) wpSubject = s;
                            break outer;
                        }
                    }
                }
            }
            ObjectNode t = tasks.addObject();
            t.put("id", "plan-practice");
            t.put("kind", "practice");
            t.put("title", wpName + " · 专项补强");
            t.put("subtitle", "回看对应精讲 + 5 道同类题 + 错题重做");
            t.put("subject", wpSubject);
            t.put("refId", wpName);
            t.put("durationMin", 30);
            t.put("done", false);
        } else {
            ObjectNode t = tasks.addObject();
            t.put("id", "plan-practice");
            t.put("kind", "practice");
            t.put("title", "真题精编 · 限时训练");
            t.put("subtitle", "任选一套真题精编，完成并查看 AI 报告");
            t.put("subject", "408");
            t.put("refId", "");
            t.put("durationMin", 45);
            t.put("done", false);
        }
        store.set(key, JsonUtil.write(tasks));
        return tasks;
    }

    private static ObjectNode sanitizeUser(ObjectNode user) {
        ObjectNode out = user.deepCopy();
        out.remove(List.of("passwordHash", "salt", "tokenVersion", "wechatOpenid"));
        return out;
    }

    public ObjectNode getDashboard(String uid, ObjectNode user) {
        JsonNode tracks = catalog.routes().path("tracks");
        List<ObjectNode> videos = catalog.videoSummaries();
        Set<String> routeProgress = store.hKeys(kRouteProgress(uid));
        Map<String, ObjectNode> videoProgress = store.hGetAllJson(kVideoProgress(uid));
        Map<String, ObjectNode> activity = store.hGetAllJson(kActivity(uid));
        Map<String, ObjectNode> notes = store.hGetAllJson(kNotes(uid));
        Map<String, ObjectNode> vocab = store.hGetAllJson(kVocab(uid));
        persistence.hydrateHash(uid, "wrong", kWrongs(uid));
        Map<String, ObjectNode> wrongDocs = store.hGetAllJson(kWrongs(uid));
        List<ObjectNode> attempts = listAttempts(uid, 60, false);
        List<ObjectNode> completed = new ArrayList<>();
        for (ObjectNode a : attempts) if ("completed".equals(JsonUtil.str(a, "status"))) completed.add(a);
        ObjectNode agg = aggregateAttempts(completed);

        int totalQ = 0, correctQ = 0;
        for (ObjectNode att : completed) {
            ObjectNode res = JsonUtil.objOf(att, "result");
            if (res == null) continue;
            for (JsonNode i : res.path("items")) {
                totalQ++;
                if (JsonUtil.boolOf(i, "isCorrect", false)) correctQ++;
            }
        }
        double accuracy = totalQ > 0 ? Math.round((double) correctQ / totalQ * 1000.0) / 1000.0 : 0.0;
        int completedPapers = 0;
        for (ObjectNode a : completed) if ("paper".equals(JsonUtil.str(a, "mode"))) completedPapers++;
        double totalMinutes = 0;
        int studyDays = 0;
        for (ObjectNode a : activity.values()) {
            totalMinutes += JsonUtil.doubleOf(a, "minutes", 0);
            if (JsonUtil.doubleOf(a, "minutes", 0) > 0 || JsonUtil.doubleOf(a, "questions", 0) > 0) studyDays++;
        }
        totalMinutes = Math.round(totalMinutes * 10.0) / 10.0;
        ArrayNode weekly = buildWeeklyActivity(activity);
        ObjectNode todayAct = activity.get(TimeUtil.todayStr());
        if (todayAct == null) {
            todayAct = JsonUtil.obj();
            todayAct.put("minutes", 0);
            todayAct.put("questions", 0);
            todayAct.put("videos", 0);
            todayAct.put("notes", 0);
        }
        int goalMinutes = JsonUtil.intOf(user, "dailyGoalMinutes", 300);
        if (goalMinutes <= 0) goalMinutes = 300;

        ArrayNode subjects = JsonUtil.arr();
        for (String sid : List.of("408", "math", "english", "politics")) {
            List<ObjectNode> subTracks = new ArrayList<>();
            for (JsonNode t : tracks) if (sid.equals(JsonUtil.str(t, "subject"))) subTracks.add((ObjectNode) t);
            int totalNodes = 0, doneNodes = 0;
            for (ObjectNode t : subTracks) {
                for (ObjectNode n : catalog.flattenTrackNodes(t)) {
                    totalNodes++;
                    if (routeProgress.contains(JsonUtil.str(n, "id"))) doneNodes++;
                }
            }
            int progress = totalNodes > 0 ? (int) Math.round((double) doneNodes / totalNodes * 100) : 0;
            List<JsonNode> subItems = new ArrayList<>();
            for (ObjectNode a : completed) {
                if (!sid.equals(JsonUtil.str(a, "subject"))) continue;
                ObjectNode res = JsonUtil.objOf(a, "result");
                if (res == null) continue;
                for (JsonNode i : res.path("items")) subItems.add(i);
            }
            int subCorrect = 0;
            Map<String, Integer> kpWrong = new LinkedHashMap<>();
            for (JsonNode i : subItems) {
                if (JsonUtil.boolOf(i, "isCorrect", false)) {
                    subCorrect++;
                } else {
                    for (JsonNode kp : i.path("knowledgePoints")) kpWrong.merge(kp.asText(), 1, Integer::sum);
                }
            }
            double subAcc = !subItems.isEmpty() ? Math.round((double) subCorrect / subItems.size() * 1000.0) / 1000.0 : 0.0;
            String weak = "";
            int bestCnt = -1;
            for (Map.Entry<String, Integer> e : kpWrong.entrySet()) {
                if (e.getValue() > bestCnt) {
                    bestCnt = e.getValue();
                    weak = e.getKey();
                }
            }
            ObjectNode s = subjects.addObject();
            s.put("id", sid);
            s.put("name", CatalogService.SUBJECT_NAMES.getOrDefault(sid, sid));
            s.put("progress", progress);
            s.put("accuracy", subAcc);
            s.put("questions", subItems.size());
            s.put("doneNodes", doneNodes);
            s.put("totalNodes", totalNodes);
            s.put("weakPoint", weak);
            s.put("hasData", !subItems.isEmpty());
        }

        JsonNode weakPoints = agg.path("weakPoints");
        JsonNode weakDirections = agg.path("weakDirections");
        ArrayNode plan = ensurePlan(uid, user, weakPoints, weakDirections);

        List<String> weakSubjectIds = new ArrayList<>();
        for (JsonNode d : weakDirections) {
            String s = JsonUtil.str(d, "subject");
            if (!s.isEmpty()) weakSubjectIds.add(s);
        }
        Set<String> completedVideoIds = new TreeSet<>();
        videoProgress.forEach((vid, vp) -> {
            if (JsonUtil.boolOf(vp, "completed", false)) completedVideoIds.add(vid);
        });
        List<String> recOrder = new ArrayList<>(weakSubjectIds);
        recOrder.addAll(List.of("408", "math", "english", "politics"));
        ArrayNode recommended = JsonUtil.arr();
        Set<String> recIds = new LinkedHashSet<>();
        outer:
        for (String subj : recOrder) {
            for (ObjectNode v : videos) {
                String vid = JsonUtil.str(v, "id");
                if (!subj.equals(JsonUtil.str(v, "subject")) || completedVideoIds.contains(vid) || recIds.contains(vid)) continue;
                recIds.add(vid);
                ObjectNode r = recommended.addObject();
                r.put("id", vid);
                r.put("title", JsonUtil.str(v, "title"));
                r.put("subject", JsonUtil.str(v, "subject"));
                r.put("subjectName", JsonUtil.str(v, "subjectName"));
                r.put("instructor", JsonUtil.str(v, "instructor"));
                r.put("durationLabel", JsonUtil.str(v, "durationLabel"));
                r.put("difficulty", JsonUtil.str(v, "difficulty"));
                r.put("rating", JsonUtil.doubleOf(v, "rating", 0));
                r.put("questionCount", JsonUtil.intOf(v, "questionCount", 0));
                r.put("reason", weakSubjectIds.contains(subj) ? "薄弱方向推荐" : "高频精讲");
                if (recommended.size() >= 3) break outer;
            }
        }

        String examDate = JsonUtil.str(user, "examDate");
        if (examDate.isEmpty()) examDate = "2027-12-25";
        long daysToExam = 0;
        try {
            daysToExam = Math.max(0, ChronoUnit.DAYS.between(LocalDate.now(), LocalDate.parse(examDate)));
        } catch (Exception ignored) {
            daysToExam = 0;
        }

        String aiTip;
        if (weakPoints.isArray() && weakPoints.size() > 0) {
            JsonNode top = weakPoints.get(0);
            aiTip = "最近「" + JsonUtil.str(top, "name") + "」出错较多（" + JsonUtil.intOf(top, "wrongCount", 0) + "/"
                    + JsonUtil.intOf(top, "total", 0) + "），今天优先回看对应精讲并重做错题。";
        } else if (totalQ == 0) {
            aiTip = "还没有做题记录。建议从一套 2026 真题精编开始，系统会自动生成错因分析与薄弱点报告。";
        } else {
            aiTip = "目前整体掌握良好，保持每日限时训练，并开始下一套真题。";
        }

        int weekMinutes = 0, weekQuestions = 0;
        for (JsonNode d : weekly) {
            weekMinutes += JsonUtil.intOf(d, "minutes", 0);
            weekQuestions += JsonUtil.intOf(d, "questions", 0);
        }
        int todayMinutes = JsonUtil.intOf(todayAct, "minutes", 0);

        ObjectNode out = JsonUtil.obj();
        out.set("user", sanitizeUser(user));
        out.put("daysToExam", daysToExam);
        ObjectNode stats = out.putObject("stats");
        stats.put("studyDays", studyDays);
        stats.put("totalMinutes", totalMinutes);
        stats.put("streak", computeStreak(activity));
        stats.put("questionsDone", totalQ);
        stats.put("accuracy", accuracy);
        stats.put("notesCount", notes.size());
        stats.put("vocabCount", vocab.size());
        java.time.LocalDateTime dueNow = TimeUtil.now();
        int wrongDue = 0, vocabDue = 0;
        for (ObjectNode w : wrongDocs.values()) if (ReviewSchedule.isDue(w, dueNow)) wrongDue++;
        for (ObjectNode v : vocab.values()) if (ReviewSchedule.isDue(v, dueNow)) vocabDue++;
        stats.put("wrongDue", wrongDue);
        stats.put("vocabDue", vocabDue);
        stats.put("dueReviews", wrongDue + vocabDue);
        stats.put("completedVideos", completedVideoIds.size());
        stats.put("completedPapers", completedPapers);
        stats.put("routeDone", routeProgress.size());
        
        stats.put("weekMinutes", weekMinutes);
        stats.put("weekQuestions", weekQuestions);
        stats.put("weeklyGoalQuestions", user.has("weeklyGoalQuestions") && JsonUtil.intOf(user, "weeklyGoalQuestions", 120) > 0
                ? JsonUtil.intOf(user, "weeklyGoalQuestions", 120) : 120);
        ObjectNode today = out.putObject("today");
        today.put("date", TimeUtil.todayStr());
        today.put("minutes", todayMinutes);
        today.put("questions", JsonUtil.intOf(todayAct, "questions", 0));
        today.put("videos", JsonUtil.intOf(todayAct, "videos", 0));
        today.put("notes", JsonUtil.intOf(todayAct, "notes", 0));
        today.put("goalMinutes", goalMinutes);
        today.put("percent", goalMinutes > 0 ? Math.min(100, (int) Math.round((double) todayMinutes / goalMinutes * 100)) : 0);
        out.set("plan", plan);
        out.set("weekly", weekly);
        out.set("subjects", subjects);
        ArrayNode recentAttempts = out.putArray("recentAttempts");
        for (int i = 0; i < completed.size() && i < 5; i++) recentAttempts.add(attemptSummary(completed.get(i)));
        out.set("recommendedVideos", recommended);
        ArrayNode wpOut = out.putArray("weakPoints");
        for (int i = 0; i < weakPoints.size() && i < 5; i++) wpOut.add(weakPoints.get(i));
        ArrayNode wdOut = out.putArray("weakDirections");
        for (int i = 0; i < weakDirections.size() && i < 5; i++) wdOut.add(weakDirections.get(i));
        out.put("aiTip", aiTip);
        return out;
    }

    public ObjectNode buildAiContext(String uid, ObjectNode user) {
        ObjectNode dashboard = getDashboard(uid, user);
        List<ObjectNode> attempts = listAttempts(uid, 30, true);
        ObjectNode agg = aggregateAttempts(attempts);
        Map<String, ObjectNode> vocab = store.hGetAllJson(kVocab(uid));
        ObjectNode wrongData = listWrongs(uid, null, null, null, null, null, "default");
        ObjectNode stats = JsonUtil.objOf(dashboard, "stats");
        double accuracy = stats == null ? 0 : JsonUtil.doubleOf(stats, "accuracy", 0);
        int done = stats == null ? 0 : JsonUtil.intOf(stats, "questionsDone", 0);
        String level;
        if (done < 5) level = "起步阶段：做题样本较少，建议先完成单科基础题与 1 套真题";
        else if (accuracy >= 0.85) level = "基础扎实：正确率 85% 以上，可提高难度与速度";
        else if (accuracy >= 0.7) level = "稳步提升：正确率 70%—85%，重点补强薄弱知识点";
        else if (accuracy >= 0.5) level = "基础建设中：正确率 50%—70%，需要回归精讲与错题";
        else level = "基础薄弱：正确率低于 50%，建议从概念与例题重新打底";
        ObjectNode out = JsonUtil.obj();
        ObjectNode u = out.putObject("user");
        u.put("name", JsonUtil.str(user, "name"));
        u.put("targetSchoolName", JsonUtil.str(user, "targetSchoolName"));
        u.put("targetMajor", JsonUtil.str(user, "targetMajor"));
        out.set("stats", stats == null ? JsonUtil.obj() : stats);
        out.set("subjects", dashboard.path("subjects").isArray() ? dashboard.path("subjects").deepCopy() : JsonUtil.arr());
        out.set("today", dashboard.path("today").isObject() ? dashboard.path("today").deepCopy() : JsonUtil.obj());
        out.set("weakPoints", agg.path("weakPoints").deepCopy());
        out.set("weakDirections", agg.path("weakDirections").deepCopy());
        out.set("errorTypes", agg.path("errorTypes").deepCopy());
        out.set("wrongItems", agg.path("wrongItems").deepCopy());
        out.set("wrongStats", wrongData.path("stats").isObject() ? wrongData.path("stats").deepCopy() : JsonUtil.obj());
        out.set("vocabStats", vocabStats(vocab));
        out.put("daysToExam", JsonUtil.intOf(dashboard, "daysToExam", 0));
        out.put("targetSchool", JsonUtil.str(user, "targetSchoolName"));
        out.putArray("schoolHits");
        out.put("level", level);
        return out;
    }

    public ObjectNode quickStats(String uid) {
        List<ObjectNode> attempts = listAttempts(uid, 80, true);
        int questionsDone = 0, correct = 0, completedPapers = 0;
        for (ObjectNode a : attempts) {
            if ("paper".equals(JsonUtil.str(a, "mode"))) completedPapers++;
            ObjectNode res = JsonUtil.objOf(a, "result");
            if (res == null) continue;
            for (JsonNode i : res.path("items")) {
                questionsDone++;
                if (JsonUtil.boolOf(i, "isCorrect", false)) correct++;
            }
        }
        ObjectNode out = JsonUtil.obj();
        out.put("questionsDone", questionsDone);
        out.put("accuracy", questionsDone > 0 ? Math.round((double) correct / questionsDone * 1000.0) / 1000.0 : 0.0);
        out.put("completedPapers", completedPapers);
        out.put("notesCount", store.hLen(kNotes(uid)));
        out.put("vocabCount", store.hLen(kVocab(uid)));
        return out;
    }

    public ObjectNode exportProfile(String uid, ObjectNode publicUser) {
        List<ObjectNode> attempts = listAttempts(uid, 200, false);
        List<ObjectNode> notes = listNotes(uid, null, null, null);
        ObjectNode vocab = listVocab(uid, null, null);
        ObjectNode out = JsonUtil.obj();
        out.put("exportedAt", TimeUtil.nowIso());
        out.set("user", publicUser);
        ArrayNode atts = out.putArray("attempts");
        for (ObjectNode a : attempts) atts.add(attemptSummary(a));
        ArrayNode noteArr = out.putArray("notes");
        for (ObjectNode n : notes) noteArr.add(n);
        out.set("vocab", vocab.path("items").deepCopy());
        ObjectNode rp = JsonUtil.obj();
        store.hGetAllRaw(kRouteProgress(uid)).forEach(rp::put);
        out.set("routeProgress", rp);
        out.set("videoProgress", mapToObjNodes(store.hGetAllJson(kVideoProgress(uid))));
        out.set("activity", mapToObjNodes(store.hGetAllJson(kActivity(uid))));
        out.set("wrongQuestions", mapToObjNodes(store.hGetAllJson(kWrongs(uid))));
        return out;
    }

    // ---------------------------------------------------------------- practice / video quiz / route / plan

    public ObjectNode startPractice(String uid, String paperId, String mode, String questionId) {
        if (!List.of("paper", "single").contains(mode)) throw ApiException.badRequest("mode 仅支持 paper 或 single");
        ObjectNode paper = catalog.paperFull(paperId);
        JsonNode question = null;
        if ("single".equals(mode)) {
            if (questionId == null || questionId.isBlank()) throw ApiException.badRequest("逐题练习需要提供 questionId");
            question = paperQ(paper, questionId);
        }
        List<String> recentIds = store.lRange(kAttempts(uid), 0, 9);
        String expectedQid = "single".equals(mode) ? questionId : "";
        for (String aid : recentIds) {
            ObjectNode att = store.getJson(kAttempt(aid));
            if (att == null || !"in_progress".equals(JsonUtil.str(att, "status"))) continue;
            if (!paperId.equals(JsonUtil.str(att, "paperId")) || !mode.equals(JsonUtil.str(att, "mode"))) continue;
            if (!expectedQid.equals(JsonUtil.str(att, "questionId"))) continue;
            LocalDateTime started = TimeUtil.parseIso(JsonUtil.str(att, "startedAt"));
            long limitSec = JsonUtil.intOf(att, "durationSec", 7200) + 300L;
            if (Duration.between(started, TimeUtil.now()).getSeconds() <= limitSec) {
                ObjectNode out = JsonUtil.obj();
                out.put("attemptId", aid);
                out.put("mode", mode);
                out.put("paperId", paperId);
                out.put("paperTitle", JsonUtil.str(att, "paperTitle"));
                putNullableStr(out, "questionId", att.get("questionId"));
                if (att.has("questionNumber") && !att.get("questionNumber").isNull()) out.put("questionNumber", att.get("questionNumber").asInt());
                else out.putNull("questionNumber");
                out.put("startedAt", JsonUtil.str(att, "startedAt"));
                if (att.has("durationSec") && !att.get("durationSec").isNull()) out.put("durationSec", att.get("durationSec").asInt());
                else out.putNull("durationSec");
                out.put("serverNow", TimeUtil.nowIso());
                out.put("resumed", true);
                return out;
            }
        }
        String aid = TimeUtil.newId("att", 12);
        LocalDateTime started = TimeUtil.now();
        Integer durationSec = "paper".equals(mode) ? JsonUtil.intOf(paper, "durationMin", 180) * 60 : null;
        ObjectNode att = JsonUtil.obj();
        att.put("id", aid);
        att.put("userId", uid);
        att.put("paperId", JsonUtil.str(paper, "id"));
        att.put("paperTitle", JsonUtil.str(paper, "title"));
        att.put("subject", JsonUtil.str(paper, "subject"));
        att.put("subjectName", JsonUtil.str(paper, "subjectName"));
        att.put("mode", mode);
        if ("single".equals(mode)) att.put("questionId", questionId);
        else att.putNull("questionId");
        if (question != null && question.has("number") && !question.get("number").isNull()) att.put("questionNumber", question.get("number").asInt());
        else att.putNull("questionNumber");
        String startedIso = TimeUtil.dtIso(started);
        att.put("startedAt", startedIso);
        att.putNull("submittedAt");
        if (durationSec != null) att.put("durationSec", durationSec);
        else att.putNull("durationSec");
        att.put("elapsedSec", 0);
        att.put("status", "in_progress");
        att.set("answers", JsonUtil.obj());
        att.putNull("result");
        store.setJson(kAttempt(aid), att);
        store.lPush(kAttempts(uid), aid);
        persistence.persistDoc(uid, "attempt", aid, att, startedIso);
        ObjectNode out = JsonUtil.obj();
        out.put("attemptId", aid);
        out.put("mode", mode);
        out.put("paperId", JsonUtil.str(paper, "id"));
        out.put("paperTitle", JsonUtil.str(paper, "title"));
        if ("single".equals(mode)) out.put("questionId", questionId);
        else out.putNull("questionId");
        if (question != null && question.has("number") && !question.get("number").isNull()) out.put("questionNumber", question.get("number").asInt());
        else out.putNull("questionNumber");
        out.put("startedAt", startedIso);
        if (durationSec != null) out.put("durationSec", durationSec);
        else out.putNull("durationSec");
        out.put("serverNow", TimeUtil.nowIso());
        out.put("resumed", false);
        return out;
    }

    public ObjectNode submitPractice(String uid, String attemptId, ObjectNode answers, Integer elapsedSec) {
        ObjectNode att = getAttempt(uid, attemptId);
        if ("completed".equals(JsonUtil.str(att, "status"))) {
            ObjectNode paper = catalog.paperFull(JsonUtil.str(att, "paperId"));
            ObjectNode out = JsonUtil.obj();
            out.set("attempt", attemptSummary(att));
            if (att.has("result") && att.get("result").isObject()) out.set("result", att.get("result").deepCopy());
            else out.putNull("result");
            out.set("passages", paper.path("passages").isArray() ? paper.path("passages").deepCopy() : JsonUtil.arr());
            out.put("resumed", true);
            return out;
        }
        ObjectNode paper = catalog.paperFull(JsonUtil.str(att, "paperId"));
        Map<String, String> videoTitles = catalog.videoTitles();
        LocalDateTime started = TimeUtil.parseIso(JsonUtil.str(att, "startedAt"));
        double serverElapsed = Math.max(0.0, Duration.between(started, TimeUtil.now()).toMillis() / 1000.0);
        double clientElapsed = elapsedSec != null ? elapsedSec.doubleValue() : serverElapsed;
        int elapsed = (int) Math.max(0, Math.min(clientElapsed, serverElapsed + 15));
        if (att.has("durationSec") && !att.get("durationSec").isNull() && att.get("durationSec").asInt() > 0) {
            elapsed = Math.min(elapsed, att.get("durationSec").asInt() + 60);
        }
        ObjectNode result = gradeAttempt(paper, att, answers, elapsed, videoTitles);
        att.set("answers", answers == null ? JsonUtil.obj() : answers);
        att.set("result", result);
        att.put("status", "completed");
        String submittedAt = TimeUtil.nowIso();
        att.put("submittedAt", submittedAt);
        att.put("elapsedSec", elapsed);
        store.setJson(kAttempt(attemptId), att);
        persistence.persistDoc(uid, "attempt", attemptId, att, submittedAt);
        applyResultEffects(uid, att, result, null, true);
        ObjectNode out = JsonUtil.obj();
        out.set("attempt", attemptSummary(att));
        out.set("result", result);
        out.set("passages", paper.path("passages").isArray() ? paper.path("passages").deepCopy() : JsonUtil.arr());
        out.put("resumed", false);
        return out;
    }

    public ObjectNode listPracticeAttempts(String uid, String subject, int limit) {
        int lim = Math.max(1, Math.min(limit, 100));
        List<ObjectNode> attempts = listAttempts(uid, lim, false);
        ArrayNode items = JsonUtil.arr();
        for (ObjectNode a : attempts) {
            if (subject != null && !subject.isEmpty() && !subject.equals(JsonUtil.str(a, "subject"))) continue;
            ObjectNode s = attemptSummary(a);
            if ("single".equals(JsonUtil.str(a, "mode"))) {
                ObjectNode res = JsonUtil.objOf(a, "result");
                JsonNode ritems = res == null ? null : res.path("items");
                if (ritems != null && ritems.isArray() && ritems.size() > 0) s.put("isCorrect", JsonUtil.boolOf(ritems.get(0), "isCorrect", false));
                else s.putNull("isCorrect");
            }
            items.add(s);
        }
        ObjectNode out = JsonUtil.obj();
        out.set("items", items);
        out.put("total", items.size());
        return out;
    }

    public ObjectNode attemptDetail(String uid, String attemptId) {
        ObjectNode att = getAttempt(uid, attemptId);
        ArrayNode passages = JsonUtil.arr();
        ObjectNode paperMeta = JsonUtil.obj();
        paperMeta.put("id", JsonUtil.str(att, "paperId"));
        paperMeta.put("title", JsonUtil.str(att, "paperTitle"));
        paperMeta.put("subject", JsonUtil.str(att, "subject"));
        paperMeta.put("subjectName", JsonUtil.str(att, "subjectName"));
        if ("completed".equals(JsonUtil.str(att, "status"))) {
            try {
                ObjectNode paper = catalog.paperFull(JsonUtil.str(att, "paperId"));
                if (paper.path("passages").isArray()) passages = paper.path("passages").deepCopy();
                if (paper.has("year")) paperMeta.put("year", paper.get("year").asInt());
                paperMeta.put("difficulty", JsonUtil.str(paper, "difficulty"));
            } catch (ApiException ignored) {
                // ignore
            }
        }
        ObjectNode out = JsonUtil.obj();
        out.set("attempt", attemptSummary(att));
        if (att.has("result") && att.get("result").isObject()) out.set("result", att.get("result").deepCopy());
        else out.putNull("result");
        out.set("passages", passages);
        out.set("paper", paperMeta);
        out.put("startedAt", JsonUtil.str(att, "startedAt"));
        out.put("submittedAt", JsonUtil.str(att, "submittedAt"));
        return out;
    }

    public ObjectNode submitVideoQuiz(String uid, String videoId, ObjectNode answers, Integer minutesInput) {
        ObjectNode video = catalog.videoFullOrCourse(videoId);
        ArrayNode results = JsonUtil.arr();
        int correctCount = 0;
        ArrayNode effectItems = JsonUtil.arr();
        JsonNode quiz = video.path("quiz");
        if (quiz.isArray()) {
            for (JsonNode q : quiz) {
                String qid = JsonUtil.str(q, "id");
                JsonNode rawNode = answers == null ? null : answers.get(qid);
                Object raw = rawNode == null ? "" : rawNode;
                ObjectNode grade = Grader.gradeQuestion(q, raw);
                ObjectNode analysis = Grader.analyzeError(q, raw, grade, null);
                if (JsonUtil.boolOf(grade, "isCorrect", false)) correctCount++;
                String userDisplay = Grader.formatUserAnswer(q, raw);
                ObjectNode r = results.addObject();
                r.put("id", qid);
                r.put("stem", JsonUtil.str(q, "stem"));
                r.set("options", q.path("options").isArray() ? q.path("options").deepCopy() : JsonUtil.arr());
                r.put("userAnswer", userDisplay);
                r.put("correctAnswer", Grader.rawText(q.get("answer")));
                r.put("isCorrect", JsonUtil.boolOf(grade, "isCorrect", false));
                r.put("coverage", JsonUtil.doubleOf(grade, "coverage", 0));
                r.set("explanation", q.path("explanation").isObject() ? q.path("explanation").deepCopy() : JsonUtil.obj());
                r.set("aiAnalysis", analysis);
                ObjectNode ei = effectItems.addObject();
                ei.put("questionId", qid);
                ei.put("isCorrect", JsonUtil.boolOf(grade, "isCorrect", false));
                String qtype = JsonUtil.str(q, "type");
                ei.put("type", qtype.isEmpty() ? "single" : qtype);
                String qdiff = JsonUtil.str(q, "difficulty");
                ei.put("difficulty", qdiff.isEmpty() ? "基础" : qdiff);
                ei.put("subSubject", JsonUtil.str(video, "subSubject"));
                ei.put("subSubjectName", JsonUtil.str(video, "subSubjectName"));
                ei.put("module", JsonUtil.str(video, "subSubjectName"));
                ArrayNode kp = JsonUtil.arrOf(q, "knowledgePoints");
                if (kp != null && kp.size() > 0) ei.set("knowledgePoints", kp.deepCopy());
                else {
                    ArrayNode fallback = JsonUtil.arr();
                    JsonNode tags = video.path("tags");
                    if (tags.isArray()) {
                        for (int i = 0; i < tags.size() && i < 2; i++) fallback.add(tags.get(i).asText());
                    }
                    ei.set("knowledgePoints", fallback);
                }
                ei.put("stem", JsonUtil.str(q, "stem"));
                ei.set("options", q.path("options").isArray() ? q.path("options").deepCopy() : JsonUtil.arr());
                ei.put("userAnswer", userDisplay);
                ei.put("correctAnswer", Grader.rawText(q.get("answer")));
                ei.set("explanation", q.path("explanation").isObject() ? q.path("explanation").deepCopy() : JsonUtil.obj());
                ei.put("errorType", JsonUtil.str(analysis, "errorType", "概念不清"));
            }
        }
        if (effectItems.size() > 0) {
            ObjectNode attempt = JsonUtil.obj();
            attempt.put("paperId", "video:" + videoId);
            attempt.put("paperTitle", JsonUtil.str(video, "title", "视频精讲") + " · 课后练习");
            attempt.put("subject", JsonUtil.str(video, "subject"));
            attempt.put("subjectName", JsonUtil.str(video, "subjectName"));
            attempt.put("submittedAt", TimeUtil.nowIso());
            ObjectNode effectResult = JsonUtil.obj();
            effectResult.set("items", effectItems);
            applyResultEffects(uid, attempt, effectResult, null, false);
        }
        int total = quiz.isArray() && quiz.size() > 0 ? quiz.size() : 1;
        int score = (int) Math.round((double) correctCount / total * 100);
        String key = kVideoProgress(uid);
        ObjectNode prev = store.hGetJson(key, videoId);
        if (prev == null) prev = JsonUtil.obj();
        boolean wasCompleted = JsonUtil.boolOf(prev, "completed", false);
        String nowIso = TimeUtil.nowIso();
        ObjectNode doc = JsonUtil.obj();
        doc.put("videoId", videoId);
        doc.put("title", JsonUtil.str(video, "title"));
        doc.put("subject", JsonUtil.str(video, "subject"));
        doc.put("completed", true);
        doc.put("quizScore", score);
        doc.put("correctCount", correctCount);
        doc.put("totalCount", total);
        String completedAt = JsonUtil.str(prev, "completedAt");
        doc.put("completedAt", completedAt.isEmpty() ? nowIso : completedAt);
        doc.put("watchedAt", nowIso);
        store.hPutJson(key, videoId, doc);
        double minutes = minutesInput != null ? minutesInput : (wasCompleted ? 5 : 15);
        minutes = TimeUtil.clamp(minutes, 1, 120);
        recordActivity(uid, minutes, 0, wasCompleted ? 0 : 1, 0, null);
        ObjectNode out = JsonUtil.obj();
        out.put("videoId", videoId);
        out.put("score", score);
        out.put("correctCount", correctCount);
        out.put("totalCount", total);
        out.set("results", results);
        out.set("progress", doc);
        out.put("message", correctCount == total ? "全部答对，太棒了！" : "已完成课后练习，错题建议回看对应精讲片段。");
        return out;
    }

    public ObjectNode toggleRouteNode(String uid, String nodeId, boolean done) {
        JsonNode tracks = catalog.routes().path("tracks");
        JsonNode foundTrack = null;
        ObjectNode foundNode = null;
        for (JsonNode track : tracks) {
            for (ObjectNode node : catalog.flattenTrackNodes(track)) {
                if (nodeId.equals(JsonUtil.str(node, "id"))) {
                    foundTrack = track;
                    foundNode = node;
                    break;
                }
            }
            if (foundNode != null) break;
        }
        if (foundNode == null) throw ApiException.notFound("学习路线节点不存在");
        String key = kRouteProgress(uid);
        boolean existed = store.hExists(key, nodeId);
        if (done) {
            store.hPut(key, nodeId, TimeUtil.nowIso());
            if (!existed) {
                int hours = Math.max(1, JsonUtil.intOf(foundNode, "hours", 1));
                recordActivity(uid, Math.min(30, hours * 10), 0, 0, 0, null);
            }
        } else {
            store.hDel(key, nodeId);
        }
        Set<String> progress = store.hKeys(key);
        List<ObjectNode> nodes = catalog.flattenTrackNodes(foundTrack);
        ArrayNode doneIds = JsonUtil.arr();
        for (ObjectNode n : nodes) {
            if (progress.contains(JsonUtil.str(n, "id"))) doneIds.add(JsonUtil.str(n, "id"));
        }
        ObjectNode out = JsonUtil.obj();
        out.put("nodeId", nodeId);
        out.put("done", done);
        out.put("trackId", JsonUtil.str(foundTrack, "id"));
        out.set("doneNodeIds", doneIds);
        out.put("doneCount", doneIds.size());
        out.put("totalNodes", nodes.size());
        out.put("percent", nodes.isEmpty() ? 0 : (int) Math.round((double) doneIds.size() / nodes.size() * 100));
        return out;
    }

    public ObjectNode togglePlanTask(String uid, String taskId) {
        String key = kPlan(uid);
        JsonNode raw = JsonUtil.parse(store.get(key));
        ArrayNode plan;
        if (raw instanceof ArrayNode a) plan = a;
        else plan = JsonUtil.arr();
        boolean found = false;
        for (JsonNode task : plan) {
            if (task instanceof ObjectNode to && taskId.equals(JsonUtil.str(to, "id"))) {
                to.put("done", !JsonUtil.boolOf(to, "done", false));
                found = true;
                break;
            }
        }
        if (!found) throw ApiException.notFound("计划任务不存在");
        store.set(key, JsonUtil.write(plan));
        ObjectNode out = JsonUtil.obj();
        out.set("plan", plan);
        return out;
    }
}
