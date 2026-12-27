package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** 内容管理补丁校验：字段白名单 + 类型/长度/范围校验（与历史行为保持一致）。 */
public final class ContentPatchValidator {

    public static final List<String> KINDS = List.of("school", "question", "video");
    private static final Set<String> DIFFICULTIES = Set.of("基础", "中等", "较难", "困难");
    private static final Set<String> QUESTION_TYPES = Set.of("single", "multi", "fill", "essay");

    private static final Map<String, Set<String>> ALLOWED = Map.of(
            "school", Set.of("name", "province", "city", "level", "tier", "program", "college", "score2026",
                    "scoreLines", "singleLine2026", "enrollCount", "ratio", "tags", "description",
                    "features", "website", "isFeatured", "exam", "code"),
            "question", Set.of("stem", "options", "answer", "explanation", "difficulty", "knowledgePoints",
                    "module", "section", "score", "videoId", "type", "acceptedAnswers", "scorePoints"),
            "video", Set.of("title", "instructor", "instructorTag", "difficulty", "durationMin", "durationLabel",
                    "summary", "description", "tags", "highlights", "rating", "learners")
    );

    private ContentPatchValidator() {}

    public static boolean isKind(String kind) {
        return KINDS.contains(kind);
    }

    public static ObjectNode validatePatch(String kind, JsonNode patch, boolean allowEmpty) {
        if (!ALLOWED.containsKey(kind)) throw ApiException.badRequest("不支持的内容类型");
        if (patch == null || patch.isNull()) patch = JsonUtil.obj();
        if (!patch.isObject()) throw ApiException.badRequest("patch 必须为对象");
        if (patch.size() == 0 && !allowEmpty) throw ApiException.badRequest("patch 不能为空");
        Iterator<String> names = patch.fieldNames();
        List<String> unknown = new ArrayList<>();
        while (names.hasNext()) {
            String k = names.next();
            boolean dynamicScore = "school".equals(kind) && k.matches("score\\d{4}");
            if (!ALLOWED.get(kind).contains(k) && !dynamicScore) unknown.add(k);
        }
        if (!unknown.isEmpty()) throw ApiException.badRequest("不允许修改的字段: " + String.join(", ", unknown));
        return switch (kind) {
            case "school" -> validateSchool((ObjectNode) patch);
            case "question" -> validateQuestion((ObjectNode) patch);
            default -> validateVideo((ObjectNode) patch);
        };
    }

    private static String checkStr(String field, JsonNode value, int maxLen, boolean allowEmpty) {
        if (value == null || !value.isTextual()) throw ApiException.badRequest("字段 " + field + " 必须为字符串");
        String s = value.asText();
        if (s.length() > maxLen) throw ApiException.badRequest("字段 " + field + " 长度不能超过 " + maxLen);
        if (!allowEmpty && s.trim().isEmpty()) throw ApiException.badRequest("字段 " + field + " 不能为空");
        return s;
    }

    private static String checkStr(String field, JsonNode value, int maxLen) {
        return checkStr(field, value, maxLen, true);
    }

    private static int checkInt(String field, JsonNode value, int lo, int hi) {
        if (value == null || value.isBoolean() || !value.isNumber()) {
            throw ApiException.badRequest("字段 " + field + " 必须为整数");
        }
        if (value.isFloatingPointNumber() && !value.isIntegralNumber()) {
            double d = value.asDouble();
            if (d != Math.rint(d)) throw ApiException.badRequest("字段 " + field + " 必须为整数");
        }
        int iv = value.asInt();
        if (iv < lo || iv > hi) throw ApiException.badRequest("字段 " + field + " 需在 " + lo + "—" + hi + " 之间");
        return iv;
    }

    private static JsonNode checkNum(String field, JsonNode value, double lo, double hi) {
        if (value == null || value.isBoolean() || !value.isNumber()) {
            throw ApiException.badRequest("字段 " + field + " 必须为数字");
        }
        double d = value.asDouble();
        if (d < lo || d > hi) throw ApiException.badRequest("字段 " + field + " 需在 " + fmt(lo) + "—" + fmt(hi) + " 之间");
        if (value.isIntegralNumber()) return value.deepCopy();
        return value.deepCopy();
    }

    private static String fmt(double v) {
        return v == Math.rint(v) ? String.valueOf((long) v) : String.valueOf(v);
    }

