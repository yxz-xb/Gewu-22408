package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.context.annotation.Lazy;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** 内容管理覆盖层与审计：在只读内容目录之上叠加管理员补丁，写入 Redis 并异步落 MySQL。 */
@Service
public class ContentService {

    private final RedisStore store;
    private final PersistenceService persistence;
    private final DbService db;
    private final AppProps props;
    private final AiClient aiClient;

    public ContentService(RedisStore store, PersistenceService persistence, DbService db, AppProps props,
                          @Lazy AiClient aiClient) {
        this.store = store;
        this.persistence = persistence;
        this.db = db;
        this.props = props;
        this.aiClient = aiClient;
    }

    private static String key(String kind) {
        return "content:override:" + kind;
    }

    /** 读取某类覆盖记录（优先 Redis，缺失时从 MySQL 回填）。 */
    public Map<String, ObjectNode> loadKind(String kind) {
        String redisKey = key(kind);
        if (store.hLen(redisKey) == 0 && props.mysqlActive()) {
            String marker = redisKey + ":hydrated";
            if (store.get(marker) == null) {
                try {
                    for (String raw : db.docsList("_global", "override", 0)) {
                        ObjectNode rec = JsonUtil.parseObject(raw);
                        if (rec != null && kind.equals(JsonUtil.str(rec, "kind"))) {
                            String targetId = JsonUtil.str(rec, "targetId");
                            if (!targetId.isEmpty()) store.hPutJson(redisKey, targetId, rec);
                        }
                    }
                    store.setEx(marker, "1", 1800);
                } catch (Exception ignored) {
                    // ignore
                }
            }
        }
        return store.hGetAllJson(redisKey);
    }

    public ObjectNode getOverride(String kind, String targetId) {
        ObjectNode local = store.hGetJson(key(kind), targetId);
        if (local != null) return local;
        if (store.hLen(key(kind)) == 0) return loadKind(kind).get(targetId);
        return null;
    }

    public List<ObjectNode> listOverrides(String kind) {
        List<String> kinds = (kind != null && ContentPatchValidator.isKind(kind)) ? List.of(kind) : ContentPatchValidator.KINDS;
        List<ObjectNode> out = new ArrayList<>();
        for (String k : kinds) {
            for (ObjectNode row : loadKind(k).values()) {
                ObjectNode item = JsonUtil.obj();
                item.put("kind", JsonUtil.str(row, "kind", k));
                item.put("targetId", JsonUtil.str(row, "targetId"));
                item.set("patch", JsonUtil.objOrEmpty(row, "patch"));
                item.put("deleted", JsonUtil.boolOf(row, "deleted", false));
                item.put("updatedBy", JsonUtil.str(row, "updatedBy"));
                item.put("updatedAt", JsonUtil.str(row, "updatedAt"));
                out.add(item);
            }
        }
        out.sort((a, b) -> JsonUtil.str(b, "updatedAt").compareTo(JsonUtil.str(a, "updatedAt")));
        return out;
    }

    public ObjectNode saveOverride(String kind, String targetId, JsonNode patch, boolean deleted, ObjectNode actor) {
        ObjectNode cleanPatch = ContentPatchValidator.validatePatch(kind, patch, deleted);
        String ts = TimeUtil.nowIso();
        ObjectNode record = JsonUtil.obj();
        record.put("kind", kind);
        record.put("targetId", targetId);
        record.set("patch", cleanPatch);
        record.put("deleted", deleted);
        record.put("updatedBy", actor == null ? "" : JsonUtil.str(actor, "id"));
        record.put("updatedAt", ts);
        store.hPutJson(key(kind), targetId, record);
        persistence.persistDoc("_global", "override", kind + ":" + targetId, record, ts);
        aiClient.ragInvalidateAsync();
        return record;
    }

    public void resetOverride(String kind, String targetId) {
        store.hDel(key(kind), targetId);
        persistence.deleteDoc("_global", "override", kind + ":" + targetId);
        aiClient.ragInvalidateAsync();
    }

