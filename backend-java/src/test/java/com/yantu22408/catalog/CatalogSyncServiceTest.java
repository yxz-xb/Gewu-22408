package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.Test;

import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

class CatalogSyncServiceTest {

    private static class MemoryRedisStore extends RedisStore {
        final Map<String, String> data = new ConcurrentHashMap<>();

        MemoryRedisStore() {
            super(null);
        }

        @Override
        public String get(String key) {
            return data.get(key);
        }

        @Override
        public void set(String key, String value) {
            data.put(key, value);
        }
    }

    private static ObjectNode feed(String kind, int year, String updatedAt) {
        ObjectNode root = JsonUtil.obj();
        ObjectNode meta = root.putObject("meta");
        meta.put("title", kind + " " + year);
        meta.put("year", year);
        meta.put("updatedAt", updatedAt);
        switch (kind) {
            case "schools" -> {
                ObjectNode s = root.putArray("schools").addObject();
                s.put("id", "sch-2027");
                s.put("name", "格物大学");
                s.put("score2025", 350);
                s.put("score2026", 360);
                s.put("score2027", 370);
                meta.putArray("years").add(2025).add(2026).add(2027);
            }
            case "routes" -> {
                ObjectNode t = root.putArray("tracks").addObject();
                t.put("id", "ds");
                t.put("name", "数据结构路线");
                t.put("subject", "408");
                ObjectNode st = t.putArray("stages").addObject();
                st.put("id", "stage-1");
                st.put("name", "基础阶段");
            }
            case "videos" -> {
                ObjectNode v = root.putArray("videos").addObject();
                v.put("id", "v-2027");
                v.put("title", "2027 精讲");
                v.put("subject", "408");
                ObjectNode c = meta.putArray("biliCourses").addObject();
                c.put("id", "c-2027");
                c.put("title", "2027 课程");
                c.put("bvid", "BV2027TEST");
            }
            case "papers" -> {
                ObjectNode p = root.putArray("papers").addObject();
                p.put("id", "paper-408-2027");
                p.put("title", "2027 年 408 真题");
                p.put("subject", "408");
                p.put("year", 2027);
                ObjectNode q = p.putArray("questions").addObject();
                q.put("id", "q-1");
                q.put("stem", "测试题");
            }
            default -> throw new IllegalArgumentException(kind);
        }
        return root;
    }

    @Test
    void versionComparisonSupportsYearYearsAndUpdatedAt() {
        DataStore store = new DataStore(new ObjectMapper());
        try {
            store.load();
        } catch (Exception e) {
            fail(e);
        }
        ObjectNode bundledSchools = store.schoolsRoot();
        assertEquals(2026, CatalogSyncService.yearOf(bundledSchools));
        assertTrue(CatalogSyncService.shouldReplace(feed("schools", 2027, "2027-01-10"), bundledSchools));
        assertFalse(CatalogSyncService.shouldReplace(feed("schools", 2025, "2025-01-10"), bundledSchools));

        ObjectNode noYear = feed("papers", 2026, "2027-03-01");
        ((ObjectNode) noYear.path("meta")).remove("year");
        ((ObjectNode) noYear.path("meta")).putArray("years").add(2026).add(2027);
        assertEquals(2027, CatalogSyncService.yearOf(noYear));
        assertTrue(CatalogSyncService.shouldReplace(noYear, bundledSchools));

        ObjectNode sameYearNewer = feed("routes", 2026, "2027-01-01");
        assertTrue(CatalogSyncService.shouldReplace(sameYearNewer, store.routesRoot()));
        ObjectNode sameYearOlder = feed("routes", 2026, "2026-01-01");
        assertFalse(CatalogSyncService.shouldReplace(sameYearOlder, store.routesRoot()));
    }

    @Test
    void validateFeedRejectsBrokenPayloadsForEachKind() {
        ObjectNode validSchools = feed("schools", 2027, "2027-01-10");
        assertEquals(1, CatalogSyncService.validateFeed("schools", validSchools, 500).path("schools").size());
        assertThrows(IllegalArgumentException.class, () -> CatalogSyncService.validateFeed("schools", JsonUtil.obj(), 500));
        ObjectNode emptySchools = validSchools.deepCopy();
        emptySchools.putArray("schools");
        assertThrows(IllegalArgumentException.class, () -> CatalogSyncService.validateFeed("schools", emptySchools, 500));

        ObjectNode routes = feed("routes", 2027, "2027-01-10");
        ((ObjectNode) routes.path("tracks").get(0)).put("subject", "");
        assertThrows(IllegalArgumentException.class, () -> CatalogSyncService.validateFeed("routes", routes, 500));

        ObjectNode videos = feed("videos", 2027, "2027-01-10");
        ((ObjectNode) videos.path("meta").path("biliCourses").get(0)).put("bvid", "");
        assertThrows(IllegalArgumentException.class, () -> CatalogSyncService.validateFeed("videos", videos, 500));

        ObjectNode papers = feed("papers", 2027, "2027-01-10");
        ((ObjectNode) papers.path("papers").get(0)).putArray("questions");
        assertThrows(IllegalArgumentException.class, () -> CatalogSyncService.validateFeed("papers", papers, 500));

        ObjectNode badQuestion = feed("papers", 2027, "2027-01-10");
        ((ObjectNode) badQuestion.path("papers").get(0).path("questions").get(0)).put("stem", "");
        assertThrows(IllegalArgumentException.class, () -> CatalogSyncService.validateFeed("papers", badQuestion, 500));

        ObjectNode missingScore = feed("schools", 2027, "2027-01-10");
        ((ObjectNode) missingScore.path("schools").get(0)).remove("score2027");
        assertThrows(IllegalArgumentException.class, () -> CatalogSyncService.validateFeed("schools", missingScore, 500));

        ObjectNode noStages = feed("routes", 2027, "2027-01-10");
        ((ObjectNode) noStages.path("tracks").get(0)).putArray("stages");
        assertThrows(IllegalArgumentException.class, () -> CatalogSyncService.validateFeed("routes", noStages, 500));

        assertThrows(IllegalArgumentException.class, () -> CatalogSyncService.validateFeed("unknown", validSchools, 500));
        assertThrows(IllegalArgumentException.class, () -> CatalogSyncService.validateFeed("schools", validSchools, 0));
    }

