package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.node.ObjectNode;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;
import org.springframework.data.redis.core.StringRedisTemplate;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;

import static org.junit.jupiter.api.Assertions.*;

/**
 * 真实 MySQL + Redis 集成测试：验证自动建表、用户/文档读写、写穿 + outbox 补偿与读穿回源。
 * CI 通过 MySQL 8 / Redis 7 service 注入环境变量运行；本地未设置 MYSQL_HOST 时自动跳过。
 * 测试使用独立的 Redis 逻辑库（默认 db 15），避免影响本地应用数据。
 */
@EnabledIfEnvironmentVariable(named = "MYSQL_HOST", matches = ".+")
class MysqlPersistenceTest {

    private static AppProps props;
    private static DbService db;
    private static PersistenceService persistence;
    private static RedisStore store;
    private static StringRedisTemplate redis;
    private static LettuceConnectionFactory factory;
    private static String uid;
    private static String docId;

    private static String env(String name, String fallback) {
        String v = System.getenv(name);
        return v == null || v.isBlank() ? fallback : v;
    }

    @BeforeAll
    static void setUp() {
        props = new AppProps();
        props.setMysqlHost(System.getenv("MYSQL_HOST"));
        props.setMysqlPort(Integer.parseInt(env("MYSQL_PORT", "3306")));
        props.setMysqlUser(env("MYSQL_USER", "root"));
        props.setMysqlPassword(System.getenv().getOrDefault("MYSQL_PASSWORD", ""));
        props.setMysqlDatabase(env("MYSQL_DATABASE", "yantu22408_test"));
        db = new DbService(props);
        assertTrue(db.ensureSchemaNow(), "MySQL 应可连接并自动建表");

        factory = new LettuceConnectionFactory(env("REDIS_HOST", "127.0.0.1"), Integer.parseInt(env("REDIS_PORT", "6379")));
        factory.setDatabase(Integer.parseInt(env("REDIS_DATABASE", "15")));
        String redisPassword = System.getenv().getOrDefault("REDIS_PASSWORD", "");
        if (!redisPassword.isBlank()) factory.setPassword(redisPassword);
        factory.afterPropertiesSet();
        redis = new StringRedisTemplate(factory);
        redis.afterPropertiesSet();
        store = new RedisStore(redis);
        persistence = new PersistenceService(db, store, new MetricsService(), props);

        long ts = System.currentTimeMillis();
        uid = "it_" + ts;
        docId = "doc_" + ts;
        redis.delete("sync:outbox");
        redis.delete("sync:dead");
    }

    @Test
    void userCrudWorksAgainstRealMysql() {
        String studentId = "it_stu_" + System.currentTimeMillis();
        ObjectNode user = JsonUtil.obj();
        user.put("id", uid);
        user.put("studentId", studentId);
        user.put("name", "集成测试用户");
        user.put("school", "格物大学");
        user.put("email", "");
        user.put("passwordHash", "hash");
        user.put("salt", "salt");
        user.put("role", "user");
        user.put("isDemo", false);
        user.put("createdAt", "2026-01-01T00:00:00");
        user.put("updatedAt", "2026-01-01T00:00:00");

        assertTrue(db.userSave(user));
        ObjectNode loaded = db.userGet(uid);
        assertNotNull(loaded);
        assertEquals("集成测试用户", JsonUtil.str(loaded, "name"));
        assertEquals("user", JsonUtil.str(loaded, "role"));
        ObjectNode byStudent = db.userGetByStudent(studentId);
        assertNotNull(byStudent);
        assertEquals(uid, JsonUtil.str(byStudent, "id"));

        ObjectNode changed = db.userSetRole(uid, "admin");
        assertNotNull(changed);
        assertEquals("admin", JsonUtil.str(changed, "role"));
        assertEquals("admin", JsonUtil.str(db.userGet(uid), "role"));
    }

