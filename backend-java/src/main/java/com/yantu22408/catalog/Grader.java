package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** 判分、AI 错因分析、微课脚本与套卷报告生成（从 Python 业务层迁移至 Java 核心）。 */
public final class Grader {

    private static final Map<String, String> TYPE_LABELS = Map.of(
            "single", "单项选择题", "multi", "多项选择题", "fill", "填空题", "essay", "主观题"
    );

    private static final Map<String, String> ERROR_SUGGESTIONS = Map.ofEntries(
            Map.entry("概念混淆", "回到讲义重新辨析相近概念，用对比表整理差异，再完成 3 道同类选择题。"),
            Map.entry("计算失误", "把本题重算一遍并写出每一步，整理易错计算点，限时完成 3 道同类计算题。"),
            Map.entry("逻辑推理", "先写出推理链条的每一步依据，再对照解析找出断裂处，补做 2 道同类题。"),
            Map.entry("审题偏差", "训练圈画题干关键词（如“错误的是”“不正确”“主要”），再回看本题设问。"),
            Map.entry("记忆偏差", "把该考点做成记忆卡片，当天、次日、隔三天各复习一次。"),
            Map.entry("步骤不完整", "对照参考答案补齐步骤，特别注意条件验证、分类讨论与最终结论。"),
            Map.entry("要点遗漏", "按“原理/要点 + 材料/展开 + 结论”重写一遍答案，确保要点齐全。"),
            Map.entry("定位偏差", "回原文定位题干关键词所在句，比对选项与原文的差异，再重做本题。"),
            Map.entry("同义替换未识别", "整理本题的正确项同义改写，并把干扰项改写的破绽标注出来。"),
            Map.entry("主旨把握偏差", "重读首段转折句、尾段总结句与各段首句，用一句话概括全文后再选。"),
            Map.entry("过度推断", "区分原文陈述与选项推断，标出选项中超出原文的修饰词（必然、完全、所有等）。"),
            Map.entry("结构不完整", "对照范文检查段落结构与衔接词，补写缺失段落后再提交一次。"),
            Map.entry("未作答", "先独立完成本题，再对照解析定位卡点，不要留空。")
    );

    private static final Pattern LATEX_CLEAN = Pattern.compile("\\\\(?:left|right|,|;|!|\\s)");
    private static final Pattern WS = Pattern.compile("(?U)\\s+");
    private static final Pattern ALLOWED_CHARS = Pattern.compile("[^0-9a-z\\u4e00-\\u9fff+\\-=^/*()<>!.\\[\\]]");
    private static final Pattern EN_WORD = Pattern.compile("[a-z]{3,}");
    private static final Pattern NUMBER = Pattern.compile("\\d+(?:\\.\\d+)?");
    private static final Pattern CJK = Pattern.compile("[\\u4e00-\\u9fff]+");
    private static final Pattern SENTENCE_SPLIT = Pattern.compile("(?<=[。；;！？!?])|\\n+");
    private static final Pattern PROCESS_SPLIT = Pattern.compile("(?<=[；;。])");
    private static final Pattern LATEX_CMD = Pattern.compile("\\\\(?:left|right|,|;|!|\\s)");

    private static final Set<String> STOP_EN = Set.of(
            "the", "and", "for", "are", "with", "that", "this", "from", "have", "has", "was", "were",
            "will", "can", "you", "your", "our", "their", "not", "but", "they"
    );

    private Grader() {}

    // ---------------------------------------------------------------- text helpers

    private static boolean isListLike(Object value) {
        if (value instanceof Collection<?>) return true;
        return value instanceof JsonNode n && n.isArray();
    }

    private static List<String> collectTexts(Object value) {
        List<String> out = new ArrayList<>();
        if (value == null) return out;
        if (value instanceof JsonNode n) {
            if (n.isArray()) {
                for (JsonNode item : n) {
                    if (item == null || item.isNull()) out.add("");
                    else if (item.isValueNode()) out.add(item.asText());
                    else out.add(item.toString());
                }
            } else if (n.isNull()) {
                // empty
            } else if (n.isValueNode()) {
                out.add(n.asText());
            } else {
                out.add(n.toString());
            }
            return out;
        }
        if (value instanceof Collection<?> c) {
            for (Object v : c) out.add(v == null ? "" : String.valueOf(v));
            return out;
        }
        out.add(String.valueOf(value));
        return out;
    }

    public static String rawText(Object value) {
        if (value == null) return "";
        if (isListLike(value)) {
            StringBuilder sb = new StringBuilder();
            for (String s : collectTexts(value)) sb.append(s);
            return sb.toString();
        }
        JsonNode n = value instanceof JsonNode j ? j : null;
        if (n != null) {
            if (n.isNull()) return "";
            if (n.isValueNode()) return n.asText();
            return n.toString();
        }
        return String.valueOf(value);
    }