    // ---------------------------------------------------------------- merge helpers

    public static ObjectNode merge(JsonNode base, ObjectNode record) {
        if (base == null) return null;
        ObjectNode out = base.isObject() ? ((ObjectNode) base).deepCopy() : JsonUtil.toObject(base);
        if (record == null) return out;
        if (JsonUtil.boolOf(record, "deleted", false)) return null;
        ObjectNode patch = JsonUtil.objOf(record, "patch");
        if (patch != null) {
            Iterator<Map.Entry<String, JsonNode>> it = patch.fields();
            while (it.hasNext()) {
                var e = it.next();
                out.set(e.getKey(), e.getValue().deepCopy());
            }
        }
        out.put("hasOverride", true);
        out.put("overrideUpdatedAt", JsonUtil.str(record, "updatedAt"));
        return out;
    }

    public ObjectNode applySchool(JsonNode school) {
        if (school == null) return null;
        ObjectNode rec = getOverride("school", JsonUtil.str(school, "id"));
        return merge(school, rec);
    }

    public ObjectNode applyVideo(JsonNode video) {
        if (video == null) return null;
        ObjectNode rec = getOverride("video", JsonUtil.str(video, "id"));
        return merge(video, rec);
    }

    public ObjectNode applyPaper(JsonNode paper) {
        if (paper == null) return null;
        ObjectNode out = ((ObjectNode) paper).deepCopy();
        JsonNode questionsNode = out.get("questions");
        if (questionsNode == null || !questionsNode.isArray()) return out;
        Map<String, ObjectNode> data = loadKind("question");
        if (data.isEmpty()) return out;
        String pid = JsonUtil.str(out, "id");
        String prefix = pid + ":";
        ArrayNode newQuestions = JsonUtil.arr();
        boolean changed = false;
        for (JsonNode q : questionsNode) {
            String qid = JsonUtil.str(q, "id");
            ObjectNode rec = data.get(prefix + qid);
            if (rec == null) rec = data.get(qid);
            if (rec == null) {
                newQuestions.add(q.deepCopy());
                continue;
            }
            changed = true;
            ObjectNode merged = merge(q, rec);
            if (merged != null) newQuestions.add(merged);
        }
        if (!changed) return out;
        out.set("questions", newQuestions);
        out.put("questionCount", newQuestions.size());
        out.put("hasOverride", true);
        return out;
    }

    // ---------------------------------------------------------------- audit

    public ObjectNode recordAudit(ObjectNode actor, String action, String targetKind, String targetId, ObjectNode detail) {
        ObjectNode entry = JsonUtil.obj();
        entry.put("actorId", actor == null ? "" : JsonUtil.str(actor, "id"));
        entry.put("actorName", actor == null ? "" : JsonUtil.str(actor, "name"));
        entry.put("action", action);
        entry.put("targetKind", targetKind);
        entry.put("targetId", targetId);
        entry.set("detail", detail == null ? JsonUtil.obj() : detail);
        String ts = TimeUtil.nowIso();
        entry.put("createdAt", ts);
        try {
            store.lPush("admin:audit", JsonUtil.write(entry));
            store.lTrim("admin:audit", 0, 499);
        } catch (Exception ignored) {
            // ignore
        }
        persistence.persistDoc("_global", "audit", "audit:" + TimeUtil.newId("a", 12), entry, ts);
        return entry;
    }

    public List<ObjectNode> listAudit(int limit) {
        int n = Math.max(1, Math.min(limit, 300));
        List<ObjectNode> rows = store.lRangeJson("admin:audit", 0, n - 1);
        if (rows.isEmpty() && props.mysqlActive()) {
            try {
                for (String raw : db.docsByKind("audit", n)) {
                    ObjectNode e = JsonUtil.parseObject(raw);
                    if (e != null) rows.add(e);
                }
            } catch (Exception ignored) {
                // ignore
            }
        }
        return rows.size() > n ? rows.subList(0, n) : rows;
    }
}
