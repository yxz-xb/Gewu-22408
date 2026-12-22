package com.yantu22408.catalog;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

import java.util.List;

/** 启动引导：生产配置安全校验、管理员账号引导、演示账号权限修复与启动摘要。 */
@Component
public class BootstrapRunner implements ApplicationRunner {

    private static final Logger log = LoggerFactory.getLogger("yantu.boot");

    private final AppProps props;
    private final AuthService auth;
    private final RedisStore store;
    private final DbService db;

    public BootstrapRunner(AppProps props, AuthService auth, RedisStore store, DbService db) {
        this.props = props;
        this.auth = auth;
        this.store = store;
        this.db = db;
    }

    @Override
    public void run(ApplicationArguments args) {
        if (props.isProduction()) {
            List<String> problems = props.productionProblems();
            if (!problems.isEmpty()) {
                for (String p : problems) log.error("生产配置不允许：{}", p);
                throw new IllegalStateException("APP_ENV=production 但配置不安全：" + String.join("；", problems));
            }
        }
        boolean mysqlOk = false;
        if (props.mysqlActive()) {
            mysqlOk = db.ensureSchemaNow();
        }
        try {
            auth.ensureAdminAccount();
        } catch (Exception e) {
            log.warn("管理员引导跳过：{}", e.getMessage());
        }
        try {
            auth.demoteDemoOnStartup();
        } catch (Exception e) {
            log.warn("demo 权限降级跳过：{}", e.getMessage());
        }
        log.info("[yantu22408] redis={} mysql={} ai={} static={}",
                store.ping() ? "ok" : "unreachable",
                !props.mysqlActive() ? "off" : (mysqlOk ? "ok" : "degraded"),
                props.getAiServiceUrl(), props.getStaticDir());
    }
}
