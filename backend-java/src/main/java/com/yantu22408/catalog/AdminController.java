package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** 管理后台：RBAC、内容覆盖、审计日志、RAG 运维、补偿同步与可观测性。 */
@RestController
@RequestMapping("/api/admin")
public class AdminController {

    private final AuthService auth;
    private final LearningService learning;
    private final CatalogService catalog;
    private final ContentService content;
    private final PersistenceService persistence;
    private final MetricsService metrics;
    private final RedisStore store;
    private final DbService db;
    private final AiClient aiClient;
    private final AuthController authController;
    private final CatalogSyncService catalogSync;

    public AdminController(AuthService auth, LearningService learning, CatalogService catalog, ContentService content,
                           PersistenceService persistence, MetricsService metrics, RedisStore store, DbService db,
                           AiClient aiClient, AuthController authController, CatalogSyncService catalogSync) {
        this.auth = auth;
        this.learning = learning;
        this.catalog = catalog;
        this.content = content;
        this.persistence = persistence;
        this.metrics = metrics;
        this.store = store;
        this.db = db;
        this.aiClient = aiClient;
        this.authController = authController;
        this.catalogSync = catalogSync;
    }

    // ---------------------------------------------------------------- overview

    @GetMapping("/overview")
    public ObjectNode overview(@AdminUser ObjectNode admin) {
        Set<String> indexIds = store.sMembers("users:index");
        int adminCount = 0;
        for (String uid : indexIds) {
            ObjectNode u = auth.loadUser(uid);
            if (u != null && "admin".equals(JsonUtil.str(u, "role"))) adminCount++;
        }
        boolean mysqlConnected = db.available();
        ObjectNode counts = mysqlConnected ? db.tableCounts() : JsonUtil.obj();
        List<ObjectNode> overrides = content.listOverrides(null);
        Map<String, Integer> byKind = new LinkedHashMap<>();
        for (ObjectNode o : overrides) byKind.merge(JsonUtil.str(o, "kind"), 1, Integer::sum);
        ObjectNode snap = metrics.snapshot();

        ObjectNode users = JsonUtil.obj();
        int dbUsers = JsonUtil.intOf(counts, "users", 0);
        users.put("total", dbUsers > 0 ? dbUsers : indexIds.size());
        users.put("admins", adminCount);

        ObjectNode data = JsonUtil.obj();
        data.set("mysql", counts);
        ObjectNode redis = data.putObject("redis");
        int notes = 0, vocab = 0;
        int i = 0;
        for (String uid : indexIds) {
            if (i++ >= 200) break;
            notes += (int) store.hLen("u:" + uid + ":notes");
            vocab += (int) store.hLen("u:" + uid + ":vocab");
        }
        redis.put("notes", notes);
        redis.put("vocab", vocab);
        data.set("sync", persistence.outboxStats());

        ObjectNode contentOut = JsonUtil.obj();
        contentOut.put("overrides", overrides.size());
        ObjectNode bk = contentOut.putObject("byKind");
        byKind.forEach(bk::put);

        ObjectNode aiOverview = null;
        try {
            aiOverview = aiClient.getJson("/internal/ai/overview");
        } catch (Exception ignored) {
            // AI 服务不可用时管理后台仍可访问
        }
        ObjectNode rag = JsonUtil.obj();
        rag.put("built", false);
        rag.put("docs", 0);
        rag.put("dim", 0);
        rag.set("byType", JsonUtil.obj());
        ObjectNode ai = JsonUtil.obj();
        ai.put("calls", 0);
        ai.put("ok", 0);
        ai.put("fallbacks", 0);
        ai.put("avgLatencyMs", 0);
        if (aiOverview != null) {
            if (aiOverview.has("rag") && aiOverview.get("rag").isObject()) rag = (ObjectNode) aiOverview.get("rag").deepCopy();
            if (aiOverview.has("ai") && aiOverview.get("ai").isObject()) ai = (ObjectNode) aiOverview.get("ai").deepCopy();
        }

        ObjectNode metricsOut = JsonUtil.obj();
        metricsOut.set("counters", snap.path("counters").deepCopy());
        ArrayNode routes = metricsOut.putArray("routes");
        JsonNode allRoutes = snap.path("routes");
        for (int r = 0; r < allRoutes.size() && r < 12; r++) routes.add(allRoutes.get(r));
        metricsOut.put("uptimeSec", snap.path("uptimeSec").asDouble());

        ObjectNode out = JsonUtil.obj();
        out.set("users", users);
        out.set("data", data);
        out.set("content", contentOut);
        out.set("rag", rag);
        out.set("ai", ai);
        out.set("mysql", db.status());
        out.set("metrics", metricsOut);
        out.set("webVitals", authController.webVitalsSummary());
        ArrayNode audit = out.putArray("recentAudit");
        for (ObjectNode a : content.listAudit(8)) audit.add(a);
        return out;
    }

