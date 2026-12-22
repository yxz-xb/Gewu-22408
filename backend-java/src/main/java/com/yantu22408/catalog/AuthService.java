package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.annotation.Lazy;
import org.springframework.stereotype.Service;

import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Duration;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.List;
import java.util.regex.Pattern;

/** 账号体系：注册 / 登录 / 演示账号 / 微信小程序登录 / JWT 校验 / 个人资料。 */
@Service
public class AuthService {

    private static final Logger log = LoggerFactory.getLogger("yantu.auth");
    private static final Pattern STUDENT_ID_RE = Pattern.compile("^[A-Za-z0-9_-]{4,20}$");
    private static final Pattern LOGIN_NAME_RE = Pattern.compile("^[A-Za-z0-9_-]{4,20}$");
    private static final Pattern COLOR_RE = Pattern.compile("^#[0-9a-fA-F]{6}$");
    private static final Pattern URL_RE = Pattern.compile("^https?://", Pattern.CASE_INSENSITIVE);
    private static final Pattern LOGIN_AUTH = Pattern.compile("(?i)^bearer\\s+(.*)$");

    private static final String DUMMY_SALT = TimeUtil.randomHex(16);
    private static final String DUMMY_HASH = PasswordUtil.hashPassword("yantu-dummy-password", DUMMY_SALT)[0];

    private final RedisStore store;
    private final DbService db;
    private final PersistenceService persistence;
    private final CatalogService catalog;
    private final LearningService learning;
    private final AppProps props;
    private final DemoService demoService;
    private final HttpClient http;

    public AuthService(RedisStore store, DbService db, PersistenceService persistence, CatalogService catalog,
                       LearningService learning, AppProps props, @Lazy DemoService demoService) {
        this.store = store;
        this.db = db;
        this.persistence = persistence;
        this.catalog = catalog;
        this.learning = learning;
        this.props = props;
        this.demoService = demoService;
        this.http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();
    }

    // ---------------------------------------------------------------- user documents

    public ObjectNode publicUser(ObjectNode user) {
        ObjectNode out = user.deepCopy();
        out.remove(List.of("passwordHash", "salt", "tokenVersion", "wechatOpenid"));
        String role = JsonUtil.str(out, "role");
        out.put("role", role.isEmpty() ? "user" : role);
        String name = JsonUtil.str(out, "name");
        out.put("initial", name.isEmpty() ? "同" : name.substring(0, 1));
        out.put("wechatBound", !JsonUtil.str(user, "wechatOpenid").isEmpty());
        return out;
    }

    public ObjectNode newUserDocument(String uid, String name, String studentId, String school, String password,
                                      String email, boolean isDemo) {
        String[] hashed = PasswordUtil.hashPassword(password);
        ObjectNode doc = JsonUtil.obj();
        String ts = TimeUtil.nowIso();
        doc.put("id", uid);
        doc.put("name", name);
        doc.put("studentId", studentId);
        doc.put("school", school);
        doc.put("email", email == null ? "" : email.toLowerCase());
        doc.put("passwordHash", hashed[0]);
        doc.put("salt", hashed[1]);
        doc.put("avatarColor", "#C9502C");
        doc.put("bio", "正在备考 22408，一步一个脚印。");
        doc.put("targetSchoolId", "");
        doc.put("targetSchoolName", "");
        doc.put("targetMajor", "计算机技术（085404）");
        doc.put("examYear", 2028);
        doc.put("examDate", "2027-12-25");
        doc.put("dailyGoalMinutes", 300);
        doc.put("weeklyGoalQuestions", 120);
        ObjectNode prefs = doc.putObject("preferences");
        prefs.put("emailReminder", true);
        prefs.put("sound", false);
        prefs.put("showTimer", true);
        doc.put("role", "user");
        doc.put("tokenVersion", 0);
        doc.put("isDemo", isDemo);
        doc.put("createdAt", ts);
        doc.put("updatedAt", ts);
        return doc;
    }