    @Test
    void docCrudAndHydrateFromMysql() {
        String ts = "2026-01-02T10:00:00";
        ObjectNode doc = JsonUtil.obj();
        doc.put("id", docId);
        doc.put("questionId", docId);
        doc.put("title", "真实 MySQL 错题");
        doc.put("updatedAt", ts);

        assertTrue(db.docUpsert(uid, "wrong", docId, JsonUtil.write(doc), ts));
        assertEquals(JsonUtil.write(doc), db.docGet(uid, "wrong", docId));
        assertTrue(db.docsList(uid, "wrong", 10).contains(JsonUtil.write(doc)));

        String hashKey = "u:" + uid + ":wrongs";
        redis.delete(hashKey);
        redis.delete("u:" + uid + ":wrong:hydrated");
        persistence.hydrateHash(uid, "wrong", hashKey);
        ObjectNode hydrated = store.hGetJson(hashKey, docId);
        assertNotNull(hydrated, "缓存缺失时应从 MySQL 回源到 Redis");
        assertEquals("真实 MySQL 错题", JsonUtil.str(hydrated, "title"));

        assertTrue(db.docDelete(uid, "wrong", docId));
        assertNull(db.docGet(uid, "wrong", docId));
    }

    @Test
    void writeThroughAndOutboxReplay() {
        String ts = "2026-01-03T10:00:00";
        String offlineDocId = docId + "_outbox";
        ObjectNode doc = JsonUtil.obj();
        doc.put("id", offlineDocId);
        doc.put("title", "MySQL 故障期间的离线写入");
        doc.put("updatedAt", ts);

        // 模拟 MySQL 写入异常：PersistenceService 应把操作放入 Redis outbox 而不是丢失
        DbService failingDb = new DbService(props) {
            @Override
            public boolean docUpsert(String u, String kind, String id, String dataJson, String updatedAt) {
                throw new IllegalStateException("mysql unavailable");
            }
        };
        PersistenceService offline = new PersistenceService(failingDb, store, new MetricsService(), props);
        offline.persistDoc(uid, "note", offlineDocId, doc, ts);
        assertEquals(1, offline.outboxSize(), "写穿失败后应进入 outbox");
        assertNull(db.docGet(uid, "note", offlineDocId));

        // MySQL 恢复后重放 outbox，文档应落库且队列清空
        ObjectNode flushed = persistence.flushOutbox(10);
        assertEquals(1, flushed.path("flushed").asInt());
        assertEquals(0, flushed.path("pending").asInt());
        assertEquals(0, flushed.path("dead").asInt());
        String raw = db.docGet(uid, "note", offlineDocId);
        assertNotNull(raw);
        assertEquals("MySQL 故障期间的离线写入", JsonUtil.str(JsonUtil.parseObject(raw), "title"));

        assertTrue(db.docDelete(uid, "note", offlineDocId));
        redis.delete("sync:outbox");
        redis.delete("sync:dead");
    }

    @AfterAll
    static void tearDown() {
        try {
            if (db != null) {
                db.docDelete(uid, "wrong", docId);
                db.docDelete(uid, "note", docId + "_outbox");
            }
        } catch (Exception ignored) {
            // ignore cleanup errors
        }
        try (Connection conn = DriverManager.getConnection(
                "jdbc:mysql://" + props.getMysqlHost() + ":" + props.getMysqlPort() + "/" + props.getMysqlDatabase()
                        + "?useUnicode=true&characterEncoding=utf8&serverTimezone=Asia/Shanghai&allowPublicKeyRetrieval=true&useSSL=false",
                props.getMysqlUser(), props.getMysqlPassword())) {
            try (PreparedStatement ps = conn.prepareStatement("DELETE FROM gw_docs WHERE user_id=?")) {
                ps.setString(1, uid);
                ps.executeUpdate();
            }
            try (PreparedStatement ps = conn.prepareStatement("DELETE FROM users WHERE id=?")) {
                ps.setString(1, uid);
                ps.executeUpdate();
            }
        } catch (Exception ignored) {
            // ignore cleanup errors
        }
        if (redis != null) {
            try {
                redis.delete("u:" + uid + ":wrongs");
                redis.delete("u:" + uid + ":wrong:hydrated");
                redis.delete("sync:outbox");
                redis.delete("sync:dead");
            } catch (Exception ignored) {
                // ignore
            }
        }
        if (factory != null) factory.destroy();
    }
}