    public static String normalizeText(Object value) {
        if (value == null) return "";
        String s = rawText(value);
        s = Normalizer.normalize(s, Normalizer.Form.NFKC).toLowerCase();
        s = s.replace("²", "^2").replace("³", "^3").replace("−", "-").replace("–", "-").replace("—", "-")
                .replace("√", "sqrt").replace("π", "pi").replace("×", "*").replace("·", "*").replace("÷", "/")
                .replace("≤", "<=").replace("≥", ">=").replace("≠", "!=").replace("∞", "inf").replace("$", "");
        s = LATEX_CLEAN.matcher(s).replaceAll("");
        s = WS.matcher(s).replaceAll("");
        s = ALLOWED_CHARS.matcher(s).replaceAll("");
        return s;
    }

    private static Set<String> rawUnits(String text) {
        String s = Normalizer.normalize(text == null ? "" : text, Normalizer.Form.NFKC).toLowerCase();
        Set<String> units = new LinkedHashSet<>();
        Matcher m = EN_WORD.matcher(s);
        while (m.find()) {
            String w = m.group();
            if (!STOP_EN.contains(w)) units.add(w);
        }
        Matcher nm = NUMBER.matcher(s);
        while (nm.find()) {
            String n = nm.group();
            if (!n.isEmpty()) units.add(n);
        }
        Matcher cm = CJK.matcher(s);
        while (cm.find()) {
            String seg = cm.group();
            if (seg.length() == 1) {
                units.add(seg);
            } else {
                for (int i = 0; i + 1 < seg.length(); i++) units.add(seg.substring(i, i + 2));
            }
        }
        return units;
    }

    private static boolean pointMatched(String point, String normUser, Set<String> userUnits) {
        String[] alts = (point == null ? "" : point).split("\\|", -1);
        for (String alt : alts) {
            String normalized = normalizeText(alt);
            if (!normalized.isEmpty() && normUser.contains(normalized)) return true;
        }
        for (String alt : alts) {
            Set<String> units = rawUnits(alt);
            if (units.size() < 4) continue;
            int overlapCount = 0;
            for (String u : units) if (userUnits.contains(u)) overlapCount++;
            double overlap = (double) overlapCount / units.size();
            double threshold = units.size() <= 8 ? 0.6 : (units.size() <= 20 ? 0.42 : 0.32);
            if (overlap >= threshold) return true;
        }
        return false;
    }

    public static String normalizeMulti(Object value) {
        String letters;
        if (isListLike(value)) {
            StringBuilder sb = new StringBuilder();
            for (String s : collectTexts(value)) sb.append(s);
            letters = sb.toString();
        } else {
            letters = rawText(value);
        }
        letters = letters.replaceAll("[^A-Za-z]", "").toUpperCase();
        TreeSet<Character> set = new TreeSet<>();
        for (char c : letters.toCharArray()) set.add(c);
        StringBuilder sb = new StringBuilder();
        for (char c : set) sb.append(c);
        return sb.toString();
    }

    public static List<String> splitSentences(String text, int maxItems, int limit) {
        List<String> out = new ArrayList<>();
        if (text == null || text.isEmpty()) return out;
        for (String raw : SENTENCE_SPLIT.split(text)) {
            String p = raw.replaceAll("^[ \\t\\r\\n；;]+", "").replaceAll("[ \\t\\r\\n；;]+$", "");
            if (p.length() < 4) continue;
            if (p.length() > limit) p = p.substring(0, limit - 1).stripTrailing() + "…";
            out.add(p);
            if (out.size() >= maxItems) break;
        }
        if (out.isEmpty()) out.add(text.substring(0, Math.min(limit, text.length())));
        return out;
    }

    public static List<String> splitProcess(String text, int maxItems, int limit) {
        List<String> out = new ArrayList<>();
        if (text == null || text.isEmpty()) return out;
        List<String> parts = new ArrayList<>();
        for (String line : text.split("\n", -1)) {
            String l = line.trim();
            if (l.isEmpty()) continue;
            if (l.length() <= limit) {
                parts.add(l);
            } else {
                for (String seg : PROCESS_SPLIT.split(l)) {
                    String s = seg.trim();
                    if (!s.isEmpty()) parts.add(s);
                }
            }
        }
        for (String p : parts) {
            if (p.length() < 3) continue;
            if (p.length() > limit) p = p.substring(0, limit - 1).stripTrailing() + "…";
            out.add(p);
            if (out.size() >= maxItems) break;
        }
        if (out.isEmpty()) out.add(text.substring(0, Math.min(limit, text.length())));
        return out;
    }

    // ---------------------------------------------------------------- grading