    public ObjectNode loadUser(String uid) {
        if (uid == null || uid.isBlank()) return null;
        ObjectNode cached = store.getJson("user:" + uid);
        if (cached != null) {
            if (JsonUtil.str(cached, "role").isEmpty()) cached.put("role", "user");
            return cached;
        }
        if (props.mysqlActive()) {
            try {
                ObjectNode user = db.userGet(uid);
                if (user != null) {
                    if (JsonUtil.str(user, "role").isEmpty()) user.put("role", "user");
                    store.setJson("user:" + uid, user);
                    if (!JsonUtil.str(user, "studentId").isEmpty()) store.set("student:" + JsonUtil.str(user, "studentId"), uid);
                    store.sAdd("users:index", uid);
                    if (!JsonUtil.str(user, "wechatOpenid").isEmpty()) store.set("wechat:" + JsonUtil.str(user, "wechatOpenid"), uid);
                    return user;
                }
            } catch (Exception e) {
                log.debug("MySQL 读取用户失败: {}", e.getMessage());
            }
        }
        return null;
    }

    public ObjectNode findUserByStudentId(String studentId) {
        if (studentId == null) return null;
        String uid = store.get("student:" + studentId);
        if (uid != null && !uid.isEmpty()) {
            ObjectNode user = loadUser(uid);
            if (user != null) return user;
        }
        if (props.mysqlActive()) {
            try {
                ObjectNode user = db.userGetByStudent(studentId);
                if (user != null) {
                    String id = JsonUtil.str(user, "id");
                    store.setJson("user:" + id, user);
                    store.set("student:" + studentId, id);
                    store.sAdd("users:index", id);
                    return user;
                }
            } catch (Exception e) {
                log.debug("MySQL 按学号查询失败: {}", e.getMessage());
            }
        }
        return null;
    }

    public void saveUser(ObjectNode user) {
        if (JsonUtil.str(user, "role").isEmpty()) user.put("role", "user");
        String uid = JsonUtil.str(user, "id");
        store.setJson("user:" + uid, user);
        String sid = JsonUtil.str(user, "studentId");
        if (!sid.isEmpty()) store.set("student:" + sid, uid);
        store.sAdd("users:index", uid);
        if (!JsonUtil.str(user, "wechatOpenid").isEmpty()) store.set("wechat:" + JsonUtil.str(user, "wechatOpenid"), uid);
        persistence.persistUser(user);
    }

    public String createToken(ObjectNode user) {
        return JwtUtil.createToken(JsonUtil.str(user, "id"), JsonUtil.intOf(user, "tokenVersion", 0),
                props.getJwtSecret(), props.getJwtExpireHours());
    }

    public ObjectNode authPayload(ObjectNode user) {
        ObjectNode out = JsonUtil.obj();
        out.put("token", createToken(user));
        out.set("user", publicUser(user));
        return out;
    }

    public ObjectNode currentUser(String authorization) {
        if (authorization == null || authorization.isBlank()) throw ApiException.unauthorized("请先登录");
        var m = LOGIN_AUTH.matcher(authorization);
        if (!m.matches()) throw ApiException.unauthorized("请先登录");
        String token = m.group(1).trim();
        ObjectNode claims = JwtUtil.decodeToken(token, props.getJwtSecret());
        String uid = claims == null ? null : JsonUtil.str(claims, "sub");
        if (uid == null || uid.isEmpty()) throw ApiException.unauthorized("登录状态已失效，请重新登录");
        ObjectNode user = loadUser(uid);
        if (user == null) throw ApiException.unauthorized("用户不存在，请重新登录");
        if (JsonUtil.intOf(claims, "tv", 0) != JsonUtil.intOf(user, "tokenVersion", 0)) {
            throw ApiException.unauthorized("登录状态已失效，请重新登录");
        }
        if (JsonUtil.boolOf(user, "disabled", false)) {
            throw ApiException.forbidden("账号已被停用，如有疑问请联系管理员");
        }
        return user;
    }

    public ObjectNode requireAdmin(ObjectNode user) {
        if (!"admin".equals(JsonUtil.str(user, "role"))) throw ApiException.forbidden("需要管理员权限");
        return user;
    }

    // ---------------------------------------------------------------- auth flows

    private String cleanSchool(String value) {
        String school = value == null ? "" : value.trim();
        if (school.isEmpty()) throw ApiException.badRequest("请填写所在学校");
        if (school.length() > 30) throw ApiException.badRequest("学校名称不能超过 30 个字符");
        return school;
    }

