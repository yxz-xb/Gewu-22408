package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * MySQL 持久化层：users 表保持兼容历史结构，其余个人学习数据统一落在 gw_docs 通用 JSON 文档表
 * （kind = note / vocab / wrong / attempt / override / audit）。MySQL 未配置或不可用时自动降级 Redis。
 */
@Service
public class DbService {

    private static final Logger log = LoggerFactory.getLogger("yantu.db");
    private static final long RETRY_MS = 15_000L;

    private final AppProps props;
    private final Object lock = new Object();
    private volatile boolean connected = false;
    private volatile long checkedAt = 0L;
    private HikariDataSource ds;
    private JdbcTemplate jdbc;

    public DbService(AppProps props) {
        this.props = props;
    }

    // ---------------------------------------------------------------- availability & schema

    public boolean isActive() {
        return props.mysqlActive();
    }

    public boolean isConnected() {
        return connected;
    }

    public boolean available() {
        if (!props.mysqlActive()) return false;
        long now = System.currentTimeMillis();
        if (checkedAt > 0 && now - checkedAt < RETRY_MS) return connected;
        synchronized (lock) {
            now = System.currentTimeMillis();
            if (checkedAt > 0 && now - checkedAt < RETRY_MS) return connected;
            if (connected && jdbc != null) {
                checkedAt = now;
                return true;
            }
            try {
                ensureSchema();
                connected = true;
            } catch (Exception e) {
                connected = false;
                closeQuietly();
                log.warn("MySQL 不可用，降级使用 Redis: {}", e.getMessage());
            }
            checkedAt = System.currentTimeMillis();
            return connected;
        }
    }

    public boolean ensureSchemaNow() {
        synchronized (lock) {
            try {
                ensureSchema();
                connected = true;
                checkedAt = System.currentTimeMillis();
                return true;
            } catch (Exception e) {
                connected = false;
                checkedAt = System.currentTimeMillis();
                log.warn("MySQL 初始化失败: {}", e.getMessage());
                return false;
            }
        }
    }

    private void ensureSchema() throws Exception {
        if (jdbc == null) {
            jdbc = new JdbcTemplate(buildDataSource());
        }
        try {
            jdbc.queryForObject("SELECT 1", Integer.class);
        } catch (Exception e) {
            String msg = String.valueOf(e.getMessage());
            if (msg.contains("Unknown database") || msg.contains("unknown database")) {
                createDatabase();
                closeQuietly();
                jdbc = new JdbcTemplate(buildDataSource());
                jdbc.queryForObject("SELECT 1", Integer.class);
            } else {
                throw e;
            }
        }
        jdbc.execute("""
                CREATE TABLE IF NOT EXISTS users (
                  id VARCHAR(40) PRIMARY KEY,
                  student_id VARCHAR(40) NOT NULL,
                  name VARCHAR(64) NOT NULL DEFAULT '',
                  school VARCHAR(128) NOT NULL DEFAULT '',
                  email VARCHAR(128) NOT NULL DEFAULT '',
                  password_hash VARCHAR(128) NOT NULL DEFAULT '',
                  salt VARCHAR(64) NOT NULL DEFAULT '',
                  avatar_color VARCHAR(16) NOT NULL DEFAULT '#C9502C',
                  target_school_id VARCHAR(40) NOT NULL DEFAULT '',
                  target_school_name VARCHAR(128) NOT NULL DEFAULT '',
                  is_demo TINYINT(1) NOT NULL DEFAULT 0,
                  role VARCHAR(16) NOT NULL DEFAULT 'user',
                  data LONGTEXT NOT NULL,
                  created_at VARCHAR(32) NOT NULL DEFAULT '',
                  updated_at VARCHAR(32) NOT NULL DEFAULT '',
                  UNIQUE KEY uq_users_student (student_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """);
        jdbc.execute("""
                CREATE TABLE IF NOT EXISTS gw_docs (
                  user_id VARCHAR(64) NOT NULL,
                  kind VARCHAR(24) NOT NULL,
                  doc_id VARCHAR(160) NOT NULL,
                  data LONGTEXT NOT NULL,
                  updated_at VARCHAR(32) NOT NULL DEFAULT '',
                  PRIMARY KEY (user_id, kind, doc_id),
                  KEY idx_gw_docs_kind_updated (kind, updated_at)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """);
    }

