package com.yantu22408.catalog;

import org.springframework.boot.context.properties.ConfigurationProperties;

import java.util.Arrays;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

@ConfigurationProperties(prefix = "app")
public class AppProps {

    public static final String JWT_SECRET_DEFAULT = "yantu-22408-dev-secret-change-me";
    public static final String INTERNAL_KEY_DEFAULT = "yantu-internal-key";

    private String env = "development";
    private String jwtSecret = JWT_SECRET_DEFAULT;
    private int jwtExpireHours = 168;
    private String internalKey = INTERNAL_KEY_DEFAULT;
    private String staticDir = "frontend/dist";
    private boolean seedDemo = true;
    private boolean allowDemoLogin = true;
    private long maxBodyBytes = 262144;
    private boolean trustProxy = false;
    private String trustedProxies = "127.0.0.1,::1";
    private String corsOrigins = "http://localhost:8000,http://127.0.0.1:8000,http://localhost:5173";
    private String adminUsername = "";
    private String adminPassword = "";
    private String adminName = "管理员";
    private String wxAppid = "";
    private String wxSecret = "";
    private boolean wxDevMode = false;
    private String aiServiceUrl = "http://localhost:8001";
    private boolean mysqlEnabled = true;
    private String mysqlHost = "";
    private int mysqlPort = 3306;
    private String mysqlUser = "root";
    private String mysqlPassword = "";
    private String mysqlDatabase = "yantu22408";
    private int outboxMaxRetries = 5;
    private int outboxMaxSize = 2000;
    private long syncIntervalMs = 10000;
    private String schoolFeedUrl = "";
    private String routeFeedUrl = "";
    private String videoFeedUrl = "";
    private String paperFeedUrl = "";
    private boolean catalogSyncEnabled = true;
    private long catalogSyncIntervalMs = 21600000L;
    private long catalogFeedTimeoutMs = 10000L;
    private int catalogFeedMaxBytes = 20 * 1024 * 1024;
    private int catalogFeedMaxItems = 500;
    private String demoUid = "u_demo22408";
    private String demoStudentId = "202422408";
    private String demoPassword = "22408";
    private String demoEmail = "demo@22408.cn";
    private String demoSchool = "格物大学";

    public boolean isProduction() {
        return "production".equalsIgnoreCase(env == null ? "" : env.trim());
    }

    public boolean mysqlActive() {
        return mysqlEnabled && mysqlHost != null && !mysqlHost.isBlank();
    }

    public boolean wxLoginEnabled() {
        boolean both = !isBlank(wxAppid) && !isBlank(wxSecret);
        return both || (wxDevMode && !isProduction());
    }

    public Set<String> trustedProxySet() {
        return Arrays.stream((trustedProxies == null ? "" : trustedProxies).split(","))
                .map(String::trim).filter(s -> !s.isEmpty()).collect(Collectors.toSet());
    }

    public List<String> corsOriginList() {
        return Arrays.stream((corsOrigins == null ? "" : corsOrigins).split(","))
                .map(String::trim).filter(s -> !s.isEmpty()).collect(Collectors.toList());
    }

    public List<String> productionProblems() {
        java.util.ArrayList<String> problems = new java.util.ArrayList<>();
        if (JWT_SECRET_DEFAULT.equals(jwtSecret) || jwtSecret == null || jwtSecret.length() < 32) {
            problems.add("JWT_SECRET 必须设置为至少 32 位的随机字符串，不能使用默认值");
        }
        if (INTERNAL_KEY_DEFAULT.equals(internalKey) || internalKey == null || internalKey.length() < 16) {
            problems.add("INTERNAL_API_KEY 必须设置为至少 16 位的随机字符串，不能使用默认值");
        }
        if (!adminPassword.isEmpty() && adminPassword.length() < 8) {
            problems.add("ADMIN_PASSWORD 至少 8 位（弱密码只允许在开发环境使用）");
        }
        if (wxDevMode) {
            problems.add("生产环境必须关闭 WX_DEV_MODE");
        }
        if (!isBlank(wxAppid) != !isBlank(wxSecret)) {
            problems.add("WX_APPID 与 WX_SECRET 需要同时配置");
        }
        if (allowDemoLogin || seedDemo) {
            problems.add("生产环境必须设置 ALLOW_DEMO_LOGIN=false 且 SEED_DEMO=false");
        }
        return problems;
    }

    public static boolean isBlank(String s) {
        return s == null || s.trim().isEmpty();
    }