    public ObjectNode register(ObjectNode body) {
        String school = cleanSchool(JsonUtil.str(body, "school"));
        String studentId = JsonUtil.str(body, "studentId").trim();
        if (!STUDENT_ID_RE.matcher(studentId).matches()) {
            throw ApiException.badRequest("学号需为 4—20 位字母、数字、连字符或下划线");
        }
        String password = JsonUtil.str(body, "password");
        if (password.length() < 6) throw ApiException.badRequest("密码至少需要 6 位");
        if (findUserByStudentId(studentId) != null) throw ApiException.conflict("该学号已注册，可直接登录");
        String uid = TimeUtil.newId("u", 12);
        String nickname = body.has("name") && !body.get("name").isNull() ? JsonUtil.str(body, "name").trim() : "";
        if (nickname.isEmpty()) nickname = studentId;
        if (nickname.length() > 20) throw ApiException.badRequest("姓名/昵称不能超过 20 个字符");
        ObjectNode user = newUserDocument(uid, nickname, studentId, school, password, "", false);
        user.put("avatarColor", TimeUtil.avatarColor(nickname));
        saveUser(user);
        return authPayload(user);
    }

    public ObjectNode login(ObjectNode body) {
        String studentId = JsonUtil.str(body, "studentId").trim();
        String password = JsonUtil.str(body, "password");
        ObjectNode user = findUserByStudentId(studentId);
        if (user == null && studentId.equals(props.getDemoStudentId()) && password.equals(props.getDemoPassword())
                && props.isAllowDemoLogin() && props.isSeedDemo()) {
            user = demoService.ensureDemo();
        }
        if (user == null) {
            PasswordUtil.verifyPassword(password, DUMMY_SALT, DUMMY_HASH);
            throw ApiException.unauthorized("学号或密码不正确");
        }
        if (!PasswordUtil.verifyPassword(password, JsonUtil.str(user, "salt"), JsonUtil.str(user, "passwordHash"))) {
            throw ApiException.unauthorized("学号或密码不正确");
        }
        return authPayload(user);
    }

    public ObjectNode demoLogin() {
        if (!props.isAllowDemoLogin()) throw ApiException.forbidden("演示账号登录已关闭");
        if (!props.isSeedDemo()) throw ApiException.forbidden("演示账号已被禁用");
        ObjectNode user = demoService.ensureDemo();
        return authPayload(user);
    }

    public ObjectNode changePassword(ObjectNode user, ObjectNode body) {
        String oldPassword = JsonUtil.str(body, "oldPassword");
        String newPassword = JsonUtil.str(body, "newPassword");
        if (!PasswordUtil.verifyPassword(oldPassword, JsonUtil.str(user, "salt"), JsonUtil.str(user, "passwordHash"))) {
            throw ApiException.badRequest("原密码不正确");
        }
        if (newPassword.equals(oldPassword)) throw ApiException.badRequest("新密码不能与原密码相同");
        if (newPassword.length() < 6) throw ApiException.badRequest("新密码至少需要 6 位");
        String[] hashed = PasswordUtil.hashPassword(newPassword);
        user.put("passwordHash", hashed[0]);
        user.put("salt", hashed[1]);
        user.put("tokenVersion", JsonUtil.intOf(user, "tokenVersion", 0) + 1);
        user.put("updatedAt", TimeUtil.nowIso());
        saveUser(user);
        ObjectNode out = JsonUtil.obj();
        out.put("ok", true);
        out.put("token", createToken(user));
        return out;
    }