    private static ArrayNode checkStrList(String field, JsonNode value, int maxItems, int maxLen) {
        if (value == null || !value.isArray()) throw ApiException.badRequest("字段 " + field + " 必须为字符串数组");
        ArrayNode arr = (ArrayNode) value;
        if (arr.size() > maxItems) throw ApiException.badRequest("字段 " + field + " 最多 " + maxItems + " 项");
        ArrayNode out = JsonUtil.arr();
        for (JsonNode it : arr) {
            if (!it.isTextual()) throw ApiException.badRequest("字段 " + field + " 的每一项都必须为字符串");
            if (it.asText().length() > maxLen) throw ApiException.badRequest("字段 " + field + " 单项长度不能超过 " + maxLen);
            out.add(it.asText());
        }
        return out;
    }

    private static ObjectNode validateSchool(ObjectNode patch) {
        ObjectNode out = JsonUtil.obj();
        Iterator<Map.Entry<String, JsonNode>> it = patch.fields();
        while (it.hasNext()) {
            var e = it.next();
            String k = e.getKey();
            JsonNode v = e.getValue();
            switch (k) {
                case "name" -> out.put(k, checkStr(k, v, 60, false));
                case "province", "city", "level", "exam", "code" -> out.put(k, checkStr(k, v, 40));
                case "program", "college", "tier" -> out.put(k, checkStr(k, v, 80));
                case "description" -> out.put(k, checkStr(k, v, 2000));
                case "website" -> out.put(k, checkStr(k, v, 300));
                case "score2026" -> out.put(k, checkInt(k, v, 0, 500));
                case "enrollCount" -> out.put(k, checkInt(k, v, 0, 5000));
                case "isFeatured" -> {
                    if (v == null || !v.isBoolean()) throw ApiException.badRequest("字段 isFeatured 必须为布尔值");
                    out.put(k, v.asBoolean());
                }
                case "tags" -> out.set(k, checkStrList(k, v, 12, 40));
                case "features" -> out.set(k, checkStrList(k, v, 20, 200));
                case "ratio" -> {
                    if (v != null && v.isTextual()) out.put(k, checkStr(k, v, 20));
                    else out.set(k, checkNum(k, v, 0, 100));
                }
                case "scoreLines" -> {
                    if (v == null || !v.isArray() || v.size() > 12) {
                        throw ApiException.badRequest("字段 scoreLines 必须为不超过 12 项的数组");
                    }
                    ArrayNode rows = JsonUtil.arr();
                    for (JsonNode row : v) {
                        if (!row.isObject()) throw ApiException.badRequest("字段 scoreLines 的每一项必须为对象");
                        ObjectNode r = rows.addObject();
                        r.put("year", checkInt("scoreLines.year", row.get("year"), 2000, 2100));
                        r.set("score", checkNum("scoreLines.score", row.get("score"), 0, 500));
                    }
                    out.set(k, rows);
                }
                case "singleLine2026" -> {
                    if (v == null || !v.isObject()) throw ApiException.badRequest("字段 singleLine2026 必须为对象");
                    if (v.size() > 12) throw ApiException.badRequest("字段 singleLine2026 最多 12 项");
                    ObjectNode clean = JsonUtil.obj();
                    Iterator<Map.Entry<String, JsonNode>> sit = v.fields();
                    while (sit.hasNext()) {
                        var se = sit.next();
                        if (se.getKey().length() > 20) throw ApiException.badRequest("字段 singleLine2026 的键名不合法");
                        clean.put(se.getKey(), checkInt("singleLine2026." + se.getKey(), se.getValue(), 0, 300));
                    }
                    out.set(k, clean);
                }
                default -> {
                    if (k.matches("score\\d{4}")) out.put(k, checkInt(k, v, 0, 500));
                    else throw ApiException.badRequest("不允许修改的字段: " + k);
                }
            }
        }
        return out;
    }

