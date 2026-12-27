package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import jakarta.annotation.PreDestroy;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * 内容库年度自动更新：覆盖院校分数线、学习路线、视频精讲、真题试卷四类内容。
 * - 内置 data/*.json 作为兜底数据；
 * - 配置各内容 Feed URL 后，启动后与定时（默认每 6 小时）拉取最新清单；
 * - 仅当远端版本年份更新（或同年 updatedAt 更新）且校验通过时切换为最新快照，并持久化到 Redis / MySQL；
 * - 拉取失败或校验不通过时继续使用当前版本，不影响正常使用。
 */
@Service
public class CatalogSyncService {

    private static final Logger log = LoggerFactory.getLogger("yantu.catalog");
    public static final List<String> KINDS = List.of("schools", "routes", "videos", "papers");
    public static final String SNAPSHOT_PREFIX = "content:catalog:snapshot:";
    public static final String SNAPSHOT_KIND = "catalog_snapshot";
    private static final Map<String, String> LABELS = Map.of(
            "schools", "院校分数线",
            "routes", "学习路线",
            "videos", "视频精讲",
            "papers", "真题题库"
    );

    private final DataStore store;
    private final RedisStore redis;
    private final PersistenceService persistence;
    private final DbService db;
    private final AiClient aiClient;
    private final AppProps props;
    private final HttpClient http;
    private final ExecutorService executor = Executors.newSingleThreadExecutor(r -> {
        Thread t = new Thread(r, "catalog-sync");
        t.setDaemon(true);
        return t;
    });
    private final AtomicBoolean syncingAll = new AtomicBoolean(false);
    private final Map<String, AtomicBoolean> kindLocks = new ConcurrentHashMap<>();
    private final Map<String, ObjectNode> snapshots = new ConcurrentHashMap<>();
    private final Set<String> loadedKinds = ConcurrentHashMap.newKeySet();
    private final Map<String, String> lastCheckAt = new ConcurrentHashMap<>();
    private final Map<String, String> lastResult = new ConcurrentHashMap<>();
    private final Map<String, String> lastError = new ConcurrentHashMap<>();
    private final Map<String, String> lastUpdatedAt = new ConcurrentHashMap<>();
    private final Map<String, Integer> lastCheckedYear = new ConcurrentHashMap<>();