    public ObjectNode updateProfile(ObjectNode user, ObjectNode body) {
        if (body.has("name") && !body.get("name").isNull()) {
            String name = JsonUtil.str(body, "name").trim();
            if (name.isEmpty() || name.length() > 20) throw ApiException.badRequest("昵称长度需在 1—20 个字符之间");
            user.put("name", name);
        }
        if (body.has("school") && !body.get("school").isNull()) {
            user.put("school", cleanSchool(JsonUtil.str(body, "school")));
        }
        if (body.has("bio") && !body.get("bio").isNull()) {
            String bio = JsonUtil.str(body, "bio").trim();
            user.put("bio", bio.length() > 200 ? bio.substring(0, 200) : bio);
        }
        if (body.has("avatarColor") && !body.get("avatarColor").isNull()) {
            String color = JsonUtil.str(body, "avatarColor");
            if (COLOR_RE.matcher(color).matches()) user.put("avatarColor", color);
        }
        if (body.has("targetMajor") && !body.get("targetMajor").isNull()) {
            String major = JsonUtil.str(body, "targetMajor").trim();
            user.put("targetMajor", major.length() > 60 ? major.substring(0, 60) : major);
        }
        if (body.has("targetSchoolId") && !body.get("targetSchoolId").isNull()) {
            String schoolId = JsonUtil.str(body, "targetSchoolId");
            if (!schoolId.isEmpty()) {
                ObjectNode school = catalog.school(schoolId);
                user.put("targetSchoolId", JsonUtil.str(school, "id"));
                user.put("targetSchoolName", JsonUtil.str(school, "name"));
            } else {
                user.put("targetSchoolId", "");
                user.put("targetSchoolName", "");
            }
        }
        if (body.has("examYear") && !body.get("examYear").isNull()) {
            int year = JsonUtil.intOf(body, "examYear", -1);
            if (year < 2026 || year > 2035) throw ApiException.badRequest("目标年份需在 2026—2035 之间");
            user.put("examYear", year);
        }
        if (body.has("examDate") && !body.get("examDate").isNull()) {
            String date = JsonUtil.str(body, "examDate");
            try {
                LocalDate.parse(date, DateTimeFormatter.ISO_LOCAL_DATE);
            } catch (DateTimeParseException e) {
                throw ApiException.badRequest("目标日期格式应为 YYYY-MM-DD");
            }
            user.put("examDate", date);
        }
        if (body.has("dailyGoalMinutes") && !body.get("dailyGoalMinutes").isNull()) {
            user.put("dailyGoalMinutes", (int) TimeUtil.clamp(JsonUtil.intOf(body, "dailyGoalMinutes", 300), 30, 900));
        }
        if (body.has("weeklyGoalQuestions") && !body.get("weeklyGoalQuestions").isNull()) {
            user.put("weeklyGoalQuestions", (int) TimeUtil.clamp(JsonUtil.intOf(body, "weeklyGoalQuestions", 120), 10, 1000));
        }
        if (body.has("preferences") && body.get("preferences").isObject()) {
            ObjectNode prefs = JsonUtil.objOf(user, "preferences");
            if (prefs == null) prefs = JsonUtil.obj();
            JsonNode incoming = body.get("preferences");
            for (String k : List.of("emailReminder", "sound", "showTimer")) {
                if (incoming.has(k)) prefs.put(k, JsonUtil.boolOf(incoming, k, false));
            }
            user.set("preferences", prefs);
        }
        user.put("updatedAt", TimeUtil.nowIso());
        saveUser(user);
        ObjectNode out = publicUser(user);
        out.set("stats", learning.quickStats(JsonUtil.str(user, "id")));
        return out;
    }

    // ---------------------------------------------------------------- wechat mini program

    public ObjectNode wechatLogin(ObjectNode body) {
        String code = JsonUtil.str(body, "code").trim();
        if (code.isEmpty()) throw ApiException.badRequest("缺少微信授权 code");
        String openid = wechatOpenid(code, body.has("devId") && !body.get("devId").isNull() ? JsonUtil.str(body, "devId") : null);
        String uid = store.get("wechat:" + openid);
        ObjectNode user = uid != null && !uid.isEmpty() ? loadUser(uid) : null;
        String avatarUrl = JsonUtil.str(body, "avatarUrl").trim();
        if (!avatarUrl.isEmpty() && !URL_RE.matcher(avatarUrl).find()) avatarUrl = "";
        String nickname = JsonUtil.str(body, "nickname").trim();
        if (user == null) {
            uid = TimeUtil.newId("u", 12);
            String displayName = nickname.isEmpty() ? "微信同学" : nickname;
            String sid = "wx_" + openid.substring(0, Math.min(12, openid.length()));
            user = newUserDocument(uid, displayName, sid, "微信用户", TimeUtil.randomToken(32), "", false);
            user.put("wechatOpenid", openid);
            user.put("avatarColor", TimeUtil.avatarColor(displayName));
            if (!avatarUrl.isEmpty()) user.put("avatarUrl", avatarUrl);
            saveUser(user);
        } else {
            boolean changed = false;
            if (!avatarUrl.isEmpty() && !avatarUrl.equals(JsonUtil.str(user, "avatarUrl"))) {
                user.put("avatarUrl", avatarUrl);
                changed = true;
            }
            String curName = JsonUtil.str(user, "name");
            if (!nickname.isEmpty() && (curName.isEmpty() || "微信同学".equals(curName))) {
                user.put("name", nickname);
                user.put("avatarColor", TimeUtil.avatarColor(nickname));
                changed = true;
            }
            if (changed) saveUser(user);
        }
        return authPayload(user);
    }