    public String getEnv() { return env; }
    public void setEnv(String env) { this.env = env; }
    public String getJwtSecret() { return jwtSecret; }
    public void setJwtSecret(String jwtSecret) { this.jwtSecret = jwtSecret; }
    public int getJwtExpireHours() { return jwtExpireHours; }
    public void setJwtExpireHours(int jwtExpireHours) { this.jwtExpireHours = jwtExpireHours; }
    public String getInternalKey() { return internalKey; }
    public void setInternalKey(String internalKey) { this.internalKey = internalKey; }
    public String getStaticDir() { return staticDir; }
    public void setStaticDir(String staticDir) { this.staticDir = staticDir; }
    public boolean isSeedDemo() { return seedDemo; }
    public void setSeedDemo(boolean seedDemo) { this.seedDemo = seedDemo; }
    public boolean isAllowDemoLogin() { return allowDemoLogin; }
    public void setAllowDemoLogin(boolean allowDemoLogin) { this.allowDemoLogin = allowDemoLogin; }
    public long getMaxBodyBytes() { return maxBodyBytes; }
    public void setMaxBodyBytes(long maxBodyBytes) { this.maxBodyBytes = maxBodyBytes; }
    public boolean isTrustProxy() { return trustProxy; }
    public void setTrustProxy(boolean trustProxy) { this.trustProxy = trustProxy; }
    public String getTrustedProxies() { return trustedProxies; }
    public void setTrustedProxies(String trustedProxies) { this.trustedProxies = trustedProxies; }
    public String getCorsOrigins() { return corsOrigins; }
    public void setCorsOrigins(String corsOrigins) { this.corsOrigins = corsOrigins; }
    public String getAdminUsername() { return adminUsername; }
    public void setAdminUsername(String adminUsername) { this.adminUsername = adminUsername; }
    public String getAdminPassword() { return adminPassword; }
    public void setAdminPassword(String adminPassword) { this.adminPassword = adminPassword; }
    public String getAdminName() { return adminName; }
    public void setAdminName(String adminName) { this.adminName = adminName; }
    public String getWxAppid() { return wxAppid; }
    public void setWxAppid(String wxAppid) { this.wxAppid = wxAppid; }
    public String getWxSecret() { return wxSecret; }
    public void setWxSecret(String wxSecret) { this.wxSecret = wxSecret; }
    public boolean isWxDevMode() { return wxDevMode; }
    public void setWxDevMode(boolean wxDevMode) { this.wxDevMode = wxDevMode; }
    public String getAiServiceUrl() { return aiServiceUrl; }
    public void setAiServiceUrl(String aiServiceUrl) { this.aiServiceUrl = aiServiceUrl; }
    public boolean isMysqlEnabled() { return mysqlEnabled; }
    public void setMysqlEnabled(boolean mysqlEnabled) { this.mysqlEnabled = mysqlEnabled; }
    public String getMysqlHost() { return mysqlHost; }
    public void setMysqlHost(String mysqlHost) { this.mysqlHost = mysqlHost; }
    public int getMysqlPort() { return mysqlPort; }
    public void setMysqlPort(int mysqlPort) { this.mysqlPort = mysqlPort; }
    public String getMysqlUser() { return mysqlUser; }
    public void setMysqlUser(String mysqlUser) { this.mysqlUser = mysqlUser; }
    public String getMysqlPassword() { return mysqlPassword; }
    public void setMysqlPassword(String mysqlPassword) { this.mysqlPassword = mysqlPassword; }
    public String getMysqlDatabase() { return mysqlDatabase; }
    public void setMysqlDatabase(String mysqlDatabase) { this.mysqlDatabase = mysqlDatabase; }
    public int getOutboxMaxRetries() { return outboxMaxRetries; }
    public void setOutboxMaxRetries(int outboxMaxRetries) { this.outboxMaxRetries = outboxMaxRetries; }
    public int getOutboxMaxSize() { return outboxMaxSize; }
    public void setOutboxMaxSize(int outboxMaxSize) { this.outboxMaxSize = outboxMaxSize; }
    public long getSyncIntervalMs() { return syncIntervalMs; }
    public void setSyncIntervalMs(long syncIntervalMs) { this.syncIntervalMs = syncIntervalMs; }
    public String getSchoolFeedUrl() { return schoolFeedUrl; }
    public void setSchoolFeedUrl(String schoolFeedUrl) { this.schoolFeedUrl = schoolFeedUrl; }
    public String getRouteFeedUrl() { return routeFeedUrl; }
    public void setRouteFeedUrl(String routeFeedUrl) { this.routeFeedUrl = routeFeedUrl; }
    public String getVideoFeedUrl() { return videoFeedUrl; }
    public void setVideoFeedUrl(String videoFeedUrl) { this.videoFeedUrl = videoFeedUrl; }
    public String getPaperFeedUrl() { return paperFeedUrl; }
    public void setPaperFeedUrl(String paperFeedUrl) { this.paperFeedUrl = paperFeedUrl; }
    public boolean isCatalogSyncEnabled() { return catalogSyncEnabled; }
    public void setCatalogSyncEnabled(boolean catalogSyncEnabled) { this.catalogSyncEnabled = catalogSyncEnabled; }
    public long getCatalogSyncIntervalMs() { return catalogSyncIntervalMs; }
    public void setCatalogSyncIntervalMs(long catalogSyncIntervalMs) { this.catalogSyncIntervalMs = catalogSyncIntervalMs; }
    public long getCatalogFeedTimeoutMs() { return catalogFeedTimeoutMs; }
    public void setCatalogFeedTimeoutMs(long catalogFeedTimeoutMs) { this.catalogFeedTimeoutMs = catalogFeedTimeoutMs; }
    public int getCatalogFeedMaxBytes() { return catalogFeedMaxBytes; }
    public void setCatalogFeedMaxBytes(int catalogFeedMaxBytes) { this.catalogFeedMaxBytes = catalogFeedMaxBytes; }
    public int getCatalogFeedMaxItems() { return catalogFeedMaxItems; }
    public void setCatalogFeedMaxItems(int catalogFeedMaxItems) { this.catalogFeedMaxItems = catalogFeedMaxItems; }
    public String getDemoUid() { return demoUid; }
    public void setDemoUid(String demoUid) { this.demoUid = demoUid; }
    public String getDemoStudentId() { return demoStudentId; }
    public void setDemoStudentId(String demoStudentId) { this.demoStudentId = demoStudentId; }
    public String getDemoPassword() { return demoPassword; }
    public void setDemoPassword(String demoPassword) { this.demoPassword = demoPassword; }
    public String getDemoEmail() { return demoEmail; }
    public void setDemoEmail(String demoEmail) { this.demoEmail = demoEmail; }
    public String getDemoSchool() { return demoSchool; }
    public void setDemoSchool(String demoSchool) { this.demoSchool = demoSchool; }
}
