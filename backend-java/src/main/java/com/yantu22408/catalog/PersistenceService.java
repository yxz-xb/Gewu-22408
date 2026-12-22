package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.node.ObjectNode;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;

/**
 * 写穿 MySQL + Redis 补偿队列（outbox）+ 读穿回源。
 * 写路径：先写 Redis，再同步 MySQL；MySQL 不可用时进入 Redis 队列，后台定时重放，超限进入死信队列。
 */
@Service
public class PersistenceService {

    private static final Logger log = LoggerFactory.getLogger("yantu.sync");
    private static final String OUTBOX_KEY = "sync:outbox";
    private static final String DEAD_KEY = "sync:dead";

    private final DbService db;
    private final RedisStore store;
    private final MetricsService metrics;
    private final AppProps props;
    private final Object flushLock = new Object();
    private final AtomicLong flushedTotal = new AtomicLong();
    private final AtomicLong failedTotal = new AtomicLong();
    private final AtomicLong deadTotal = new AtomicLong();
    private volatile String lastFlushAt = "";
    private volatile String lastError = "";

    public PersistenceService(DbService db, RedisStore store, MetricsService metrics, AppProps props) {
        this.db = db;
        this.store = store;
        this.metrics = metrics;
        this.props = props;
    }

    // ---------------------------------------------------------------- write-through

    public void persistUser(ObjectNode user) {
        if (!props.mysqlActive()) return;
        try {
            if (!db.userSave(user)) enqueue("user_save", userPayload(user));
        } catch (Exception e) {
            enqueue("user_save", userPayload(user));
        }
    }

    private ObjectNode userPayload(ObjectNode user) {
        ObjectNode p = JsonUtil.obj();
        p.set("user", user);
        return p;
    }

    public void persistDoc(String uid, String kind, String docId, ObjectNode doc, String updatedAt) {
        if (!props.mysqlActive()) return;
        try {
            if (!db.docUpsert(uid, kind, docId, JsonUtil.write(doc), updatedAt)) {
                enqueue("doc_upsert", docPayload(uid, kind, docId, doc, updatedAt));
            }
        } catch (Exception e) {
            enqueue("doc_upsert", docPayload(uid, kind, docId, doc, updatedAt));
        }
    }

    private ObjectNode docPayload(String uid, String kind, String docId, ObjectNode doc, String updatedAt) {
        ObjectNode p = JsonUtil.obj();
        p.put("uid", uid);
        p.put("kind", kind);
        p.put("docId", docId);
        p.set("data", doc);
        p.put("updatedAt", updatedAt == null ? "" : updatedAt);
        return p;
    }

    public void deleteDoc(String uid, String kind, String docId) {
        if (!props.mysqlActive()) return;
        try {
            if (!db.docDelete(uid, kind, docId)) {
                ObjectNode p = JsonUtil.obj();
                p.put("uid", uid);
                p.put("kind", kind);
                p.put("docId", docId);
                enqueue("doc_delete", p);
            }
        } catch (Exception e) {
            ObjectNode p = JsonUtil.obj();
            p.put("uid", uid);
            p.put("kind", kind);
            p.put("docId", docId);
            enqueue("doc_delete", p);
        }
    }

    private void enqueue(String op, ObjectNode payload) {
        ObjectNode item = JsonUtil.obj();
        item.put("op", op);
        item.set("payload", payload);
        item.put("createdAt", TimeUtil.nowIso());
        item.put("retries", 0);
        int maxSize = Math.max(100, props.getOutboxMaxSize());
        long size = outboxSize();
        if (size >= maxSize) {
            long overflow = size - maxSize + 1;
            try {
                for (long i = 0; i < overflow; i++) store.lPop(OUTBOX_KEY);
                metrics.inc("outbox_overflow_total");
                log.warn("outbox 超过上限 {}，丢弃 {} 条最旧操作", maxSize, overflow);
            } catch (Exception ignored) {
                // ignore
            }
        }
        try {
            store.rPush(OUTBOX_KEY, JsonUtil.write(item));
            metrics.inc("outbox_enqueued_total");
        } catch (Exception e) {
            log.warn("outbox 入队失败: {}", e.getMessage());
        }
    }

    // ---------------------------------------------------------------- read-through hydration