    public static ObjectNode gradeQuestion(JsonNode question, Object userAnswer) {
        String qtype = JsonUtil.str(question, "type");
        double maxScore = JsonUtil.doubleOf(question, "score", 0.0);
        Object raw = userAnswer == null ? "" : userAnswer;
        ObjectNode result = JsonUtil.obj();
        result.put("isCorrect", false);
        result.put("scoreAwarded", 0.0);
        result.put("maxScore", maxScore);
        result.put("coverage", 0.0);
        result.put("unanswered", false);
        result.putArray("matchedPoints");
        result.putArray("missedPoints");

        if ("essay".equals(qtype)) {
            String answerText = rawText(raw).trim();
            if (answerText.isEmpty()) {
                result.put("unanswered", true);
                ArrayNode missed = JsonUtil.arr();
                for (JsonNode p : JsonUtil.arrOrEmpty(question, "scorePoints")) missed.add(p.asText());
                result.set("missedPoints", missed);
                return result;
            }
            String normUser = normalizeText(answerText);
            Set<String> userUnits = rawUnits(answerText);
            ArrayNode points = JsonUtil.arrOrEmpty(question, "scorePoints");
            List<String> matched = new ArrayList<>();
            List<String> missed = new ArrayList<>();
            for (JsonNode p : points) {
                String point = p.isTextual() ? p.asText() : p.toString();
                if (pointMatched(point, normUser, userUnits)) matched.add(point);
                else missed.add(point);
            }
            int total = points.size() == 0 ? 1 : points.size();
            double coverage = (double) matched.size() / total;
            String refNorm = normalizeText(JsonUtil.str(question, "answer"));
            if (!refNorm.isEmpty() && normUser.length() >= 0.55 * refNorm.length()) coverage += 0.06;
            if (!refNorm.isEmpty() && normUser.length() >= 0.8 * refNorm.length()) coverage += 0.04;
            coverage = Math.min(1.0, coverage);
            double awarded = Math.min(maxScore, Math.round(maxScore * coverage * 2.0) / 2.0);
            result.put("isCorrect", coverage >= 0.6);
            result.put("scoreAwarded", awarded);
            result.put("coverage", Math.round(coverage * 1000.0) / 1000.0);
            result.set("matchedPoints", stringsToArray(matched));
            result.set("missedPoints", stringsToArray(missed));
            return result;
        }

        if ("multi".equals(qtype)) {
            String user = normalizeMulti(raw);
            if (user.isEmpty()) {
                result.put("unanswered", true);
                return result;
            }
            String correct = normalizeMulti(JsonUtil.str(question, "answer"));
            boolean ok = user.equals(correct);
            result.put("isCorrect", ok);
            result.put("scoreAwarded", ok ? maxScore : 0.0);
            result.put("coverage", ok ? 1.0 : 0.0);
            return result;
        }

        if ("single".equals(qtype)) {
            String user = rawText(raw).trim().toUpperCase();
            if (user.isEmpty()) {
                result.put("unanswered", true);
                return result;
            }
            user = user.substring(0, 1);
            String correct = JsonUtil.str(question, "answer").trim().toUpperCase();
            boolean ok = user.equals(correct);
            result.put("isCorrect", ok);
            result.put("scoreAwarded", ok ? maxScore : 0.0);
            result.put("coverage", ok ? 1.0 : 0.0);
            return result;
        }

        if ("fill".equals(qtype)) {
            String userText = rawText(raw).trim();
            if (userText.isEmpty()) {
                result.put("unanswered", true);
                return result;
            }
            String user = normalizeText(userText);
            ArrayNode accepted = JsonUtil.arrOf(question, "acceptedAnswers");
            List<String> candidatesRaw = new ArrayList<>();
            if (accepted != null && accepted.size() > 0) {
                for (JsonNode a : accepted) candidatesRaw.add(a.asText());
            } else {
                candidatesRaw.add(JsonUtil.str(question, "answer"));
            }
            candidatesRaw.add(JsonUtil.str(question, "answer"));
            Set<String> candidates = new HashSet<>();
            for (String a : candidatesRaw) {
                String n = normalizeText(a);
                if (!n.isEmpty()) candidates.add(n);
            }
            boolean ok = candidates.contains(user);
            result.put("isCorrect", ok);
            result.put("scoreAwarded", ok ? maxScore : 0.0);
            result.put("coverage", ok ? 1.0 : 0.0);
            return result;
        }

        return result;
    }

    private static ArrayNode stringsToArray(List<String> items) {
        ArrayNode arr = JsonUtil.arr();
        for (String s : items) arr.add(s);
        return arr;
    }

    public static String formatUserAnswer(JsonNode question, Object userAnswer) {
        if (userAnswer == null) return "";
        String qtype = JsonUtil.str(question, "type");
        if (isListLike(userAnswer)) {
            if ("multi".equals(qtype)) return normalizeMulti(userAnswer);
            return String.join("；", collectTexts(userAnswer));
        }
        String text = rawText(userAnswer).trim();
        if ("multi".equals(qtype)) return normalizeMulti(text);
        return text;
    }

