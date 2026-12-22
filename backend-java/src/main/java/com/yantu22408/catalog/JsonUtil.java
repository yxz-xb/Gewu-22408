package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.util.ArrayList;
import java.util.List;

/** JSON 小工具：沿用 Python 侧的 dict 风格访问，减少业务迁移成本。 */
public final class JsonUtil {

    private static final ObjectMapper MAPPER = new ObjectMapper();

    private JsonUtil() {}

    public static ObjectMapper mapper() {
        return MAPPER;
    }

    public static ObjectNode obj() {
        return MAPPER.createObjectNode();
    }

    public static ArrayNode arr() {
        return MAPPER.createArrayNode();
    }

    public static ObjectNode parseObject(String raw) {
        if (raw == null || raw.isBlank()) return null;
        try {
            JsonNode n = MAPPER.readTree(raw);
            return n instanceof ObjectNode o ? o : null;
        } catch (Exception e) {
            return null;
        }
    }

    public static JsonNode parse(String raw) {
        if (raw == null || raw.isBlank()) return null;
        try {
            return MAPPER.readTree(raw);
        } catch (Exception e) {
            return null;
        }
    }

    public static String write(JsonNode node) {
        try {
            return MAPPER.writeValueAsString(node);
        } catch (Exception e) {
            throw new IllegalStateException("JSON 序列化失败", e);
        }
    }

    public static ObjectNode toObject(Object value) {
        if (value == null) return null;
        if (value instanceof ObjectNode o) return o;
        return MAPPER.valueToTree(value);
    }

    public static ArrayNode toArray(Object value) {
        if (value == null) return MAPPER.createArrayNode();
        if (value instanceof ArrayNode a) return a;
        return MAPPER.valueToTree(value);
    }

    public static JsonNode node(Object value) {
        if (value instanceof JsonNode n) return n;
        return MAPPER.valueToTree(value);
    }

    public static String str(JsonNode node, String field, String def) {
        if (node == null) return def;
        JsonNode v = node.get(field);
        if (v == null || v.isNull()) return def;
        return v.isTextual() ? v.asText() : v.asText();
    }

    public static String str(JsonNode node, String field) {
        String v = str(node, field, "");
        return v == null ? "" : v;
    }

    public static int intOf(JsonNode node, String field, int def) {
        if (node == null) return def;
        JsonNode v = node.get(field);
        if (v == null || v.isNull()) return def;
        if (v.isNumber()) return v.asInt();
        try {
            return Integer.parseInt(v.asText().trim());
        } catch (Exception e) {
            return def;
        }
    }

    public static double doubleOf(JsonNode node, String field, double def) {
        if (node == null) return def;
        JsonNode v = node.get(field);
        if (v == null || v.isNull()) return def;
        if (v.isNumber()) return v.asDouble();
        try {
            return Double.parseDouble(v.asText().trim());
        } catch (Exception e) {
            return def;
        }
    }

    public static boolean boolOf(JsonNode node, String field, boolean def) {
        if (node == null) return def;
        JsonNode v = node.get(field);
        if (v == null || v.isNull()) return def;
        if (v.isBoolean()) return v.asBoolean();
        if (v.isNumber()) return v.asInt() != 0;
        String s = v.asText().trim().toLowerCase();
        if (s.isEmpty()) return def;
        return s.equals("true") || s.equals("1") || s.equals("yes") || s.equals("on");
    }

    public static ObjectNode objOf(JsonNode node, String field) {
        if (node == null) return null;
        JsonNode v = node.get(field);
        if (v instanceof ObjectNode o) return o;
        return null;
    }

    public static ObjectNode objOrEmpty(JsonNode node, String field) {
        ObjectNode o = objOf(node, field);
        return o == null ? obj() : o;
    }

    public static ArrayNode arrOf(JsonNode node, String field) {
        if (node == null) return null;
        JsonNode v = node.get(field);
        return v instanceof ArrayNode a ? a : null;
    }

    public static ArrayNode arrOrEmpty(JsonNode node, String field) {
        ArrayNode a = arrOf(node, field);
        return a == null ? arr() : a;
    }

    public static String textOf(JsonNode node) {
        if (node == null || node.isNull()) return "";
        return node.isTextual() ? node.asText() : node.asText();
    }

    public static ObjectNode copy(ObjectNode node) {
        return node == null ? null : node.deepCopy();
    }

    public static List<JsonNode> elements(JsonNode array) {
        List<JsonNode> out = new ArrayList<>();
        if (array != null && array.isArray()) array.forEach(out::add);
        return out;
    }
}