    public CatalogSyncService(DataStore store, RedisStore redis, PersistenceService persistence, DbService db,
                              AiClient aiClient, AppProps props) {
        this.store = store;
        this.redis = redis;
        this.persistence = persistence;
        this.db = db;
        this.aiClient = aiClient;
        this.props = props;
        this.http = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(4))
                .followRedirects(HttpClient.Redirect.NORMAL)
                .version(HttpClient.Version.HTTP_1_1)
                .build();
    }

    @PreDestroy
    public void shutdown() {
        executor.shutdownNow();
    }

    // ---------------------------------------------------------------- active catalog

    public ObjectNode bundledRoot(String kind) {
        return switch (kind) {
            case "schools" -> store.schoolsRoot();
            case "routes" -> store.routesRoot();
            case "videos" -> store.videosRoot();
            case "papers" -> store.papersRoot();
            default -> throw new IllegalArgumentException("不支持的内容类型: " + kind);
        };
    }

    /** 当前生效的内容根对象：远端快照版本更新时使用远端快照，否则使用内置 JSON。 */
    public ObjectNode activeRoot(String kind) {
        ObjectNode remote = loadSnapshot(kind);
        if (remote != null && shouldReplace(remote, bundledRoot(kind))) return remote;
        return bundledRoot(kind);
    }

    private ObjectNode loadSnapshot(String kind) {
        if (loadedKinds.contains(kind)) return snapshots.get(kind);
        synchronized (this) {
            if (loadedKinds.contains(kind)) return snapshots.get(kind);
            loadedKinds.add(kind);
            try {
                String raw = redis.get(SNAPSHOT_PREFIX + kind);
                ObjectNode node = JsonUtil.parseObject(raw);
                if (node == null && props.mysqlActive()) {
                    node = JsonUtil.parseObject(db.docGet("_global", SNAPSHOT_KIND, kind));
                    if (node != null) {
                        try {
                            redis.set(SNAPSHOT_PREFIX + kind, JsonUtil.write(node));
                        } catch (Exception ignored) {
                            // Redis 不可用时仅使用 MySQL 快照
                        }
                    }
                }
                if (node != null) {
                    snapshots.put(kind, node);
                    String fetchedAt = JsonUtil.str(node.path("meta"), "fetchedAt");
                    if (!fetchedAt.isEmpty()) lastUpdatedAt.put(kind, fetchedAt);
                }
            } catch (Exception e) {
                log.debug("读取内容快照失败({}): {}", kind, e.getMessage());
            }
            return snapshots.get(kind);
        }
    }

    // ---------------------------------------------------------------- version & validation

    /** 读取内容版本年份：优先 meta.year，其次 meta.years 最大年份，最后从 meta.updatedAt 推导。 */
    public static int yearOf(JsonNode root) {
        if (root == null) return 0;
        JsonNode meta = root.path("meta");
        int year = meta.path("year").asInt(0);
        if (year > 0) return year;
        JsonNode years = meta.path("years");
        if (years.isArray() && !years.isEmpty()) {
            int max = 0;
            for (JsonNode y : years) max = Math.max(max, y.asInt(0));
            if (max > 0) return max;
        }
        String updatedAt = meta.path("updatedAt").asText("");
        if (updatedAt.length() >= 4) {
            try {
                return Integer.parseInt(updatedAt.substring(0, 4));
            } catch (Exception ignored) {
                return 0;
            }
        }
        return 0;
    }

    public static String updatedAtOf(JsonNode root) {
        return root == null ? "" : root.path("meta").path("updatedAt").asText("");
    }

    /** 远端版本是否应替换当前版本：年份更大，或同年但 updatedAt 更新。 */
    public static boolean shouldReplace(JsonNode candidate, JsonNode current) {
        if (candidate == null) return false;
        int candidateYear = yearOf(candidate);
        int currentYear = yearOf(current);
        if (candidateYear != currentYear) return candidateYear > currentYear;
        String candidateUpdated = updatedAtOf(candidate);
        String currentUpdated = updatedAtOf(current);
        return !candidateUpdated.isEmpty() && candidateUpdated.compareTo(currentUpdated) > 0;
    }

    private static ArrayNode validateItems(JsonNode array, String field, int maxItems, List<String> requiredFields) {
        if (array == null || !array.isArray() || array.isEmpty()) {
            throw new IllegalArgumentException(field + " 不能为空");
        }
        if (array.size() > maxItems) throw new IllegalArgumentException(field + " 数量超过上限 " + maxItems);
        Set<String> ids = new HashSet<>();
        ArrayNode clean = JsonUtil.arr();
        for (JsonNode item : array) {
            if (!item.isObject()) throw new IllegalArgumentException(field + " 中存在非对象条目");
            for (String rf : requiredFields) {
                if (item.path(rf).asText("").trim().isEmpty()) {
                    throw new IllegalArgumentException(field + " 条目缺少 " + rf);
                }
            }
            String id = item.path("id").asText("").trim();
            if (!ids.add(id)) throw new IllegalArgumentException(field + " 中存在重复 id: " + id);
            clean.add(item.deepCopy());
        }
        return clean;
    }

    /** 校验并规范化远端内容清单；不合法时抛出 IllegalArgumentException。 */
    public static ObjectNode validateFeed(String kind, JsonNode raw, int maxItems) {
        if (!KINDS.contains(kind)) throw new IllegalArgumentException("不支持的内容类型: " + kind);
        if (raw == null || !raw.isObject()) throw new IllegalArgumentException("内容清单必须是 JSON 对象");
        JsonNode meta = raw.path("meta");
        if (!meta.isObject()) throw new IllegalArgumentException("meta 不能为空");
        int year = yearOf(raw);
        if (year < 2000 || year > 2100) throw new IllegalArgumentException("meta.year / meta.years / meta.updatedAt 无法识别有效年份");

        ObjectNode root = JsonUtil.obj();
        ObjectNode cleanMeta = ((ObjectNode) meta).deepCopy();
        cleanMeta.put("year", year);
        switch (kind) {
            case "schools" -> {
                ArrayNode cleanSchools = validateItems(raw.path("schools"), "schools", maxItems, List.of("id", "name"));
                Set<Integer> requiredYears = new java.util.TreeSet<>();
                requiredYears.add(year);
                JsonNode feedYears = cleanMeta.path("years");
                if (feedYears.isArray()) {
                    for (JsonNode y : feedYears) {
                        int yr = y.asInt(0);
                        if (yr < 2000 || yr > 2100) throw new IllegalArgumentException("meta.years 中存在无效年份");
                        requiredYears.add(yr);
                    }
                }
                for (JsonNode s : cleanSchools) {
                    String sid = s.path("id").asText();
                    for (int yr : requiredYears) {
                        JsonNode score = s.path("score" + yr);
                        if (!score.isNumber() || score.asInt() < 0 || score.asInt() > 500) {
                            throw new IllegalArgumentException("院校 " + sid + " 缺少有效的 score" + yr);
                        }
                    }
                }
                root.set("schools", cleanSchools);
            }
            case "routes" -> {
                ArrayNode cleanTracks = validateItems(raw.path("tracks"), "tracks", maxItems, List.of("id", "name", "subject"));
                for (JsonNode t : cleanTracks) {
                    JsonNode stages = t.path("stages");
                    if (!stages.isArray() || stages.isEmpty()) {
                        throw new IllegalArgumentException("路线 " + t.path("id").asText() + " 缺少 stages");
                    }
                    for (JsonNode stage : stages) {
                        if (!stage.isObject() || stage.path("id").asText("").trim().isEmpty()) {
                            throw new IllegalArgumentException("路线 " + t.path("id").asText() + " 的 stage 缺少 id");
                        }
                    }
                }
                root.set("tracks", cleanTracks);
            }
            case "videos" -> {
                root.set("videos", validateItems(raw.path("videos"), "videos", maxItems, List.of("id", "title", "subject")));
                JsonNode courses = meta.path("biliCourses");
                ArrayNode cleanCourses = JsonUtil.arr();
                if (courses.isArray()) {
                    if (courses.size() > maxItems) throw new IllegalArgumentException("biliCourses 数量超过上限 " + maxItems);
                    Set<String> courseIds = new HashSet<>();
                    for (JsonNode c : courses) {
                        if (!c.isObject()) throw new IllegalArgumentException("biliCourses 中存在非对象条目");
                        String cid = c.path("id").asText("").trim();
                        if (cid.isEmpty() || c.path("title").asText("").trim().isEmpty() || c.path("bvid").asText("").trim().isEmpty()) {
                            throw new IllegalArgumentException("课程缺少 id / title / bvid");
                        }
                        if (!courseIds.add(cid)) throw new IllegalArgumentException("课程 id 重复: " + cid);
                        cleanCourses.add(c.deepCopy());
                    }
                }
                cleanMeta.set("biliCourses", cleanCourses);
            }
            case "papers" -> {
                JsonNode papers = raw.path("papers");
                if (papers == null || !papers.isArray() || papers.isEmpty()) throw new IllegalArgumentException("papers 不能为空");
                if (papers.size() > maxItems) throw new IllegalArgumentException("papers 数量超过上限 " + maxItems);
                Set<String> ids = new HashSet<>();
                ArrayNode cleanPapers = JsonUtil.arr();
                for (JsonNode p : papers) {
                    if (!p.isObject()) throw new IllegalArgumentException("papers 中存在非对象条目");
                    String id = p.path("id").asText("").trim();
                    if (id.isEmpty() || p.path("title").asText("").trim().isEmpty() || p.path("subject").asText("").trim().isEmpty()) {
                        throw new IllegalArgumentException("试卷缺少 id / title / subject");
                    }
                    int py = p.path("year").asInt(0);
                    if (py < 2000 || py > 2100) throw new IllegalArgumentException("试卷 " + id + " 的 year 无效");
                    if (!p.path("questions").isArray() || p.path("questions").isEmpty()) {
                        throw new IllegalArgumentException("试卷 " + id + " 缺少题目");
                    }
                    for (JsonNode q : p.path("questions")) {
                        if (!q.isObject() || q.path("id").asText("").trim().isEmpty() || q.path("stem").asText("").trim().isEmpty()) {
                            throw new IllegalArgumentException("试卷 " + id + " 存在缺少 id / stem 的题目");
                        }
                    }
                    if (!ids.add(id)) throw new IllegalArgumentException("试卷 id 重复: " + id);
                    cleanPapers.add(p.deepCopy());
                }
                root.set("papers", cleanPapers);
            }
            default -> throw new IllegalArgumentException("不支持的内容类型: " + kind);
        }
        root.set("meta", cleanMeta);
        return root;
    }

    // ---------------------------------------------------------------- sync

    private String feedUrl(String kind) {
        String url = switch (kind) {
            case "schools" -> props.getSchoolFeedUrl();
            case "routes" -> props.getRouteFeedUrl();
            case "videos" -> props.getVideoFeedUrl();
            case "papers" -> props.getPaperFeedUrl();
            default -> "";
        };
        return url == null ? "" : url.trim();
    }

    public ObjectNode syncKind(String kind) {
        if (!KINDS.contains(kind)) throw ApiException.badRequest("kind 仅支持 schools / routes / videos / papers");
        ObjectNode out = JsonUtil.obj();
        out.put("kind", kind);
        String feedUrl = feedUrl(kind);
        String now = TimeUtil.nowIso();
        lastCheckAt.put(kind, now);
        if (!props.isCatalogSyncEnabled() || feedUrl.isEmpty()) {
            lastResult.put(kind, "disabled");
            lastError.put(kind, "");
            out.put("updated", false);
            out.put("result", "disabled");
            out.put("message", "未配置 " + kind + " 的远端 Feed，继续使用当前内容");
            fillKindStatus(out, kind);
            return out;
        }
        AtomicBoolean kindLock = kindLocks.computeIfAbsent(kind, k -> new AtomicBoolean(false));
        if (!kindLock.compareAndSet(false, true)) {
            out.put("updated", false);
            out.put("result", "busy");
            out.put("message", "该内容库正在同步中，请稍后重试");
            fillKindStatus(out, kind);
            return out;
        }
        try {
            URI uri;
            try {
                uri = URI.create(feedUrl);
            } catch (Exception e) {
                throw new IllegalArgumentException("Feed URL 格式不正确");
            }
            String scheme = uri.getScheme() == null ? "" : uri.getScheme().toLowerCase();
            if (!scheme.equals("http") && !scheme.equals("https")) {
                throw new IllegalArgumentException("Feed URL 仅支持 http/https");
            }
            HttpRequest req = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofMillis(Math.max(1000, props.getCatalogFeedTimeoutMs())))
                    .header("Accept", "application/json")
                    .header("User-Agent", "yantu22408-catalog-sync/1.0")
                    .GET().build();
            HttpResponse<byte[]> resp = http.send(req, HttpResponse.BodyHandlers.ofByteArray());
            if (resp.statusCode() != 200) throw new IllegalStateException("远端返回 HTTP " + resp.statusCode());
            byte[] body = resp.body();
            int maxBytes = Math.max(1024, props.getCatalogFeedMaxBytes());
            if (body == null || body.length == 0) throw new IllegalStateException("远端内容清单为空");
            if (body.length > maxBytes) throw new IllegalStateException("远端内容清单超过大小上限 " + maxBytes + " 字节");
            JsonNode raw = JsonUtil.parse(new String(body, StandardCharsets.UTF_8));
            ObjectNode candidate = validateFeed(kind, raw, props.getCatalogFeedMaxItems());
            ObjectNode current = activeRoot(kind);
            int candidateYear = yearOf(candidate);
            int currentYear = yearOf(current);
            lastCheckedYear.put(kind, candidateYear);
            if (!shouldReplace(candidate, current)) {
                lastResult.put(kind, "up_to_date");
                lastError.put(kind, "");
                out.put("updated", false);
                out.put("result", "up_to_date");
                out.put("message", "当前已是最新版本（" + currentYear + " 版）");
                fillKindStatus(out, kind);
                return out;
            }

            ObjectNode meta = (ObjectNode) candidate.path("meta");
            meta.put("source", "remote");
            meta.put("fetchedAt", now);
            meta.put("feedUrl", feedUrl);
            String payload = JsonUtil.write(candidate);
            try {
                redis.set(SNAPSHOT_PREFIX + kind, payload);
            } catch (Exception e) {
                log.warn("内容快照写入 Redis 失败({}): {}", kind, e.getMessage());
            }
            try {
                persistence.persistDoc("_global", SNAPSHOT_KIND, kind, candidate, now);
            } catch (Exception e) {
                log.warn("内容快照持久化失败({}): {}", kind, e.getMessage());
            }
            snapshots.put(kind, candidate);
            loadedKinds.add(kind);
            lastResult.put(kind, "updated");
            lastError.put(kind, "");
            lastUpdatedAt.put(kind, now);
            try {
                aiClient.ragInvalidateAsync();
            } catch (Exception ignored) {
                // RAG 索引失效失败不影响内容切换
            }
            log.info("内容库已自动更新[{}]：{} -> {} 版（{} 条）", LABELS.getOrDefault(kind, kind),
                    currentYear, candidateYear, itemCount(kind, candidate));
            out.put("updated", true);
            out.put("result", "updated");
            out.put("message", "已切换到 " + candidateYear + " 版" + LABELS.getOrDefault(kind, kind));
            fillKindStatus(out, kind);
            return out;
        } catch (Exception e) {
            lastResult.put(kind, "failed");
            lastError.put(kind, e.getMessage() == null ? e.toString() : e.getMessage());
            log.warn("内容库自动更新失败[{}]（继续使用当前版本）: {}", kind, lastError.get(kind));
            out.put("updated", false);
            out.put("result", "failed");
            out.put("message", "检查更新失败：" + lastError.get(kind));
            fillKindStatus(out, kind);
            return out;
        } finally {
            kindLock.set(false);
        }
    }

    public ObjectNode syncAll() {
        ObjectNode results = JsonUtil.obj();
        ArrayNode updatedKinds = JsonUtil.arr();
        boolean anyUpdated = false;
        for (String kind : KINDS) {
            ObjectNode r = syncKind(kind);
            results.set(kind, r);
            if (JsonUtil.boolOf(r, "updated", false)) {
                anyUpdated = true;
                updatedKinds.add(kind);
            }
        }
        ObjectNode out = status();
        out.put("updated", anyUpdated);
        out.set("updatedKinds", updatedKinds);
        out.set("results", results);
        return out;
    }

    @Scheduled(fixedDelayString = "${app.catalog-sync-interval-ms:21600000}",
            initialDelayString = "${app.catalog-sync-initial-delay-ms:20000}")
    public void scheduledSync() {
        if (!props.isCatalogSyncEnabled()) return;
        if (!syncingAll.compareAndSet(false, true)) return;
        try {
            executor.submit(() -> {
                try {
                    for (String kind : KINDS) {
                        if (!feedUrl(kind).isEmpty()) syncKind(kind);
                    }
                } finally {
                    syncingAll.set(false);
                }
            });
        } catch (Exception e) {
            syncingAll.set(false);
        }
    }

    // ---------------------------------------------------------------- status

    public ObjectNode status() {
        ObjectNode out = JsonUtil.obj();
        boolean anyFeed = KINDS.stream().anyMatch(k -> !feedUrl(k).isEmpty());
        out.put("enabled", props.isCatalogSyncEnabled() && anyFeed);
        out.put("intervalMs", props.getCatalogSyncIntervalMs());
        ObjectNode kinds = out.putObject("kinds");
        for (String kind : KINDS) {
            ObjectNode ks = kinds.putObject(kind);
            fillKindStatus(ks, kind);
        }
        return out;
    }

    public ObjectNode statusKind(String kind) {
        if (!KINDS.contains(kind)) throw ApiException.badRequest("kind 仅支持 schools / routes / videos / papers");
        ObjectNode out = JsonUtil.obj();
        out.put("kind", kind);
        fillKindStatus(out, kind);
        return out;
    }

    private int itemCount(String kind, JsonNode root) {
        return switch (kind) {
            case "schools" -> root.path("schools").size();
            case "routes" -> root.path("tracks").size();
            case "videos" -> root.path("videos").size();
            case "papers" -> root.path("papers").size();
            default -> 0;
        };
    }

    private void fillKindStatus(ObjectNode out, String kind) {
        ObjectNode root = activeRoot(kind);
        JsonNode meta = root.path("meta");
        String source = meta.path("source").asText("");
        String url = feedUrl(kind);
        out.put("label", LABELS.getOrDefault(kind, kind));
        out.put("currentYear", yearOf(root));
        out.put("updatedAt", meta.path("updatedAt").asText(""));
        out.put("source", source.isEmpty() ? "bundled" : source);
        out.put("fetchedAt", meta.path("fetchedAt").asText(""));
        out.put("items", itemCount(kind, root));
        if ("videos".equals(kind)) {
            out.put("videos", root.path("videos").size());
            out.put("courses", meta.path("biliCourses").size());
        }
        out.put("feedUrl", url);
        out.put("enabled", props.isCatalogSyncEnabled() && !url.isEmpty());
        out.put("lastCheckAt", lastCheckAt.getOrDefault(kind, ""));
        out.put("lastResult", lastResult.getOrDefault(kind, "idle"));
        out.put("lastError", lastError.getOrDefault(kind, ""));
        out.put("lastCheckedYear", lastCheckedYear.getOrDefault(kind, 0));
        out.put("lastUpdatedAt", lastUpdatedAt.getOrDefault(kind, ""));
        out.put("intervalMs", props.getCatalogSyncIntervalMs());
    }
}
