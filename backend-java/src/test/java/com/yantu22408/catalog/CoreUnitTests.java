package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

class PasswordAndJwtTests {

    @Test
    void passwordHashMatchesPythonPbkdf2Vector() {
        String[] hashed = PasswordUtil.hashPassword("22408", "00112233445566778899aabbccddeeff");
        assertEquals("59bc8fbb823fc5f24d84d33abd9d37d2f9c8faebfd69d138ba2a3037ca26dcba", hashed[0]);
        assertTrue(PasswordUtil.verifyPassword("22408", hashed[1], hashed[0]));
        assertFalse(PasswordUtil.verifyPassword("wrong", hashed[1], hashed[0]));
        String[] other = PasswordUtil.hashPassword("22408");
        assertNotEquals(other[1], hashed[1]);
        assertTrue(PasswordUtil.verifyPassword("22408", other[1], other[0]));
    }

    @Test
    void jwtRoundTripAndValidation() {
        String secret = "unit-test-secret-0123456789abcdef";
        String token = JwtUtil.createToken("u_abc", 3, secret, 24);
        ObjectNode claims = JwtUtil.decodeToken(token, secret);
        assertNotNull(claims);
        assertEquals("u_abc", claims.path("sub").asText());
        assertEquals(3, claims.path("tv").asInt());
        assertNull(JwtUtil.decodeToken(token, "another-secret-0123456789abcdef"));
        assertNull(JwtUtil.decodeToken(token + "x", secret));
        assertNull(JwtUtil.decodeToken("not-a-token", secret));
        // 修改 payload 后签名失效
        String[] parts = token.split("\\.");
        assertNull(JwtUtil.decodeToken(parts[0] + "." + parts[1] + "x." + parts[2], secret));
    }
}

class GraderTests {

    private static ObjectNode question(String type, String answer, double score) {
        ObjectNode q = JsonUtil.obj();
        q.put("id", "q1");
        q.put("type", type);
        q.put("answer", answer);
        q.put("score", score);
        q.put("stem", "关于栈和队列的说法，正确的是？");
        q.put("module", "数据结构");
        q.put("difficulty", "基础");
        ArrayNode kp = q.putArray("knowledgePoints");
        kp.add("栈与队列");
        ArrayNode opts = q.putArray("options");
        ObjectNode o1 = opts.addObject();
        o1.put("key", "A");
        o1.put("text", "栈先进先出");
        ObjectNode o2 = opts.addObject();
        o2.put("key", "B");
        o2.put("text", "栈后进先出");
        ObjectNode exp = q.putObject("explanation");
        exp.put("approach", "先回忆栈与队列的定义。栈是后进先出。");
        exp.put("process", "逐项判断选项。A 错。B 对。");
        exp.put("pitfalls", "不要混淆栈与队列的顺序。");
        return q;
    }

    @Test
    void gradesSingleMultiFillAndEssay() {
        ObjectNode single = question("single", "B", 2);
        ObjectNode ok = Grader.gradeQuestion(single, "b");
        assertTrue(ok.path("isCorrect").asBoolean());
        assertEquals(2.0, ok.path("scoreAwarded").asDouble(), 1e-6);
        ObjectNode wrong = Grader.gradeQuestion(single, "A");
        assertFalse(wrong.path("isCorrect").asBoolean());
        assertTrue(Grader.gradeQuestion(single, "").path("unanswered").asBoolean());

        ObjectNode multi = question("multi", "AC", 2);
        assertTrue(Grader.gradeQuestion(multi, List.of("C", "A")).path("isCorrect").asBoolean());
        assertFalse(Grader.gradeQuestion(multi, "A").path("isCorrect").asBoolean());

        ObjectNode fill = question("fill", "x^2+1", 4);
        ArrayNode accepted = fill.putArray("acceptedAnswers");
        accepted.add("x^2+1");
        accepted.add("x²+1");
        assertTrue(Grader.gradeQuestion(fill, "x² + 1").path("isCorrect").asBoolean());
        assertFalse(Grader.gradeQuestion(fill, "x+1").path("isCorrect").asBoolean());

        ObjectNode essay = question("essay", "矛盾的普遍性与特殊性辩证统一，共性寓于个性之中。", 10);
        ArrayNode points = essay.putArray("scorePoints");
        points.add("矛盾的普遍性与特殊性|共性寓于个性");
        points.add("具体问题具体分析");
        ObjectNode essayGrade = Grader.gradeQuestion(essay, "矛盾的普遍性与特殊性辩证统一，共性寓于个性之中，要具体问题具体分析。");
        assertTrue(essayGrade.path("isCorrect").asBoolean());
        assertTrue(essayGrade.path("coverage").asDouble() >= 0.6);
        assertEquals(2, essayGrade.path("matchedPoints").size());
    }