    private void createDatabase() throws Exception {
        String serverUrl = "jdbc:mysql://" + props.getMysqlHost() + ":" + props.getMysqlPort()
                + "/?useUnicode=true&characterEncoding=utf8&serverTimezone=Asia/Shanghai&allowPublicKeyRetrieval=true&useSSL=false&connectTimeout=2000";
        try (Connection conn = DriverManager.getConnection(serverUrl, props.getMysqlUser(), props.getMysqlPassword());
             Statement st = conn.createStatement()) {
            st.execute("CREATE DATABASE IF NOT EXISTS `" + props.getMysqlDatabase().replace("`", "")
                    + "` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci");
        }
    }

    private HikariDataSource buildDataSource() {
        HikariConfig cfg = new HikariConfig();
        cfg.setJdbcUrl("jdbc:mysql://" + props.getMysqlHost() + ":" + props.getMysqlPort() + "/" + props.getMysqlDatabase()
                + "?useUnicode=true&characterEncoding=utf8&serverTimezone=Asia/Shanghai&allowPublicKeyRetrieval=true&useSSL=false&connectTimeout=2000&socketTimeout=12000");
        cfg.setUsername(props.getMysqlUser());
        cfg.setPassword(props.getMysqlPassword());
        cfg.setMaximumPoolSize(8);
        cfg.setMinimumIdle(0);
        cfg.setConnectionTimeout(2000);
        cfg.setValidationTimeout(1500);
        cfg.setInitializationFailTimeout(-1);
        cfg.setPoolName("yantu-mysql");
        ds = new HikariDataSource(cfg);
        return ds;
    }

    private void closeQuietly() {
        if (ds != null) {
            try {
                ds.close();
            } catch (Exception ignored) {
                // ignore
            }
            ds = null;
        }
        jdbc = null;
    }

    public ObjectNode status() {
        ObjectNode out = JsonUtil.obj();
        out.put("enabled", props.mysqlActive());
        out.put("connected", connected);
        out.put("database", props.mysqlActive() ? props.getMysqlDatabase() : "");
        out.put("host", props.mysqlActive() ? props.getMysqlHost() : "");
        return out;
    }

    private JdbcTemplate requireJdbc() {
        if (!available() || jdbc == null) throw new IllegalStateException("mysql unavailable");
        return jdbc;
    }

    // ---------------------------------------------------------------- users

    private static List<Map<String, Object>> query(JdbcTemplate jdbc, String sql, Object... args) {
        List<Map<String, Object>> rows = new ArrayList<>();
        jdbc.query(sql, rs -> {
            ResultSetMetaData meta = rs.getMetaData();
            Map<String, Object> row = new LinkedHashMap<>();
            for (int i = 1; i <= meta.getColumnCount(); i++) {
                row.put(meta.getColumnLabel(i).toLowerCase(), rs.getObject(i));
            }
            rows.add(row);
        }, args);
        return rows;
    }

    private static String colStr(Map<String, Object> row, String key) {
        Object v = row.get(key);
        return v == null ? "" : String.valueOf(v);
    }

    private ObjectNode decodeUser(Map<String, Object> row) {
        if (row == null) return null;
        String raw = colStr(row, "data");
        ObjectNode doc = JsonUtil.parseObject(raw);
        if (doc == null) doc = JsonUtil.obj();
        doc.put("id", colStr(row, "id"));
        String[][] cols = {
                {"student_id", "studentId"}, {"name", "name"}, {"school", "school"}, {"email", "email"},
                {"password_hash", "passwordHash"}, {"salt", "salt"}, {"avatar_color", "avatarColor"},
                {"target_school_id", "targetSchoolId"}, {"target_school_name", "targetSchoolName"},
        };
        for (String[] pair : cols) {
            Object v = row.get(pair[0]);
            if (v != null && !String.valueOf(v).isEmpty()) doc.put(pair[1], String.valueOf(v));
        }
        doc.put("isDemo", toBool(row.get("is_demo")));
        String role = colStr(row, "role");
        doc.put("role", role.isEmpty() ? JsonUtil.str(doc, "role", "user") : role);
        if (doc.path("role").asText("").isEmpty()) doc.put("role", "user");
        doc.put("createdAt", colStr(row, "created_at").isEmpty() ? JsonUtil.str(doc, "createdAt", "") : colStr(row, "created_at"));
        doc.put("updatedAt", colStr(row, "updated_at").isEmpty() ? JsonUtil.str(doc, "updatedAt", "") : colStr(row, "updated_at"));
        return doc;
    }