    // ---------------------------------------------------------------- users & roles

    @GetMapping("/users")
    public ObjectNode users(@RequestParam(defaultValue = "") String q,
                            @RequestParam(defaultValue = "") String role,
                            @RequestParam(defaultValue = "100") int limit,
                            @AdminUser ObjectNode admin) {
        int lim = Math.max(1, Math.min(limit, 200));
        List<ObjectNode> rows = new ArrayList<>();
        if (db.available()) {
            try {
                rows.addAll(db.userList(q.trim(), role.trim(), lim));
            } catch (Exception ignored) {
                // fallback to Redis
            }
        }
        if (rows.isEmpty()) {
            List<String> ids = new ArrayList<>(store.sMembers("users:index"));
            ids.sort(String::compareTo);
            String kw = q.trim().toLowerCase();
            for (String uid : ids) {
                ObjectNode u = auth.loadUser(uid);
                if (u == null) continue;
                String hay = (JsonUtil.str(u, "studentId") + " " + JsonUtil.str(u, "name") + " "
                        + JsonUtil.str(u, "school")).toLowerCase();
                if (!kw.isEmpty() && !hay.contains(kw)) continue;
                String r = JsonUtil.str(u, "role");
                if (!role.isEmpty() && !role.equals(r.isEmpty() ? "user" : r)) continue;
                rows.add(brief(u));
                if (rows.size() >= lim) break;
            }
        }
        ArrayNode items = JsonUtil.arr();
        for (int i = 0; i < rows.size() && i < lim; i++) {
            ObjectNode r = rows.get(i);
            String uid = JsonUtil.str(r, "id");
            ObjectNode stats = r.putObject("stats");
            stats.put("notes", store.hLen("u:" + uid + ":notes"));
            stats.put("vocab", store.hLen("u:" + uid + ":vocab"));
            items.add(r);
        }
        ObjectNode out = JsonUtil.obj();
        out.set("items", items);
        out.put("total", items.size());
        return out;
    }

    private ObjectNode brief(ObjectNode user) {
        ObjectNode out = JsonUtil.obj();
        out.put("id", JsonUtil.str(user, "id"));
        out.put("studentId", JsonUtil.str(user, "studentId"));
        out.put("name", JsonUtil.str(user, "name"));
        out.put("school", JsonUtil.str(user, "school"));
        out.put("email", JsonUtil.str(user, "email"));
        String role = JsonUtil.str(user, "role");
        out.put("role", role.isEmpty() ? "user" : role);
        out.put("isDemo", JsonUtil.boolOf(user, "isDemo", false));
        out.put("createdAt", JsonUtil.str(user, "createdAt"));
        out.put("updatedAt", JsonUtil.str(user, "updatedAt"));
        out.put("targetSchoolName", JsonUtil.str(user, "targetSchoolName"));
        return out;
    }

