package com.yantu22408.catalog;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.stereotype.Component;

import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/** Redis 固定窗口分布式限流；Redis 异常时退回进程内限流。 */
@Component
public class RateLimiter {

    private final RedisStore store;
    private final AppProps props;
    private final MetricsService metrics;
    private final Map<String, Deque<Long>> local = new ConcurrentHashMap<>();

    public RateLimiter(RedisStore store, AppProps props, MetricsService metrics) {
        this.store = store;
        this.props = props;
        this.metrics = metrics;
    }

    public String clientIp(HttpServletRequest request) {
        String peer = request.getRemoteAddr() == null ? "" : request.getRemoteAddr();
        if (props.isTrustProxy() && props.trustedProxySet().contains(peer)) {
            String xff = request.getHeader("X-Forwarded-For");
            if (xff != null && !xff.isBlank()) {
                String[] parts = xff.split(",");
                for (int i = parts.length - 1; i >= 0; i--) {
                    String ip = parts[i].trim();
                    if (!ip.isEmpty() && !props.trustedProxySet().contains(ip)) return ip;
                }
            }
            String realIp = request.getHeader("X-Real-IP");
            if (realIp != null && !realIp.isBlank()) return realIp.trim();
        }
        return peer.isEmpty() ? "unknown" : peer;
    }

    public void check(HttpServletRequest request, String scope, int limit) {
        check(request, scope, limit, 60.0);
    }

    public void check(HttpServletRequest request, String scope, int limit, double window) {
        String ip = clientIp(request);
        long nowMs = System.currentTimeMillis();
        double nowTs = nowMs / 1000.0;
        long windowId = (long) Math.floor(nowTs / window);
        String key = "rl:" + scope + ":" + ip + ":" + windowId;
        try {
            long count = store.incr(key);
            if (count == 1) store.expire(key, (long) window + 1);
            if (count > limit) {
                long retryAfter = Math.max(1, (long) (window - (nowTs % window)));
                metrics.inc("rate_limited_total");
                throw new ApiException(429, "操作过于频繁，请稍后再试", Map.of("Retry-After", String.valueOf(retryAfter)));
            }
            return;
        } catch (ApiException e) {
            throw e;
        } catch (Exception ignored) {
            // Redis 不可用时退回本机限流
        }
        String localKey = scope + ":" + ip;
        synchronized (local) {
            Deque<Long> hits = local.computeIfAbsent(localKey, k -> new ArrayDeque<>());
            while (!hits.isEmpty() && nowMs - hits.peekFirst() >= (long) (window * 1000)) hits.pollFirst();
            if (hits.size() >= limit) {
                metrics.inc("rate_limited_total");
                throw new ApiException(429, "操作过于频繁，请稍后再试");
            }
            hits.addLast(nowMs);
            if (local.size() > 5000) {
                local.entrySet().removeIf(e -> e.getValue().isEmpty()
                        || nowMs - e.getValue().peekLast() > (long) (window * 1000));
            }
        }
    }
}