    private static boolean toBool(Object v) {
        if (v == null) return false;
        if (v instanceof Boolean b) return b;
        if (v instanceof Number n) return n.intValue() != 0;
        String s = String.valueOf(v).trim().toLowerCase();
        return s.equals("1") || s.equals("true") || s.equals("yes");
    }

    public ObjectNode userGet(String uid) {
        if (!available()) return null;
        List<Map<String, Object>> rows = query(jdbc, "SELECT * FROM users WHERE id=?", uid);
        return rows.isEmpty() ? null : decodeUser(rows.get(0));
    }

    public ObjectNode userGetByStudent(String studentId) {
        if (!available()) return null;
        List<Map<String, Object>> rows = query(jdbc, "SELECT * FROM users WHERE student_id=?", studentId);
        return rows.isEmpty() ? null : decodeUser(rows.get(0));
    }

    public boolean userSave(ObjectNode user) {
        JdbcTemplate j = requireJdbc();
        String sql = """
                INSERT INTO users (id, student_id, name, school, email, password_hash, salt, avatar_color,
                                   target_school_id, target_school_name, is_demo, role, data, created_at, updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON DUPLICATE KEY UPDATE
                  student_id=VALUES(student_id), name=VALUES(name), school=VALUES(school), email=VALUES(email),
                  password_hash=VALUES(password_hash), salt=VALUES(salt), avatar_color=VALUES(avatar_color),
                  target_school_id=VALUES(target_school_id), target_school_name=VALUES(target_school_name),
                  is_demo=VALUES(is_demo), role=VALUES(role), data=VALUES(data), updated_at=VALUES(updated_at)
                """;
        j.update(sql,
                JsonUtil.str(user, "id"), JsonUtil.str(user, "studentId"), JsonUtil.str(user, "name"),
                JsonUtil.str(user, "school"), JsonUtil.str(user, "email"), JsonUtil.str(user, "passwordHash"),
                JsonUtil.str(user, "salt"), JsonUtil.str(user, "avatarColor", "#C9502C"),
                JsonUtil.str(user, "targetSchoolId"), JsonUtil.str(user, "targetSchoolName"),
                JsonUtil.boolOf(user, "isDemo", false) ? 1 : 0,
                JsonUtil.str(user, "role", "user").isEmpty() ? "user" : JsonUtil.str(user, "role", "user"),
                JsonUtil.write(user), JsonUtil.str(user, "createdAt"), JsonUtil.str(user, "updatedAt"));
        return true;
    }

    public List<ObjectNode> userList(String q, String role, int limit) {
        if (!available()) return List.of();
        StringBuilder sql = new StringBuilder("SELECT * FROM users WHERE 1=1");
        List<Object> params = new ArrayList<>();
        String kw = q == null ? "" : q.trim();
        if (!kw.isEmpty()) {
            sql.append(" AND (student_id LIKE ? OR name LIKE ? OR school LIKE ?)");
            String like = "%" + kw + "%";
            params.add(like);
            params.add(like);
            params.add(like);
        }
        String r = role == null ? "" : role.trim();
        if (!r.isEmpty()) {
            sql.append(" AND role=?");
            params.add(r);
        }
        sql.append(" ORDER BY created_at DESC LIMIT ?");
        params.add(Math.max(1, Math.min(limit, 500)));
        List<Map<String, Object>> rows = query(jdbc, sql.toString(), params.toArray());
        List<ObjectNode> out = new ArrayList<>();
        for (Map<String, Object> row : rows) {
            ObjectNode doc = decodeUser(row);
            ObjectNode item = JsonUtil.obj();
            item.put("id", colStr(row, "id"));
            item.put("studentId", colStr(row, "student_id"));
            item.put("name", colStr(row, "name"));
            item.put("school", colStr(row, "school"));
            item.put("email", colStr(row, "email"));
            item.put("role", colStr(row, "role").isEmpty() ? "user" : colStr(row, "role"));
            item.put("isDemo", toBool(row.get("is_demo")));
            item.put("createdAt", colStr(row, "created_at"));
            item.put("updatedAt", colStr(row, "updated_at"));
            item.put("targetSchoolName", doc == null ? "" : JsonUtil.str(doc, "targetSchoolName"));
            ObjectNode data = item.putObject("data");
            if (doc != null) {
                if (doc.has("targetSchoolName")) data.put("targetSchoolName", JsonUtil.str(doc, "targetSchoolName"));
                if (doc.has("examYear")) data.put("examYear", JsonUtil.intOf(doc, "examYear", 0));
                if (doc.has("bio")) data.put("bio", JsonUtil.str(doc, "bio"));
            }
            ObjectNode stats = item.putObject("stats");
            stats.put("notes", 0);
            stats.put("vocab", 0);
            out.add(item);
        }
        return out;
    }