    public static ObjectNode analyzeError(JsonNode question, Object userAnswer, ObjectNode grade, String videoTitle) {
        String qtype = JsonUtil.str(question, "type");
        String correctAnswer = rawText(question.get("answer"));
        String userDisplay = formatUserAnswer(question, userAnswer);
        ArrayNode kpArr = JsonUtil.arrOf(question, "knowledgePoints");
        List<String> kp = new ArrayList<>();
        if (kpArr != null && kpArr.size() > 0) {
            for (JsonNode k : kpArr) kp.add(k.asText());
        } else {
            String module = JsonUtil.str(question, "module");
            kp.add(module.isEmpty() ? "综合" : module);
        }
        ObjectNode explanation = JsonUtil.objOrEmpty(question, "explanation");
        String errorType = JsonUtil.str(question, "errorType");
        if (errorType.isEmpty()) errorType = "概念不清";
        List<String> detailParts = new ArrayList<>();
        boolean unanswered = JsonUtil.boolOf(grade, "unanswered", false);
        boolean isCorrect = JsonUtil.boolOf(grade, "isCorrect", false);

        if (unanswered) {
            errorType = "未作答";
            detailParts.add("本题未作答。考试中遇到难题可以先标记跳过，但不要留空；选择题即使不确定也应有排除依据地作答。");
        } else if ("single".equals(qtype)) {
            detailParts.add("你选择了 " + (userDisplay.isEmpty() ? "（空）" : userDisplay) + "，正确答案是 " + correctAnswer + "。");
        } else if ("multi".equals(qtype)) {
            detailParts.add("你选择了 " + (userDisplay.isEmpty() ? "（空）" : userDisplay) + "，正确答案是 " + correctAnswer
                    + "。多项选择题漏选、多选、错选均不得分。");
        } else if ("fill".equals(qtype)) {
            detailParts.add("你的答案「" + userDisplay + "」与参考答案「" + correctAnswer + "」不一致。");
        } else {
            ArrayNode missed = JsonUtil.arrOrEmpty(grade, "missedPoints");
            int total = JsonUtil.arrOrEmpty(question, "scorePoints").size();
            if (total == 0) total = 1;
            int matched = JsonUtil.arrOrEmpty(grade, "matchedPoints").size();
            detailParts.add("要点覆盖 " + matched + "/" + total + "，AI 估分 " + numText(JsonUtil.doubleOf(grade, "scoreAwarded", 0))
                    + "/" + numText(JsonUtil.doubleOf(grade, "maxScore", 0)) + " 分。");
            if (missed.size() > 0) {
                List<String> shown = new ArrayList<>();
                for (int i = 0; i < missed.size() && i < 4; i++) {
                    shown.add(missed.get(i).asText().split("\\|", -1)[0]);
                }
                detailParts.add("遗漏要点：" + String.join("、", shown) + "。");
            }
        }
        String pitfall = JsonUtil.str(explanation, "pitfalls");
        if (!pitfall.isEmpty() && !isCorrect) {
            detailParts.add("易错提醒：" + pitfall);
        }

        if (isCorrect) {
            errorType = "掌握良好";
            ArrayNode missedPoints = JsonUtil.arrOrEmpty(grade, "missedPoints");
            if ("essay".equals(qtype) && missedPoints.size() > 0) {
                detailParts = new ArrayList<>();
                detailParts.add("整体作答正确，但仍有提升空间：要点覆盖 "
                        + JsonUtil.arrOrEmpty(grade, "matchedPoints").size() + "/"
                        + JsonUtil.arrOrEmpty(question, "scorePoints").size() + "。");
                List<String> shown = new ArrayList<>();
                for (int i = 0; i < missedPoints.size() && i < 3; i++) {
                    shown.add(missedPoints.get(i).asText().split("\\|", -1)[0]);
                }
                detailParts.add("可补充要点：" + String.join("、", shown) + "。");
            } else {
                detailParts = new ArrayList<>();
                detailParts.add("答案正确，思路清晰。建议对照解析检查自己的推导过程是否完整，并尝试总结同类题的通用方法。");
            }
        }

        String suggestion = ERROR_SUGGESTIONS.getOrDefault(errorType, "对照解析逐项订正，并完成 2 道同类题巩固。");
        if (!isCorrect && videoTitle != null && !videoTitle.isBlank()) {
            suggestion = "先回看《" + videoTitle + "》，" + suggestion;
        }
        ObjectNode out = JsonUtil.obj();
        out.put("isCorrect", isCorrect);
        out.put("errorType", errorType);
        out.set("errorPoints", stringsToArray(detailParts));
        out.set("weakPoints", stringsToArray(kp));
        out.put("suggestion", suggestion);
        out.put("masteryDelta", isCorrect ? 5 : (unanswered ? -8 : -5));
        out.put("correctAnswer", correctAnswer);
        out.put("userAnswer", userDisplay);
        return out;
    }