    public void hydrateHash(String uid, String kind, String redisKey) {
        if (!props.mysqlActive()) return;
        String marker = "u:" + uid + ":" + kind + ":hydrated";
        if (store.get(marker) != null || store.hLen(redisKey) > 0) return;
        try {
            List<String> rows = db.docsList(uid, kind, 0);
            for (String raw : rows) {
                ObjectNode doc = JsonUtil.parseObject(raw);
                if (doc == null) continue;
                String field = fieldOfDoc(doc);
                if (field != null && !field.isEmpty()) store.hPutJson(redisKey, field, doc);
            }
            store.setEx(marker, "1", 1800);
        } catch (Exception e) {
            log.debug("hydrate {} failed: {}", kind, e.getMessage());
        }
    }

    private static String fieldOfDoc(ObjectNode doc) {
        String id = JsonUtil.str(doc, "id");
        if (!id.isEmpty()) return id;
        String word = JsonUtil.str(doc, "word");
        if (!word.isEmpty()) return word;
        String qid = JsonUtil.str(doc, "questionId");
        if (!qid.isEmpty()) return qid;
        String target = JsonUtil.str(doc, "targetId");
        if (!target.isEmpty()) return target;
        return null;
    }

    public void hydrateAttempts(String uid) {
        if (!props.mysqlActive()) return;
        String marker = "u:" + uid + ":attempts:hydrated";
        String listKey = "u:" + uid + ":attempts";
        if (store.get(marker) != null || store.lLen(listKey) > 0) return;
        try {
            List<String> rows = db.docsList(uid, "attempt", 100);
            for (String raw : rows) {
                ObjectNode att = JsonUtil.parseObject(raw);
                if (att == null) continue;
                String id = JsonUtil.str(att, "id");
                if (id.isEmpty()) continue;
                store.setJson("attempt:" + id, att);
                store.rPush(listKey, id);
            }
            store.setEx(marker, "1", 1800);
        } catch (Exception e) {
            log.debug("hydrate attempts failed: {}", e.getMessage());
        }
    }

    // ---------------------------------------------------------------- outbox replay

    public long outboxSize() {
        return store.lLen(OUTBOX_KEY);
    }

    public ObjectNode outboxStats() {
        ObjectNode out = JsonUtil.obj();
        out.put("pending", outboxSize());
        out.put("dead", store.lLen(DEAD_KEY));
        out.put("flushedTotal", flushedTotal.get());
        out.put("failedTotal", failedTotal.get());
        out.put("deadTotal", deadTotal.get());
        out.put("lastFlushAt", lastFlushAt);
        out.put("lastError", lastError);
        return out;
    }

    private boolean isStale(String op, ObjectNode payload) {
        try {
            if ("user_save".equals(op)) {
                ObjectNode user = JsonUtil.objOf(payload, "user");
                if (user == null) return false;
                ObjectNode current = store.getJson("user:" + JsonUtil.str(user, "id"));
                if (current != null) {
                    String cur = JsonUtil.str(current, "updatedAt");
                    String old = JsonUtil.str(user, "updatedAt");
                    return !cur.isEmpty() && !old.isEmpty() && cur.compareTo(old) > 0;
                }
            } else if ("doc_upsert".equals(op)) {
                String uid = JsonUtil.str(payload, "uid");
                String kind = JsonUtil.str(payload, "kind");
                String docId = JsonUtil.str(payload, "docId");
                ObjectNode data = JsonUtil.objOf(payload, "data");
                if (data == null) return false;
                String newAt = JsonUtil.str(payload, "updatedAt");
                ObjectNode current = null;
                if ("note".equals(kind)) current = store.hGetJson("u:" + uid + ":notes", docId);
                else if ("vocab".equals(kind)) current = store.hGetJson("u:" + uid + ":vocab", docId);
                else if ("wrong".equals(kind)) current = store.hGetJson("u:" + uid + ":wrongs", docId);
                else if ("override".equals(kind)) {
                    String targetKind = JsonUtil.str(data, "kind");
                    if (!targetKind.isEmpty()) current = store.hGetJson("content:override:" + targetKind, docId);
                }
                if (current != null) {
                    String cur = JsonUtil.str(current, "updatedAt");
                    if (cur.isEmpty()) cur = JsonUtil.str(current, "addedAt");
                    return !cur.isEmpty() && !newAt.isEmpty() && cur.compareTo(newAt) > 0;
                }
            }
        } catch (Exception ignored) {
            return false;
        }
        return false;
    }

