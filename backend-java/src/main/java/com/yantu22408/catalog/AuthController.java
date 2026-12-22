package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.node.ObjectNode;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Set;

@RestController
@RequestMapping("/api")
public class AuthController {

    private static final Set<String> WEB_VITAL_NAMES = Set.of("LCP", "FCP", "CLS", "INP", "TTFB");

    private final AuthService auth;
    private final LearningService learning;
    private final RedisStore store;
    private final RateLimiter rateLimiter;
    private final MetricsService metrics;
    private final AppProps props;
    private final DbService db;
    private final PersistenceService persistence;
    private final AiClient aiClient;

    public AuthController(AuthService auth, LearningService learning, RedisStore store, RateLimiter rateLimiter,
                          MetricsService metrics, AppProps props, DbService db, PersistenceService persistence,
                          AiClient aiClient) {
        this.auth = auth;
        this.learning = learning;
        this.store = store;
        this.rateLimiter = rateLimiter;
        this.metrics = metrics;
        this.props = props;
        this.db = db;
        this.persistence = persistence;
        this.aiClient = aiClient;
    }

    @PostMapping("/auth/register")
    public ObjectNode register(@RequestBody ObjectNode body, HttpServletRequest request) {
        rateLimiter.check(request, "register", 10);
        return auth.register(body);
    }

    @PostMapping("/auth/login")
    public ObjectNode login(@RequestBody ObjectNode body, HttpServletRequest request) {
        rateLimiter.check(request, "login", 20);
        return auth.login(body);
    }

    @PostMapping("/auth/demo")
    public ObjectNode demo(HttpServletRequest request) {
        if (!props.isAllowDemoLogin()) throw ApiException.forbidden("演示账号登录已关闭");
        if (!props.isSeedDemo()) throw ApiException.forbidden("演示账号已被禁用");
        rateLimiter.check(request, "demo", 30);
        return auth.demoLogin();
    }

    @GetMapping("/auth/me")
    public ObjectNode me(@CurrentUser ObjectNode user) {
        ObjectNode out = auth.publicUser(user);
        out.set("stats", learning.quickStats(JsonUtil.str(user, "id")));
        return out;
    }

    @PostMapping("/profile/password")
    public ObjectNode changePassword(@RequestBody ObjectNode body, @CurrentUser ObjectNode user, HttpServletRequest request) {
        rateLimiter.check(request, "password", 10);
        return auth.changePassword(user, body);
    }

    @PutMapping("/profile")
    public ObjectNode updateProfile(@RequestBody ObjectNode body, @CurrentUser ObjectNode user) {
        return auth.updateProfile(user, body);
    }

    @GetMapping("/profile/export")
    public ObjectNode exportProfile(@CurrentUser ObjectNode user) {
        return learning.exportProfile(JsonUtil.str(user, "id"), auth.publicUser(user));
    }

    @PostMapping("/auth/wechat")
    public ObjectNode wechat(@RequestBody ObjectNode body, HttpServletRequest request) {
        rateLimiter.check(request, "wxlogin", 20);
        return auth.wechatLogin(body);
    }

    // ---------------------------------------------------------------- health & web vitals

    @GetMapping("/health")
    public ObjectNode health() {
        boolean redisOk = store.ping();
        ObjectNode aiStatus = aiClient.statusOrNull();
        ObjectNode mysqlStatus = db.status();
        ObjectNode payload = JsonUtil.obj();
        payload.put("status", redisOk ? "UP" : "DEGRADED");
        payload.put("redis", redisOk);
        payload.put("redisMode", "redis");
        ObjectNode mysql = payload.putObject("mysql");
        mysql.put("enabled", mysqlStatus.path("enabled").asBoolean(false));
        mysql.put("connected", mysqlStatus.path("connected").asBoolean(false));
        payload.put("java", true);
        payload.put("llm", aiStatus != null && JsonUtil.boolOf(aiStatus, "configured", false));
        if (!props.isProduction()) {
            payload.set("mysql", mysqlStatus);
            payload.set("sync", persistence.outboxStats());
            if (aiStatus != null) {
                if (aiStatus.has("rag") && aiStatus.get("rag").isObject()) payload.set("rag", aiStatus.get("rag").deepCopy());
                else payload.set("rag", fallbackRag());
                payload.put("freeLlm", JsonUtil.boolOf(aiStatus, "freeLlm", false));
                if (aiStatus.has("aiProvider") && aiStatus.get("aiProvider").isObject()) {
                    payload.set("aiProvider", aiStatus.get("aiProvider").deepCopy());
                } else {
                    payload.set("aiProvider", JsonUtil.obj());
                }
            } else {
                payload.set("rag", fallbackRag());
                payload.put("freeLlm", false);
                payload.set("aiProvider", JsonUtil.obj());
            }
        }
        if (props.isProduction()) {
            payload.remove("sync");
        }
        return payload;
    }