    private static String numText(double v) {
        if (v == Math.rint(v)) return String.valueOf((long) v);
        return String.valueOf(v);
    }

    // ---------------------------------------------------------------- micro lesson

    public static ObjectNode buildMicroLesson(JsonNode question) {
        ArrayNode kpArr = JsonUtil.arrOf(question, "knowledgePoints");
        List<String> kp = new ArrayList<>();
        if (kpArr != null && kpArr.size() > 0) {
            for (JsonNode k : kpArr) kp.add(k.asText());
        } else {
            String module = JsonUtil.str(question, "module");
            kp.add(module.isEmpty() ? "综合" : module);
        }
        ObjectNode explanation = JsonUtil.objOrEmpty(question, "explanation");
        String qtypeLabel = TYPE_LABELS.getOrDefault(JsonUtil.str(question, "type"), "题目");
        String stemClean = JsonUtil.str(question, "stem").replaceAll("\\s+", " ").trim();
        String stemShort = stemClean.length() > 72 ? stemClean.substring(0, 72) + "…" : stemClean;
        String answer = JsonUtil.str(question, "answer");
        String answerCompressed = answer.replaceAll("\\s+", " ");
        String answerShort = answer.length() > 64
                ? answerCompressed.substring(0, Math.min(64, answerCompressed.length())) + "…"
                : answerCompressed;
        String approach = JsonUtil.str(explanation, "approach");
        String process = JsonUtil.str(explanation, "process");
        String pitfalls = JsonUtil.str(explanation, "pitfalls");
        List<String> approachPoints = splitSentences(approach, 3, 84);
        List<String> processPoints = splitProcess(process, 5, 92);

        ArrayNode scenes = JsonUtil.arr();
        ObjectNode s1 = scenes.addObject();
        s1.put("kicker", "01 / 审题定位");
        s1.put("title", "这道题在考什么");
        s1.put("narration", "这道题考查" + String.join("、", kp.subList(0, Math.min(2, kp.size())))
                + "，题型是" + qtypeLabel + "，分值 " + numText(JsonUtil.doubleOf(question, "score", 0)) + " 分。先看清题干的关键词和限制条件。");
        ArrayNode b1 = s1.putArray("bullets");
        b1.add("题型：" + qtypeLabel + " · " + numText(JsonUtil.doubleOf(question, "score", 0)) + " 分");
        b1.add("题干：" + stemShort);
        b1.add("考点：" + String.join(" · ", kp.subList(0, Math.min(3, kp.size()))));
        s1.put("tip", "审题时先圈出关键词与限制条件");
        s1.put("duration", 8);

        ObjectNode s2 = scenes.addObject();
        s2.put("kicker", "02 / 破题思路");
        s2.put("title", "找到破题的切入点");
        s2.put("narration", approach.isEmpty() ? "先回忆该考点对应的基本概念与方法，再决定解题路径。"
                : approach.substring(0, Math.min(120, approach.length())));
        s2.set("bullets", stringsToArray(approachPoints));
        s2.put("tip", "思路先行：先想清楚“为什么这样做”，再动笔");
        s2.put("duration", 10 + Math.max(0, approach.length() / 45));

        ObjectNode s3 = scenes.addObject();
        s3.put("kicker", "03 / 解题过程");
        s3.put("title", "一步一步推下去");
        s3.put("narration", "下面按步骤展开，重点看每一步的依据和关键变形。");
        s3.set("bullets", stringsToArray(processPoints));
        s3.put("tip", "大题按步给分，关键步骤与结论都要写清楚");
        s3.put("duration", 13 + Math.max(0, process.length() / 55));

        ObjectNode s4 = scenes.addObject();
        s4.put("kicker", "04 / 易错提醒");
        s4.put("title", "避开命题人设下的坑");
        s4.put("narration", !pitfalls.isEmpty() ? pitfalls.substring(0, Math.min(120, pitfalls.length()))
                : "最后检查答案是否符合题意，注意边界与单位。");
        ArrayNode b4 = s4.putArray("bullets");
        b4.add(!pitfalls.isEmpty() ? "易错点：" + pitfalls.substring(0, Math.min(96, pitfalls.length())) : "注意检查边界条件与最终结论");
        b4.add("正确答案：" + answerShort);
        s4.put("tip", "答案：" + answerShort);
        s4.put("duration", 10);

        int total = 0;
        for (JsonNode s : scenes) {
            int dur = Math.max(6, Math.min(24, s.path("duration").asInt(10)));
            ((ObjectNode) s).put("duration", dur);
            total += dur;
        }
        ObjectNode out = JsonUtil.obj();
        out.put("questionId", JsonUtil.str(question, "id"));
        out.put("title", "AI 讲解 · " + kp.get(0));
        out.put("totalDuration", total);
        out.set("scenes", scenes);
        return out;
    }