    private boolean execute(String op, ObjectNode payload) {
        try {
            return switch (op) {
                case "user_save" -> db.userSave(JsonUtil.objOf(payload, "user"));
                case "doc_upsert" -> db.docUpsert(
                        JsonUtil.str(payload, "uid"), JsonUtil.str(payload, "kind"), JsonUtil.str(payload, "docId"),
                        JsonUtil.write(JsonUtil.objOrEmpty(payload, "data")), JsonUtil.str(payload, "updatedAt"));
                case "doc_delete" -> db.docDelete(
                        JsonUtil.str(payload, "uid"), JsonUtil.str(payload, "kind"), JsonUtil.str(payload, "docId"));
                default -> {
                    log.warn("unknown outbox op: {}", op);
                    yield false;
                }
            };
        } catch (Exception e) {
            return false;
        }
    }

    public ObjectNode flushOutbox(int limit) {
        synchronized (flushLock) {
            ObjectNode result = JsonUtil.obj();
            result.put("flushed", 0);
            result.put("failed", 0);
            result.put("dead", 0);
            result.put("pending", 0);
            if (!props.mysqlActive()) {
                result.put("pending", outboxSize());
                return result;
            }
            long pending = outboxSize();
            if (pending == 0) return result;
            if (!db.available() && !db.ensureSchemaNow()) {
                result.put("pending", pending);
                lastError = "mysql unavailable";
                return result;
            }
            int maxRetries = Math.max(1, props.getOutboxMaxRetries());
            int batch = (int) Math.min(Math.max(1, limit), pending);
            int flushed = 0, failed = 0, dead = 0;
            for (int i = 0; i < batch; i++) {
                String raw;
                try {
                    raw = store.lPop(OUTBOX_KEY);
                } catch (Exception e) {
                    break;
                }
                if (raw == null) break;
                ObjectNode item = JsonUtil.parseObject(raw);
                if (item == null) {
                    failed++;
                    continue;
                }
                String op = JsonUtil.str(item, "op");
                ObjectNode payload = JsonUtil.objOrEmpty(item, "payload");
                if (isStale(op, payload)) {
                    metrics.inc("outbox_stale_skipped_total");
                    flushed++;
                    continue;
                }
                if (execute(op, payload)) {
                    flushed++;
                    flushedTotal.incrementAndGet();
                    metrics.inc("outbox_flushed_total");
                } else {
                    int retries = JsonUtil.intOf(item, "retries", 0) + 1;
                    item.put("retries", retries);
                    if (retries >= maxRetries) {
                        store.rPush(DEAD_KEY, JsonUtil.write(item));
                        dead++;
                        deadTotal.incrementAndGet();
                        metrics.inc("outbox_dead_total");
                    } else {
                        store.rPush(OUTBOX_KEY, JsonUtil.write(item));
                        failed++;
                        failedTotal.incrementAndGet();
                        metrics.inc("outbox_retry_total");
                    }
                }
            }
            result.put("flushed", flushed);
            result.put("failed", failed);
            result.put("dead", dead);
            result.put("pending", outboxSize());
            lastFlushAt = TimeUtil.nowIso();
            lastError = (failed == 0 && dead == 0) ? "" : "some operations failed";
            return result;
        }
    }

    @Scheduled(fixedDelayString = "${app.sync-interval-ms:10000}")
    public void syncLoop() {
        try {
            if (!props.mysqlActive()) return;
            if (outboxSize() <= 0) return;
            ObjectNode res = flushOutbox(50);
            if (res.path("flushed").asInt() > 0 || res.path("dead").asInt() > 0) {
                log.info("outbox flushed={} failed={} dead={} pending={}",
                        res.path("flushed").asInt(), res.path("failed").asInt(),
                        res.path("dead").asInt(), res.path("pending").asInt());
            }
        } catch (Exception e) {
            log.warn("sync loop error: {}", e.getMessage());
        }
    }
}