    private static ObjectNode validateQuestion(ObjectNode patch) {
        ObjectNode out = JsonUtil.obj();
        Iterator<Map.Entry<String, JsonNode>> it = patch.fields();
        while (it.hasNext()) {
            var e = it.next();
            String k = e.getKey();
            JsonNode v = e.getValue();
            switch (k) {
                case "stem" -> out.put(k, checkStr(k, v, 6000));
                case "module", "section" -> out.put(k, checkStr(k, v, 80));
                case "videoId" -> out.put(k, checkStr(k, v, 100));
                case "difficulty" -> {
                    String s = checkStr(k, v, 10);
                    if (!DIFFICULTIES.contains(s)) throw ApiException.badRequest("字段 difficulty 仅支持 基础 / 中等 / 较难 / 困难");
                    out.put(k, s);
                }
                case "type" -> {
                    String s = checkStr(k, v, 16);
                    if (!QUESTION_TYPES.contains(s)) throw ApiException.badRequest("字段 type 仅支持 single / multi / fill / essay");
                    out.put(k, s);
                }
                case "score" -> out.set(k, checkNum(k, v, 0, 100));
                case "answer" -> {
                    if (v == null || v.isBoolean() || !(v.isTextual() || v.isNumber())) {
                        throw ApiException.badRequest("字段 answer 必须为字符串或数字");
                    }
                    if (v.isTextual() && v.asText().length() > 2000) {
                        throw ApiException.badRequest("字段 answer 长度不能超过 2000");
                    }
                    out.set(k, v.deepCopy());
                }
                case "acceptedAnswers" -> out.set(k, checkStrList(k, v, 10, 500));
                case "scorePoints" -> out.set(k, checkStrList(k, v, 20, 200));
                case "knowledgePoints" -> out.set(k, checkStrList(k, v, 20, 40));
                case "options" -> {
                    if (v == null || !v.isArray() || v.size() > 12) {
                        throw ApiException.badRequest("字段 options 必须为不超过 12 项的数组");
                    }
                    ArrayNode opts = JsonUtil.arr();
                    for (JsonNode o : v) {
                        if (!o.isObject()) throw ApiException.badRequest("字段 options 的每一项必须为对象");
                        ObjectNode item = opts.addObject();
                        item.put("key", checkStr("options.key", o.get("key"), 8, false));
                        item.put("text", checkStr("options.text", o.get("text"), 2000));
                    }
                    out.set(k, opts);
                }
                case "explanation" -> {
                    if (v == null || !v.isObject()) throw ApiException.badRequest("字段 explanation 必须为对象");
                    ObjectNode exp = JsonUtil.obj();
                    Iterator<Map.Entry<String, JsonNode>> eit = v.fields();
                    while (eit.hasNext()) {
                        var ee = eit.next();
                        if (ee.getKey().length() > 40) throw ApiException.badRequest("字段 explanation 的键名不合法");
                        exp.put(ee.getKey(), checkStr("explanation." + ee.getKey(), ee.getValue(), 4000));
                    }
                    if (JsonUtil.write(exp).length() > 16000) {
                        throw ApiException.badRequest("字段 explanation 总大小不能超过 16000 字符");
                    }
                    out.set(k, exp);
                }
                default -> throw ApiException.badRequest("不允许修改的字段: " + k);
            }
        }
        return out;
    }

    private static ObjectNode validateVideo(ObjectNode patch) {
        ObjectNode out = JsonUtil.obj();
        Iterator<Map.Entry<String, JsonNode>> it = patch.fields();
        while (it.hasNext()) {
            var e = it.next();
            String k = e.getKey();
            JsonNode v = e.getValue();
            switch (k) {
                case "title" -> out.put(k, checkStr(k, v, 120, false));
                case "instructor", "instructorTag", "durationLabel" -> out.put(k, checkStr(k, v, 40));
                case "difficulty" -> {
                    String s = checkStr(k, v, 10);
                    if (!DIFFICULTIES.contains(s)) throw ApiException.badRequest("字段 difficulty 仅支持 基础 / 中等 / 较难 / 困难");
                    out.put(k, s);
                }
                case "durationMin" -> out.put(k, checkInt(k, v, 0, 600));
                case "learners" -> out.put(k, checkInt(k, v, 0, 10_000_000));
                case "rating" -> out.set(k, checkNum(k, v, 0, 10));
                case "summary" -> out.put(k, checkStr(k, v, 2000));
                case "description" -> out.put(k, checkStr(k, v, 8000));
                case "tags" -> out.set(k, checkStrList(k, v, 12, 40));
                case "highlights" -> out.set(k, checkStrList(k, v, 20, 200));
                default -> throw ApiException.badRequest("不允许修改的字段: " + k);
            }
        }
        return out;
    }
}