    // ---------------------------------------------------------------- paper report

    private static class ModuleStat {
        int total = 0;
        int correct = 0;
        double score = 0;
        double maxScore = 0;
        List<Integer> wrongNumbers = new ArrayList<>();
    }

    private static class KpStat {
        int total = 0;
        int wrong = 0;
        int correct = 0;
        List<Integer> numbers = new ArrayList<>();
    }

    private static List<ObjectNode> listOfObjects(JsonNode arr) {
        List<ObjectNode> out = new ArrayList<>();
        if (arr != null && arr.isArray()) {
            for (JsonNode n : arr) if (n instanceof ObjectNode o) out.add(o);
        }
        return out;
    }

    private static String fmt1(double v) {
        double r = Math.round(v * 10.0) / 10.0;
        if (r == Math.rint(r)) return String.format(java.util.Locale.ROOT, "%.1f", r);
        return String.valueOf(r);
    }

    private static String joinInts(List<Integer> nums, String sep, int limit) {
        List<String> out = new ArrayList<>();
        for (int i = 0; i < nums.size() && (limit <= 0 || i < limit); i++) out.add(String.valueOf(nums.get(i)));
        return String.join(sep, out);
    }

    private static List<Integer> sortedUnique(List<Integer> nums) {
        TreeSet<Integer> set = new TreeSet<>(nums);
        return new ArrayList<>(set);
    }