    @PatchMapping("/users/{uid}")
    public ObjectNode setRole(@PathVariable String uid, @RequestBody ObjectNode body, @AdminUser ObjectNode admin) {
        String role = JsonUtil.str(body, "role").trim();
        if (!List.of("admin", "user").contains(role)) throw ApiException.badRequest("role 仅支持 admin / user");
        if (uid.equals(JsonUtil.str(admin, "id")) && !"admin".equals(role)) {
            throw ApiException.badRequest("不能取消自己的管理员权限");
        }
        ObjectNode target = auth.loadUser(uid);
        if (target == null) throw ApiException.notFound("用户不存在");
        String before = JsonUtil.str(target, "role");
        if (before.isEmpty()) before = "user";
        if (before.equals(role)) {
            ObjectNode out = JsonUtil.obj();
            out.set("user", auth.publicUser(target));
            out.put("changed", false);
            return out;
        }
        target.put("role", role);
        target.put("updatedAt", TimeUtil.nowIso());
        auth.saveUser(target);
        ObjectNode detail = JsonUtil.obj();
        detail.put("before", before);
        detail.put("after", role);
        content.recordAudit(admin, "user.role.update", "user", uid, detail);
        ObjectNode out = JsonUtil.obj();
        out.set("user", auth.publicUser(target));
        out.put("changed", true);
        return out;
    }

    // ---------------------------------------------------------------- content overrides

    @GetMapping("/papers/{paperId}")
    public ObjectNode adminPaperDetail(@PathVariable String paperId, @AdminUser ObjectNode admin) {
        ObjectNode merged = catalog.paperFull(paperId);
        String prefix = paperId + ":";
        Map<String, ObjectNode> qOverrides = new LinkedHashMap<>();
        for (ObjectNode o : content.listOverrides("question")) {
            String tid = JsonUtil.str(o, "targetId");
            if (tid.startsWith(prefix)) qOverrides.put(tid.substring(prefix.length()), o);
        }
        for (JsonNode q : merged.path("questions")) {
            if (q instanceof ObjectNode qo) {
                String qid = JsonUtil.str(qo, "id");
                qo.put("hasOverride", qOverrides.containsKey(qid));
                if (qOverrides.containsKey(qid)) qo.set("override", qOverrides.get(qid).deepCopy());
                else qo.putNull("override");
            }
        }
        return merged;
    }

    @GetMapping("/overrides")
    public ObjectNode overrides(@RequestParam(required = false) String kind, @AdminUser ObjectNode admin) {
        if (kind != null && !kind.isEmpty() && !ContentPatchValidator.isKind(kind)) {
            throw ApiException.badRequest("kind 仅支持 school / question / video");
        }
        List<ObjectNode> items = content.listOverrides(kind == null || kind.isEmpty() ? null : kind);
        ObjectNode out = JsonUtil.obj();
        ArrayNode arr = out.putArray("items");
        for (ObjectNode o : items) arr.add(o);
        out.put("total", items.size());
        return out;
    }

    @GetMapping("/audit-logs")
    public ObjectNode auditLogs(@RequestParam(defaultValue = "100") int limit, @AdminUser ObjectNode admin) {
        List<ObjectNode> items = content.listAudit(limit);
        ObjectNode out = JsonUtil.obj();
        ArrayNode arr = out.putArray("items");
        for (ObjectNode o : items) arr.add(o);
        out.put("total", items.size());
        return out;
    }

    private static ObjectNode patchFrom(ObjectNode body) {
        ObjectNode patch = body == null ? null : JsonUtil.objOf(body, "patch");
        return patch == null ? JsonUtil.obj() : patch;
    }

    private static boolean deletedFrom(ObjectNode body) {
        return body != null && JsonUtil.boolOf(body, "deleted", false);
    }

    @PatchMapping("/schools/{schoolId}")
    public ObjectNode patchSchool(@PathVariable String schoolId, @RequestBody(required = false) ObjectNode body,
                                  @AdminUser ObjectNode admin) {
        ObjectNode patch = patchFrom(body);
        boolean deleted = deletedFrom(body);
        if (patch.size() == 0 && !deleted) throw ApiException.badRequest("patch 不能为空");
        ObjectNode raw = catalog.rawSchool(schoolId);
        ObjectNode rec = content.saveOverride("school", schoolId, patch, deleted, admin);
        ObjectNode merged = content.applySchool(raw);
        ObjectNode detail = JsonUtil.obj();
        detail.set("patch", rec.path("patch").deepCopy());
        detail.put("deleted", deleted);
        content.recordAudit(admin, deleted ? "content.delete" : "content.update", "school", schoolId, detail);
        ObjectNode out = JsonUtil.obj();
        if (merged != null) out.set("school", merged);
        else out.putNull("school");
        out.set("override", rec);
        return out;
    }