    @Test
    void analyzesErrorAndBuildsMicroLesson() {
        ObjectNode q = question("single", "B", 2);
        ObjectNode grade = Grader.gradeQuestion(q, "A");
        ObjectNode analysis = Grader.analyzeError(q, "A", grade, null);
        assertEquals("概念不清", analysis.path("errorType").asText());
        assertFalse(analysis.path("isCorrect").asBoolean());
        ObjectNode okGrade = Grader.gradeQuestion(q, "B");
        assertEquals("掌握良好", Grader.analyzeError(q, "B", okGrade, null).path("errorType").asText());
        assertTrue(analysis.path("errorPoints").size() > 0);
        assertTrue(analysis.path("suggestion").asText().length() > 0);

        ObjectNode empty = Grader.gradeQuestion(q, "");
        ObjectNode unanswered = Grader.analyzeError(q, "", empty, null);
        assertEquals("未作答", unanswered.path("errorType").asText());

        ObjectNode lesson = Grader.buildMicroLesson(q);
        assertEquals(4, lesson.path("scenes").size());
        assertEquals("q1", lesson.path("questionId").asText());
        assertTrue(lesson.path("title").asText().startsWith("AI 讲解"));
        assertTrue(lesson.path("totalDuration").asInt() >= 24);
    }

    @Test
    void buildsPaperReportWithWeakPointsAndPlan() {
        ObjectNode paper = JsonUtil.obj();
        paper.put("id", "paper-test");
        paper.put("title", "2026 测试卷");
        List<ObjectNode> items = new ArrayList<>();
        for (int i = 1; i <= 2; i++) {
            ObjectNode item = JsonUtil.obj();
            item.put("questionId", "q" + i);
            item.put("number", i);
            item.put("module", "数据结构");
            ArrayNode kp = item.putArray("knowledgePoints");
            kp.add("栈与队列");
            item.put("userAnswer", i == 1 ? "B" : "A");
            item.put("correctAnswer", "B");
            item.put("isCorrect", i == 1);
            item.put("scoreAwarded", i == 1 ? 2.0 : 0.0);
            item.put("maxScore", 2.0);
            item.put("errorType", i == 1 ? "掌握良好" : "概念不清");
            item.put("videoId", "v-ds-01");
            ObjectNode analysis = item.putObject("aiAnalysis");
            ArrayNode ep = analysis.putArray("errorPoints");
            ep.add("你选择了 A，正确答案是 B。");
            analysis.put("suggestion", "回到讲义重新辨析。");
            items.add(item);
        }
        ObjectNode report = Grader.buildPaperReport(paper, items, 600, Map.of("v-ds-01", "栈与队列精讲"));
        assertTrue(report.path("summary").asText().contains("2026 测试卷"));
        assertEquals(1, report.path("weakPoints").size());
        assertEquals("栈与队列", report.path("weakPoints").get(0).path("name").asText());
        assertTrue(report.path("recommendedVideos").size() >= 1);
        assertTrue(report.path("suggestions").size() >= 1);
        assertTrue(report.path("studyPlan").size() >= 1);
        assertTrue(report.path("scoreLevel").asText().length() > 0);
    }
}

class ContentPatchValidatorTests {

    @Test
    void schoolPatchWhitelistAndTypes() {
        ObjectNode patch = JsonUtil.obj();
        patch.put("score2026", 399);
        patch.put("name", "华中科技大学");
        ArrayNode tags = patch.putArray("tags");
        tags.add("985");
        ObjectNode clean = ContentPatchValidator.validatePatch("school", patch, false);
        assertEquals(399, clean.path("score2026").asInt());
        assertEquals("华中科技大学", clean.path("name").asText());

        ObjectNode badType = JsonUtil.obj();
        badType.put("score2026", "399");
        ApiException ex = assertThrows(ApiException.class, () -> ContentPatchValidator.validatePatch("school", badType, false));
        assertEquals(400, ex.getStatus());

        ObjectNode unknown = JsonUtil.obj();
        unknown.put("hack", true);
        assertThrows(ApiException.class, () -> ContentPatchValidator.validatePatch("school", unknown, false));

        assertThrows(ApiException.class, () -> ContentPatchValidator.validatePatch("school", JsonUtil.obj(), false));
        assertDoesNotThrow(() -> ContentPatchValidator.validatePatch("school", JsonUtil.obj(), true));

        ObjectNode badScore = JsonUtil.obj();
        badScore.put("singleLine2026", JsonUtil.obj().put("national", 999));
        assertThrows(ApiException.class, () -> ContentPatchValidator.validatePatch("school", badScore, false));
    }

    @Test
    void questionAndVideoPatchValidation() {
        ObjectNode q = JsonUtil.obj();
        q.put("difficulty", "较难");
        q.put("type", "multi");
        q.put("score", 4);
        q.put("answer", "AC");
        ObjectNode clean = ContentPatchValidator.validatePatch("question", q, false);
        assertEquals("较难", clean.path("difficulty").asText());

        ObjectNode badQ = JsonUtil.obj();
        badQ.put("difficulty", "地狱");
        assertThrows(ApiException.class, () -> ContentPatchValidator.validatePatch("question", badQ, false));

        ObjectNode badOpts = JsonUtil.obj();
        ArrayNode opts = badOpts.putArray("options");
        ObjectNode o = opts.addObject();
        o.put("key", "");
        o.put("text", "x");
        assertThrows(ApiException.class, () -> ContentPatchValidator.validatePatch("question", badOpts, false));

        ObjectNode v = JsonUtil.obj();
        v.put("title", "新标题");
        v.put("rating", 9.6);
        ObjectNode cleanV = ContentPatchValidator.validatePatch("video", v, false);
        assertEquals("新标题", cleanV.path("title").asText());

        ObjectNode badV = JsonUtil.obj();
        badV.put("title", "   ");
        assertThrows(ApiException.class, () -> ContentPatchValidator.validatePatch("video", badV, false));
    }
}