    public static ObjectNode buildPaperReport(JsonNode paper, List<ObjectNode> items, int durationSec,
                                              Map<String, String> videoTitles) {
        int totalCount = items.size();
        int correctCount = 0;
        double score = 0, totalScore = 0;
        for (ObjectNode i : items) {
            if (JsonUtil.boolOf(i, "isCorrect", false)) correctCount++;
            score += JsonUtil.doubleOf(i, "scoreAwarded", 0);
            totalScore += JsonUtil.doubleOf(i, "maxScore", 0);
        }
        score = Math.round(score * 10.0) / 10.0;
        totalScore = Math.round(totalScore * 10.0) / 10.0;
        double accuracy = totalCount > 0 ? Math.round((double) correctCount / totalCount * 1000.0) / 1000.0 : 0.0;
        double scoreRate = totalScore > 0 ? Math.round(score / totalScore * 1000.0) / 1000.0 : 0.0;

        Map<String, ModuleStat> moduleStats = new LinkedHashMap<>();
        Map<String, KpStat> kpStats = new LinkedHashMap<>();
        ArrayNode errorPoints = JsonUtil.arr();
        for (ObjectNode item : items) {
            boolean ok = JsonUtil.boolOf(item, "isCorrect", false);
            String module = JsonUtil.str(item, "module");
            if (module.isEmpty()) module = JsonUtil.str(item, "subSubjectName");
            if (module.isEmpty()) module = "综合";
            ModuleStat ms = moduleStats.computeIfAbsent(module, k -> new ModuleStat());
            ms.total++;
            if (ok) ms.correct++;
            ms.score += JsonUtil.doubleOf(item, "scoreAwarded", 0);
            ms.maxScore += JsonUtil.doubleOf(item, "maxScore", 0);
            int number = JsonUtil.intOf(item, "number", 0);
            if (!ok) ms.wrongNumbers.add(number);
            ArrayNode kpArr = JsonUtil.arrOf(item, "knowledgePoints");
            List<String> kps = new ArrayList<>();
            if (kpArr != null && kpArr.size() > 0) {
                for (JsonNode k : kpArr) kps.add(k.asText());
            } else {
                kps.add(module);
            }
            for (String kp : kps) {
                KpStat ks = kpStats.computeIfAbsent(kp, k -> new KpStat());
                ks.total++;
                if (ok) ks.correct++;
                if (!ok) {
                    ks.wrong++;
                    ks.numbers.add(number);
                }
            }
            if (!ok) {
                ObjectNode ep = errorPoints.addObject();
                ep.put("questionId", JsonUtil.str(item, "questionId"));
                ep.put("number", number);
                ep.put("knowledgePoint", kps.get(0));
                String et = JsonUtil.str(item, "errorType");
                ep.put("errorType", et.isEmpty() ? "概念不清" : et);
                ObjectNode aiAnalysis = JsonUtil.objOrEmpty(item, "aiAnalysis");
                List<String> errorPts = new ArrayList<>();
                for (JsonNode s : JsonUtil.arrOrEmpty(aiAnalysis, "errorPoints")) errorPts.add(s.asText());
                ep.put("detail", String.join(" ", errorPts));
                ep.put("userAnswer", JsonUtil.str(item, "userAnswer"));
                ep.put("correctAnswer", JsonUtil.str(item, "correctAnswer"));
                ep.put("suggestion", JsonUtil.str(aiAnalysis, "suggestion"));
            }
        }

        List<ObjectNode> weakPoints = new ArrayList<>();
        for (Map.Entry<String, KpStat> e : kpStats.entrySet()) {
            KpStat ks = e.getValue();
            double acc = ks.total > 0 ? (double) ks.correct / ks.total : 1.0;
            if (ks.wrong > 0 && acc < 0.85) {
                ObjectNode wp = JsonUtil.obj();
                wp.put("name", e.getKey());
                wp.put("accuracy", Math.round(acc * 1000.0) / 1000.0);
                wp.put("wrongCount", ks.wrong);
                wp.put("total", ks.total);
                ArrayNode nums = wp.putArray("numbers");
                for (int n : sortedUnique(ks.numbers)) nums.add(n);
                weakPoints.add(wp);
            }
        }
        weakPoints.sort(Comparator.comparingDouble((ObjectNode x) -> JsonUtil.doubleOf(x, "accuracy", 0))
                .thenComparingInt(x -> -JsonUtil.intOf(x, "wrongCount", 0)));

        List<ObjectNode> weakDirections = new ArrayList<>();
        for (Map.Entry<String, ModuleStat> e : moduleStats.entrySet()) {
            ModuleStat ms = e.getValue();
            double acc = ms.total > 0 ? (double) ms.correct / ms.total : 0.0;
            String level = acc >= 0.8 ? "稳固" : (acc >= 0.6 ? "待加强" : "薄弱");
            ObjectNode wd = JsonUtil.obj();
            wd.put("name", e.getKey());
            wd.put("accuracy", Math.round(acc * 1000.0) / 1000.0);
            wd.put("correct", ms.correct);
            wd.put("total", ms.total);
            ArrayNode nums = wd.putArray("wrongNumbers");
            for (int n : sortedUnique(ms.wrongNumbers)) nums.add(n);
            wd.put("level", level);
            weakDirections.add(wd);
        }
        weakDirections.sort(Comparator.comparingDouble((ObjectNode x) -> JsonUtil.doubleOf(x, "accuracy", 0)));

        ArrayNode recommendedVideos = JsonUtil.arr();
        Set<String> seenVideos = new HashSet<>();
        for (ObjectNode item : items) {
            if (JsonUtil.boolOf(item, "isCorrect", false)) continue;
            String vid = JsonUtil.str(item, "videoId");
            if (vid.isEmpty() || seenVideos.contains(vid)) continue;
            seenVideos.add(vid);
            ObjectNode rv = recommendedVideos.addObject();
            rv.put("videoId", vid);
            rv.put("title", videoTitles.getOrDefault(vid, "相关精讲视频"));
            String et = JsonUtil.str(item, "errorType");
            if (et.isEmpty()) et = "需巩固";
            ArrayNode kpArr = JsonUtil.arrOf(item, "knowledgePoints");
            String firstKp = (kpArr != null && kpArr.size() > 0) ? kpArr.get(0).asText() : "相关考点";
            rv.put("reason", "第 " + JsonUtil.intOf(item, "number", 0) + " 题出错（" + et + "），涉及「" + firstKp + "」");
            if (recommendedVideos.size() >= 4) break;
        }

        List<String> suggestions = new ArrayList<>();
        if (correctCount == totalCount) {
            suggestions.add("本次全部答对，说明主干知识掌握扎实。建议把用时与解析中的方法对照，尝试压缩选择题用时，并把本套题的高频考点整理成笔记。");
        } else {
            if (!weakDirections.isEmpty() && !"稳固".equals(JsonUtil.str(weakDirections.get(0), "level"))) {
                ObjectNode wd = weakDirections.get(0);
                List<Integer> nums = new ArrayList<>();
                for (JsonNode n : JsonUtil.arrOrEmpty(wd, "wrongNumbers")) nums.add(n.asInt());
                suggestions.add("优先补强「" + JsonUtil.str(wd, "name") + "」：本套该模块正确率 "
                        + (int) (JsonUtil.doubleOf(wd, "accuracy", 0) * 100) + "%，错题集中在第 " + joinInts(nums, "、", 4)
                        + " 题，建议先回看对应精讲视频，再完成 5 道同类题。");
            }
            if (!weakPoints.isEmpty()) {
                ObjectNode wp = weakPoints.get(0);
                suggestions.add("知识漏洞 top1 是「" + JsonUtil.str(wp, "name") + "」（" + JsonUtil.intOf(wp, "wrongCount", 0)
                        + "/" + JsonUtil.intOf(wp, "total", 0) + " 错）。把该考点的定义、适用条件与典型陷阱各写一条笔记，24 小时内复刷一次。");
            }
            Map<String, Integer> typeCounts = new LinkedHashMap<>();
            for (JsonNode ep : errorPoints) {
                typeCounts.merge(JsonUtil.str(ep, "errorType"), 1, Integer::sum);
            }
            if (!typeCounts.isEmpty()) {
                String topType = null;
                int cnt = -1;
                for (Map.Entry<String, Integer> e : typeCounts.entrySet()) {
                    if (e.getValue() > cnt) {
                        cnt = e.getValue();
                        topType = e.getKey();
                    }
                }
                suggestions.add("本次最主要的失分类型是「" + topType + "」（" + cnt + " 题）。"
                        + ERROR_SUGGESTIONS.getOrDefault(topType, "针对该类问题做专项训练。"));
            }
            if (durationSec > 0) {
                long mins = Math.round(durationSec / 60.0);
                suggestions.add("本套用时 " + mins + " 分钟。建议对照各题解析重新分配时间：选择题单题不超过 2 分钟，主观题先列要点再展开，留出 10 分钟检查。");
            }
            suggestions.add("所有错题已自动收录到错题本，可在 AI 助教中继续追问「复盘我的错题」。");
        }

        ArrayNode studyPlan = JsonUtil.arr();
        for (int idx = 0; idx < weakPoints.size() && idx < 3; idx++) {
            ObjectNode wp = weakPoints.get(idx);
            List<Integer> nums = new ArrayList<>();
            for (JsonNode n : JsonUtil.arrOrEmpty(wp, "numbers")) nums.add(n.asInt());
            ObjectNode sp = studyPlan.addObject();
            sp.put("day", "第 " + (idx + 1) + " 天");
            sp.put("focus", JsonUtil.str(wp, "name"));
            sp.put("task", "回看对应精讲视频 + 重做第 " + joinInts(nums, "、", 3) + " 题 + 完成 5 道同类练习");
        }
        if (studyPlan.size() == 0) {
            ObjectNode sp = studyPlan.addObject();
            sp.put("day", "第 1 天");
            sp.put("focus", "保持手感");
            sp.put("task", "二刷本套错题与标记题，整理 3 条方法卡，再开始下一套真题");
        }

        String scoreLevel;
        if (scoreRate >= 0.85) scoreLevel = "表现优秀";
        else if (scoreRate >= 0.7) scoreLevel = "基础扎实";
        else if (scoreRate >= 0.6) scoreLevel = "及格边缘";
        else scoreLevel = "需要系统补强";

        List<String> wrongNums = new ArrayList<>();
        for (ObjectNode i : items) {
            if (!JsonUtil.boolOf(i, "isCorrect", false)) wrongNums.add(String.valueOf(JsonUtil.intOf(i, "number", 0)));
        }
        String title = JsonUtil.str(paper, "title");
        String summary;
        if (correctCount == totalCount) {
            summary = "本次《" + title + "》得分 " + fmt1(score) + "/" + fmt1(totalScore) + "（得分率 "
                    + (int) (scoreRate * 100) + "%），全部答对，整体表现优秀。建议继续用限时训练保持手感，并挑战下一套真题。";
        } else {
            List<String> weakNames = new ArrayList<>();
            for (int i = 0; i < weakDirections.size() && i < 2; i++) weakNames.add(JsonUtil.str(weakDirections.get(i), "name"));
            String weakNameStr = weakNames.isEmpty() ? "相关模块" : String.join("、", weakNames);
            summary = "本次《" + title + "》得分 " + fmt1(score) + "/" + fmt1(totalScore) + "（得分率 "
                    + (int) (scoreRate * 100) + "%），答对 " + correctCount + "/" + totalCount + " 题，处于「"
                    + scoreLevel + "」区间。错题集中在第 " + String.join("、", wrongNums) + " 题，薄弱方向为"
                    + weakNameStr + "。建议先回看错题解析与 AI 讲解，再按下方 3 天计划完成针对性补强。";
        }

        ObjectNode report = JsonUtil.obj();
        report.put("summary", summary);
        report.put("scoreLevel", scoreLevel);
        report.put("scoreRate", scoreRate);
        report.put("accuracy", accuracy);
        report.set("errorPoints", errorPoints);
        ArrayNode wpArr = report.putArray("weakPoints");
        for (int i = 0; i < weakPoints.size() && i < 8; i++) wpArr.add(weakPoints.get(i));
        ArrayNode wdArr = report.putArray("weakDirections");
        for (ObjectNode wd : weakDirections) wdArr.add(wd);
        report.set("recommendedVideos", recommendedVideos);
        report.set("suggestions", stringsToArray(suggestions));
        report.set("studyPlan", studyPlan);
        return report;
    }
}