    @DeleteMapping("/schools/{schoolId}/override")
    public ObjectNode resetSchool(@PathVariable String schoolId, @AdminUser ObjectNode admin) {
        content.resetOverride("school", schoolId);
        content.recordAudit(admin, "content.reset", "school", schoolId, JsonUtil.obj());
        ObjectNode out = JsonUtil.obj();
        out.put("reset", true);
        out.put("schoolId", schoolId);
        return out;
    }

    @PatchMapping("/papers/{paperId}/questions/{questionId}")
    public ObjectNode patchQuestion(@PathVariable String paperId, @PathVariable String questionId,
                                    @RequestBody(required = false) ObjectNode body, @AdminUser ObjectNode admin) {
        ObjectNode patch = patchFrom(body);
        boolean deleted = deletedFrom(body);
        if (patch.size() == 0 && !deleted) throw ApiException.badRequest("patch 不能为空");
        ObjectNode raw = catalog.rawPaperFull(paperId);
        boolean exists = false;
        for (JsonNode q : raw.path("questions")) {
            if (questionId.equals(JsonUtil.str(q, "id"))) {
                exists = true;
                break;
            }
        }
        if (!exists) throw ApiException.notFound("题目不存在");
        String targetId = paperId + ":" + questionId;
        ObjectNode rec = content.saveOverride("question", targetId, patch, deleted, admin);
        ObjectNode mergedPaper = content.applyPaper(raw);
        ObjectNode mergedQ = null;
        if (mergedPaper != null) {
            for (JsonNode q : mergedPaper.path("questions")) {
                if (questionId.equals(JsonUtil.str(q, "id"))) {
                    mergedQ = (ObjectNode) q;
                    break;
                }
            }
        }
        ObjectNode detail = JsonUtil.obj();
        detail.set("patch", rec.path("patch").deepCopy());
        detail.put("deleted", deleted);
        content.recordAudit(admin, deleted ? "content.delete" : "content.update", "question", targetId, detail);
        ObjectNode out = JsonUtil.obj();
        if (mergedQ != null) out.set("question", mergedQ);
        else out.putNull("question");
        out.set("override", rec);
        out.put("paperId", paperId);
        return out;
    }

    @DeleteMapping("/papers/{paperId}/questions/{questionId}/override")
    public ObjectNode resetQuestion(@PathVariable String paperId, @PathVariable String questionId,
                                    @AdminUser ObjectNode admin) {
        String targetId = paperId + ":" + questionId;
        content.resetOverride("question", targetId);
        content.recordAudit(admin, "content.reset", "question", targetId, JsonUtil.obj());
        ObjectNode out = JsonUtil.obj();
        out.put("reset", true);
        out.put("targetId", targetId);
        return out;
    }

    @PatchMapping("/videos/{videoId}")
    public ObjectNode patchVideo(@PathVariable String videoId, @RequestBody(required = false) ObjectNode body,
                                 @AdminUser ObjectNode admin) {
        ObjectNode patch = patchFrom(body);
        boolean deleted = deletedFrom(body);
        if (patch.size() == 0 && !deleted) throw ApiException.badRequest("patch 不能为空");
        ObjectNode raw = catalog.rawVideo(videoId);
        ObjectNode rec = content.saveOverride("video", videoId, patch, deleted, admin);
        ObjectNode merged = content.applyVideo(raw);
        ObjectNode detail = JsonUtil.obj();
        detail.set("patch", rec.path("patch").deepCopy());
        detail.put("deleted", deleted);
        content.recordAudit(admin, deleted ? "content.delete" : "content.update", "video", videoId, detail);
        ObjectNode out = JsonUtil.obj();
        if (merged != null) out.set("video", merged);
        else out.putNull("video");
        out.set("override", rec);
        return out;
    }

    @DeleteMapping("/videos/{videoId}/override")
    public ObjectNode resetVideo(@PathVariable String videoId, @AdminUser ObjectNode admin) {
        content.resetOverride("video", videoId);
        content.recordAudit(admin, "content.reset", "video", videoId, JsonUtil.obj());
        ObjectNode out = JsonUtil.obj();
        out.put("reset", true);
        out.put("videoId", videoId);
        return out;
    }