    @Test
    void syncAllSwitchesAllKindsToNewestVersionAndNeverDowngrades() throws Exception {
        DataStore store = new DataStore(new ObjectMapper());
        store.load();
        Map<String, AtomicReference<String>> bodies = new ConcurrentHashMap<>();
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/", exchange -> {
            String path = exchange.getRequestURI().getPath().replace("/", "");
            AtomicReference<String> ref = bodies.get(path);
            String payload = ref == null ? "" : ref.get();
            byte[] bytes = payload.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().add("Content-Type", "application/json; charset=utf-8");
            exchange.sendResponseHeaders(ref == null ? 404 : 200, bytes.length);
            try (OutputStream os = exchange.getResponseBody()) {
                os.write(bytes);
            }
        });
        server.start();
        try {
            String base = "http://127.0.0.1:" + server.getAddress().getPort();
            AppProps props = new AppProps();
            props.setMysqlEnabled(false);
            props.setMysqlHost("");
            props.setCatalogSyncEnabled(true);
            props.setCatalogFeedTimeoutMs(3000);
            props.setSchoolFeedUrl(base + "/schools.json");
            props.setRouteFeedUrl(base + "/routes.json");
            props.setVideoFeedUrl(base + "/videos.json");
            props.setPaperFeedUrl(base + "/papers.json");
            MemoryRedisStore redis = new MemoryRedisStore();
            DbService db = new DbService(props);
            PersistenceService persistence = new PersistenceService(db, redis, new MetricsService(), props);
            CatalogSyncService service = new CatalogSyncService(store, redis, persistence, db, new AiClient(props), props);

            for (String kind : CatalogSyncService.KINDS) {
                assertEquals(2026, CatalogSyncService.yearOf(service.activeRoot(kind)), "默认使用内置 2026 版: " + kind);
            }

            for (String kind : CatalogSyncService.KINDS) {
                bodies.put(kind + ".json", new AtomicReference<>(JsonUtil.write(feed(kind, 2027, "2027-01-15"))));
            }
            ObjectNode res = service.syncAll();
            assertTrue(JsonUtil.boolOf(res, "updated", false));
            assertEquals(4, res.path("updatedKinds").size());
            for (String kind : CatalogSyncService.KINDS) {
                assertEquals(2027, CatalogSyncService.yearOf(service.activeRoot(kind)), "应切换到 2027 版: " + kind);
                assertEquals("remote", JsonUtil.str(service.activeRoot(kind).path("meta"), "source"));
                assertTrue(redis.data.containsKey(CatalogSyncService.SNAPSHOT_PREFIX + kind));
                ObjectNode r = (ObjectNode) res.path("results").path(kind);
                assertEquals("updated", JsonUtil.str(r, "result"));
            }

            ObjectNode again = service.syncAll();
            assertFalse(JsonUtil.boolOf(again, "updated", true));
            for (String kind : CatalogSyncService.KINDS) {
                assertEquals("up_to_date", JsonUtil.str((ObjectNode) again.path("results").path(kind), "result"));
            }

            // 旧版本不降级；非法清单不影响当前版本
            bodies.put("schools.json", new AtomicReference<>(JsonUtil.write(feed("schools", 2025, "2025-01-10"))));
            bodies.put("videos.json", new AtomicReference<>("{\"meta\":{\"year\":2028},\"videos\":[]}"));
            ObjectNode bad = service.syncAll();
            assertEquals("up_to_date", JsonUtil.str((ObjectNode) bad.path("results").path("schools"), "result"));
            assertEquals("failed", JsonUtil.str((ObjectNode) bad.path("results").path("videos"), "result"));
            assertEquals(2027, CatalogSyncService.yearOf(service.activeRoot("schools")));
            assertEquals(2027, CatalogSyncService.yearOf(service.activeRoot("videos")));

            // 新实例从 Redis 快照恢复，模拟服务重启后仍使用最新版
            CatalogSyncService restarted = new CatalogSyncService(store, redis, persistence, db, new AiClient(props), props);
            for (String kind : CatalogSyncService.KINDS) {
                assertEquals(2027, CatalogSyncService.yearOf(restarted.activeRoot(kind)));
                assertEquals("remote", JsonUtil.str(restarted.activeRoot(kind).path("meta"), "source"));
            }
            ObjectNode status = restarted.statusKind("videos");
            assertEquals(2027, JsonUtil.intOf(status, "currentYear", 0));
            assertEquals("remote", JsonUtil.str(status, "source"));
            assertEquals(1, JsonUtil.intOf(status, "videos", 0));
            assertEquals(1, JsonUtil.intOf(status, "courses", 0));

            List<String> kinds = CatalogSyncService.KINDS;
            assertEquals(4, kinds.size());
        } finally {
            server.stop(0);
        }
    }
}