    public ObjectNode userSetRole(String uid, String role) {
        JdbcTemplate j = requireJdbc();
        int n = j.update("UPDATE users SET role=? WHERE id=?", role, uid);
        if (n == 0) return null;
        List<Map<String, Object>> rows = query(j, "SELECT * FROM users WHERE id=?", uid);
        return rows.isEmpty() ? null : decodeUser(rows.get(0));
    }

    // ---------------------------------------------------------------- generic docs

    public boolean docUpsert(String uid, String kind, String docId, String dataJson, String updatedAt) {
        JdbcTemplate j = requireJdbc();
        j.update("""
                INSERT INTO gw_docs (user_id, kind, doc_id, data, updated_at)
                VALUES (?,?,?,?,?)
                ON DUPLICATE KEY UPDATE data=VALUES(data), updated_at=VALUES(updated_at)
                """, uid, kind, docId, dataJson, updatedAt == null ? "" : updatedAt);
        return true;
    }

    public boolean docDelete(String uid, String kind, String docId) {
        JdbcTemplate j = requireJdbc();
        j.update("DELETE FROM gw_docs WHERE user_id=? AND kind=? AND doc_id=?", uid, kind, docId);
        return true;
    }

    public String docGet(String uid, String kind, String docId) {
        if (!available()) return null;
        List<Map<String, Object>> rows = query(jdbc,
                "SELECT data FROM gw_docs WHERE user_id=? AND kind=? AND doc_id=?", uid, kind, docId);
        return rows.isEmpty() ? null : colStr(rows.get(0), "data");
    }

    public List<String> docsList(String uid, String kind, int limit) {
        if (!available()) return List.of();
        StringBuilder sql = new StringBuilder("SELECT data FROM gw_docs WHERE user_id=? AND kind=? ORDER BY updated_at DESC");
        List<Object> params = new ArrayList<>();
        params.add(uid);
        params.add(kind);
        if (limit > 0) {
            sql.append(" LIMIT ?");
            params.add(limit);
        }
        List<Map<String, Object>> rows = query(jdbc, sql.toString(), params.toArray());
        List<String> out = new ArrayList<>();
        for (Map<String, Object> row : rows) out.add(colStr(row, "data"));
        return out;
    }

    public List<String> docsByKind(String kind, int limit) {
        if (!available()) return List.of();
        List<Map<String, Object>> rows = query(jdbc,
                "SELECT data FROM gw_docs WHERE kind=? ORDER BY updated_at DESC LIMIT ?", kind, Math.max(1, Math.min(limit, 500)));
        List<String> out = new ArrayList<>();
        for (Map<String, Object> row : rows) out.add(colStr(row, "data"));
        return out;
    }

    public ObjectNode tableCounts() {
        ObjectNode out = JsonUtil.obj();
        if (!available()) return out;
        try {
            Integer users = jdbc.queryForObject("SELECT COUNT(*) FROM users", Integer.class);
            out.put("users", users == null ? 0 : users);
        } catch (Exception e) {
            out.put("users", 0);
        }
        String[][] mapping = {
                {"wrong_questions", "wrong"}, {"notes", "note"}, {"vocab", "vocab"},
                {"attempts", "attempt"}, {"content_overrides", "override"}, {"admin_audit_logs", "audit"},
        };
        for (String[] pair : mapping) {
            try {
                Integer n = jdbc.queryForObject("SELECT COUNT(*) FROM gw_docs WHERE kind=?", Integer.class, pair[1]);
                out.put(pair[0], n == null ? 0 : n);
            } catch (Exception e) {
                out.put(pair[0], 0);
            }
        }
        return out;
    }
}