    private ObjectNode fallbackRag() {
        ObjectNode rag = JsonUtil.obj();
        rag.put("built", false);
        rag.put("docs", 0);
        rag.put("dim", 0);
        rag.set("byType", JsonUtil.obj());
        return rag;
    }

    @PostMapping("/metrics/web-vitals")
    public ObjectNode webVitals(@RequestBody ObjectNode body, HttpServletRequest request) {
        rateLimiter.check(request, "web_vitals", 120);
        String name = JsonUtil.str(body, "name").trim().toUpperCase();
        if (!WEB_VITAL_NAMES.contains(name)) throw ApiException.badRequest("不支持的指标名称");
        if (!body.has("value") || body.get("value").isNull() || !body.get("value").isNumber()) {
            throw ApiException.badRequest("value 必须为数字");
        }
        double value = TimeUtil.clamp(body.get("value").asDouble(), 0.0, 600000.0);
        String listKey = "metrics:web_vitals:" + name;
        store.rPush(listKey, String.format(java.util.Locale.ROOT, "%.3f", value));
        store.lTrim(listKey, -500, -1);
        store.hIncrBy("metrics:web_vitals:count", name, 1);
        metrics.inc("web_vitals_" + name + "_total");
        ObjectNode out = JsonUtil.obj();
        out.put("accepted", true);
        out.put("name", name);
        return out;
    }

    @GetMapping("/metrics")
    public ObjectNode metricsJson(@AdminUser ObjectNode admin) {
        ObjectNode snap = metrics.snapshot();
        snap.set("webVitals", webVitalsSummary());
        snap.set("sync", persistence.outboxStats());
        try {
            ObjectNode overview = aiClient.getJson("/internal/ai/overview");
            if (overview.has("rag") && overview.get("rag").isObject()) snap.set("rag", overview.get("rag").deepCopy());
            else snap.set("rag", fallbackRag());
            if (overview.has("ai") && overview.get("ai").isObject()) snap.set("ai", overview.get("ai").deepCopy());
            else snap.set("ai", JsonUtil.obj());
        } catch (Exception e) {
            snap.set("rag", fallbackRag());
            snap.set("ai", JsonUtil.obj());
        }
        return snap;
    }

    @GetMapping("/metrics/prometheus")
    public org.springframework.http.ResponseEntity<String> prometheus(HttpServletRequest request) {
        String key = request.getHeader("X-Internal-Key");
        String expected = props.getInternalKey();
        boolean ok = key != null && expected != null && !expected.isEmpty()
                && java.security.MessageDigest.isEqual(key.getBytes(java.nio.charset.StandardCharsets.UTF_8),
                expected.getBytes(java.nio.charset.StandardCharsets.UTF_8));
        if (!ok) throw ApiException.forbidden("需要内部采集密钥");
        return org.springframework.http.ResponseEntity.ok()
                .contentType(org.springframework.http.MediaType.parseMediaType("text/plain; version=0.0.4;charset=UTF-8"))
                .body(metrics.prometheusText());
    }

    public com.fasterxml.jackson.databind.node.ArrayNode webVitalsSummary() {
        var out = JsonUtil.arr();
        var counts = store.hGetAllRaw("metrics:web_vitals:count");
        var names = new java.util.TreeSet<>(WEB_VITAL_NAMES);
        for (String name : names) {
            var raw = store.lRange("metrics:web_vitals:" + name, 0, 499);
            var values = new java.util.ArrayList<Double>();
            for (String v : raw) {
                try {
                    values.add(Double.parseDouble(v));
                } catch (Exception ignored) {
                    // ignore
                }
            }
            if (values.isEmpty()) continue;
            values.sort(Double::compare);
            int count = values.size();
            if (counts.containsKey(name)) {
                try {
                    count = Integer.parseInt(counts.get(name));
                } catch (Exception ignored) {
                    // ignore
                }
            }
            ObjectNode row = out.addObject();
            row.put("name", name);
            row.put("count", count);
            row.put("p50", pct(values, 0.50));
            row.put("p75", pct(values, 0.75));
            row.put("p95", pct(values, 0.95));
            row.put("samples", values.size());
        }
        return out;
    }

    private double pct(java.util.List<Double> sorted, double p) {
        int idx = Math.min(sorted.size() - 1, Math.max(0, (int) Math.round((sorted.size() - 1) * p)));
        return Math.round(sorted.get(idx) * 1000.0) / 1000.0;
    }
}