    // ---------------------------------------------------------------- catalog auto sync

    @GetMapping("/catalog/sync/status")
    public ObjectNode catalogSyncStatus(@AdminUser ObjectNode admin) {
        return catalogSync.status();
    }

    @PostMapping("/catalog/sync")
    public ObjectNode catalogSync(@RequestParam(required = false) String kind, @AdminUser ObjectNode admin) {
        ObjectNode res;
        if (kind != null && !kind.isBlank()) {
            res = catalogSync.syncKind(kind.trim());
            recordSyncAudit(admin, kind.trim(), res);
        } else {
            res = catalogSync.syncAll();
            for (String k : CatalogSyncService.KINDS) {
                JsonNode r = res.path("results").path(k);
                if (r.isObject()) recordSyncAudit(admin, k, (ObjectNode) r);
            }
        }
        return res;
    }

    private void recordSyncAudit(ObjectNode admin, String kind, ObjectNode res) {
        ObjectNode detail = JsonUtil.obj();
        detail.put("kind", kind);
        detail.put("result", JsonUtil.str(res, "result"));
        detail.put("updated", JsonUtil.boolOf(res, "updated", false));
        detail.put("currentYear", JsonUtil.intOf(res, "currentYear", 0));
        content.recordAudit(admin, "content.catalog_sync", "catalog", kind, detail);
    }

    @GetMapping("/videos/sync/status")
    public ObjectNode videoSyncStatus(@AdminUser ObjectNode admin) {
        return catalogSync.statusKind("videos");
    }

    @PostMapping("/videos/sync")
    public ObjectNode videoSync(@AdminUser ObjectNode admin) {
        ObjectNode res = catalogSync.syncKind("videos");
        recordSyncAudit(admin, "videos", res);
        return res;
    }

    // ---------------------------------------------------------------- rag / sync / observability

    @PostMapping("/rag/rebuild")
    public ObjectNode ragRebuild(@AdminUser ObjectNode admin) {
        ObjectNode res = aiClient.postJson("/internal/ai/rag/rebuild", JsonUtil.obj(), 120);
        ObjectNode stats = JsonUtil.objOrEmpty(res, "stats");
        ObjectNode detail = JsonUtil.obj();
        detail.put("docs", JsonUtil.intOf(stats, "docs", 0));
        content.recordAudit(admin, "rag.rebuild", "rag", "index", detail);
        ObjectNode out = JsonUtil.obj();
        out.set("stats", stats);
        return out;
    }

    @GetMapping("/rag/query")
    public ObjectNode ragQuery(@RequestParam String q, @RequestParam(defaultValue = "5") int k,
                               @AdminUser ObjectNode admin) {
        int kk = Math.max(1, Math.min(k, 10));
        return aiClient.getJson("/internal/ai/rag/query", "q", q, "k", String.valueOf(kk));
    }

    @PostMapping("/rag/eval")
    public ObjectNode ragEval(@AdminUser ObjectNode admin) {
        ObjectNode report = aiClient.postJson("/internal/ai/rag/eval", JsonUtil.obj(), 180);
        ObjectNode summary = report.deepCopy();
        summary.remove("rows");
        content.recordAudit(admin, "rag.eval", "rag", "default", summary);
        return report;
    }

    @PostMapping("/sync/flush")
    public ObjectNode syncFlush(@AdminUser ObjectNode admin) {
        ObjectNode result = persistence.flushOutbox(50);
        content.recordAudit(admin, "sync.flush", "sync", "outbox", result);
        ObjectNode out = JsonUtil.obj();
        out.set("result", result);
        out.set("stats", persistence.outboxStats());
        return out;
    }

    @GetMapping("/web-vitals")
    public ObjectNode webVitals(@AdminUser ObjectNode admin) {
        ObjectNode out = JsonUtil.obj();
        out.set("items", authController.webVitalsSummary());
        return out;
    }

    @GetMapping("/ai/observability")
    public ObjectNode aiObservability(@RequestParam(defaultValue = "20") int recent, @AdminUser ObjectNode admin) {
        int limit = Math.max(1, Math.min(recent, 60));
        return aiClient.getJson("/internal/ai/observability", "recent", String.valueOf(limit));
    }
}