    private String wechatOpenid(String code, String devId) {
        boolean both = !AppProps.isBlank(props.getWxAppid()) && !AppProps.isBlank(props.getWxSecret());
        boolean devFallback = props.isWxDevMode() || !both;
        if (devFallback && !props.isProduction()) {
            String seed = devId != null && !devId.isBlank() ? devId.trim() : code;
            return "dev_" + seed.trim();
        }
        if (!both) throw new ApiException(503, "微信登录尚未配置");
        try {
            String url = "https://api.weixin.qq.com/sns/jscode2session?appid="
                    + URLEncoder.encode(props.getWxAppid(), StandardCharsets.UTF_8)
                    + "&secret=" + URLEncoder.encode(props.getWxSecret(), StandardCharsets.UTF_8)
                    + "&js_code=" + URLEncoder.encode(code, StandardCharsets.UTF_8)
                    + "&grant_type=authorization_code";
            HttpRequest req = HttpRequest.newBuilder(URI.create(url)).timeout(Duration.ofSeconds(5)).GET().build();
            HttpResponse<String> resp = http.send(req, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            JsonNode data = JsonUtil.parse(resp.body());
            String openid = data == null ? "" : JsonUtil.str(data, "openid");
            if (openid.isEmpty()) {
                String errmsg = data == null ? "" : JsonUtil.str(data, "errmsg");
                throw ApiException.badRequest("微信授权失败：" + (errmsg.isEmpty() ? "无效 code" : errmsg));
            }
            return openid;
        } catch (ApiException e) {
            throw e;
        } catch (Exception e) {
            throw new ApiException(502, "微信服务暂不可用，请稍后重试");
        }
    }

    // ---------------------------------------------------------------- admin bootstrap

    public String adminUid(String username) {
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-1");
            byte[] digest = md.digest(("admin:" + username).getBytes(StandardCharsets.UTF_8));
            return "u_a" + TimeUtil.hex(digest).substring(0, 12);
        } catch (Exception e) {
            return "u_a" + TimeUtil.newId("x", 12).substring(2);
        }
    }

    public ObjectNode ensureAdminAccount() {
        String username = props.getAdminUsername() == null ? "" : props.getAdminUsername().trim();
        String password = props.getAdminPassword() == null ? "" : props.getAdminPassword();
        if (username.isEmpty() || password.isEmpty()) return null;
        try {
            ObjectNode existing = findUserByStudentId(username);
            if (existing != null) return existing;
            if (!LOGIN_NAME_RE.matcher(username).matches()) {
                log.error("管理员引导账号创建失败：登录名需为 4—20 位字母、数字、连字符或下划线");
                return null;
            }
            if (password.length() < 6) {
                log.error("管理员引导账号创建失败：密码至少 6 位");
                return null;
            }
            String name = AppProps.isBlank(props.getAdminName()) ? "管理员" : props.getAdminName().trim();
            ObjectNode user = newUserDocument(adminUid(username), name, username, "", password, "", false);
            user.put("role", "admin");
            user.put("bio", "");
            user.put("isAdminAccount", true);
            saveUser(user);
            log.warn("已按 ADMIN_USERNAME 创建管理员账号：{}", username);
            return user;
        } catch (Exception e) {
            log.error("管理员引导账号创建失败：{}", e.getMessage());
            return null;
        }
    }

    public void demoteDemoOnStartup() {
        try {
            ObjectNode user = loadUser(props.getDemoUid());
            if (user != null && JsonUtil.boolOf(user, "isDemo", false) && "admin".equals(JsonUtil.str(user, "role"))) {
                user.put("role", "user");
                user.put("updatedAt", TimeUtil.nowIso());
                saveUser(user);
            }
        } catch (Exception e) {
            log.warn("demo 权限降级跳过：{}", e.getMessage());
        }
    }
}
