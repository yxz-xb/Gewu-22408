package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.stereotype.Component;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** 进程内轻量可观测性：请求计数、路由延迟分位与 Prometheus 文本输出。 */
@Component
public class MetricsService {

    private final Object lock = new Object();
    private final long startedAt = System.currentTimeMillis();
    private final Map<String, Double> counters = new HashMap<>();
    private final Map<String, Deque<Double>> latency = new HashMap<>();
    private final Map<String, Long> routeCount = new HashMap<>();
    private final Map<String, Long> routeErrors = new HashMap<>();

    public void inc(String name) {
        inc(name, 1.0);
    }

    public void inc(String name, double value) {
        synchronized (lock) {
            counters.merge(name, value, Double::sum);
        }
    }

    public double counter(String name) {
        synchronized (lock) {
            return counters.getOrDefault(name, 0.0);
        }
    }

    public void observeRequest(String route, int status, double elapsedMs) {
        synchronized (lock) {
            routeCount.merge(route, 1L, Long::sum);
            Deque<Double> samples = latency.computeIfAbsent(route, k -> new ArrayDeque<>());
            if (samples.size() >= 1000) samples.pollFirst();
            samples.addLast(Math.round(elapsedMs * 1000.0) / 1000.0);
            if (status >= 400) routeErrors.merge(route, 1L, Long::sum);
        }
    }

    private double percentile(List<Double> sorted, double p) {
        if (sorted.isEmpty()) return 0.0;
        int idx = Math.min(sorted.size() - 1, Math.max(0, (int) Math.round((sorted.size() - 1) * p)));
        return sorted.get(idx);
    }

    private static double round1(double v) {
        return Math.round(v * 10.0) / 10.0;
    }

    public ArrayNode routeStats() {
        List<Object[]> rows = new ArrayList<>();
        synchronized (lock) {
            for (String route : routeCount.keySet()) {
                List<Double> samples = new ArrayList<>(latency.getOrDefault(route, new ArrayDeque<>()));
                samples.sort(Comparator.naturalOrder());
                long count = routeCount.getOrDefault(route, 0L);
                long errors = routeErrors.getOrDefault(route, 0L);
                double sum = 0.0;
                for (double v : samples) sum += v;
                Object[] row = new Object[9];
                row[0] = route;
                row[1] = count;
                row[2] = errors;
                row[3] = count > 0 ? Math.round((double) errors / count * 10000.0) / 10000.0 : 0.0;
                row[4] = round1(percentile(samples, 0.50));
                row[5] = round1(percentile(samples, 0.95));
                row[6] = round1(percentile(samples, 0.99));
                row[7] = samples.isEmpty() ? 0.0 : round1(sum / samples.size());
                row[8] = samples.isEmpty() ? 0.0 : round1(samples.get(samples.size() - 1));
                rows.add(row);
            }
        }
        rows.sort((a, b) -> Long.compare((long) b[1], (long) a[1]));
        ArrayNode out = JsonUtil.arr();
        for (Object[] r : rows) {
            ObjectNode o = out.addObject();
            o.put("route", (String) r[0]);
            o.put("count", (long) r[1]);
            o.put("errors", (long) r[2]);
            o.put("errorRate", (double) r[3]);
            o.put("p50", (double) r[4]);
            o.put("p95", (double) r[5]);
            o.put("p99", (double) r[6]);
            o.put("avg", (double) r[7]);
            o.put("max", (double) r[8]);
        }
        return out;
    }

    public ObjectNode snapshot() {
        ObjectNode out = JsonUtil.obj();
        out.put("uptimeSec", round1((System.currentTimeMillis() - startedAt) / 1000.0));
        ObjectNode c = out.putObject("counters");
        synchronized (lock) {
            counters.forEach((k, v) -> c.put(k, v));
        }
        out.set("routes", routeStats());
        return out;
    }

    public String prometheusText() {
        ObjectNode snap = snapshot();
        StringBuilder sb = new StringBuilder();
        sb.append("# HELP yantu_uptime_seconds Process uptime in seconds\n");
        sb.append("# TYPE yantu_uptime_seconds gauge\n");
        sb.append("yantu_uptime_seconds ").append(snap.path("uptimeSec").asDouble()).append('\n');
        Map<String, Double> sorted = new TreeMap<>();
        snap.path("counters").fields().forEachRemaining(e -> sorted.put(e.getKey(), e.getValue().asDouble()));
        for (Map.Entry<String, Double> e : sorted.entrySet()) {
            StringBuilder metric = new StringBuilder("yantu_");
            for (char ch : e.getKey().toCharArray()) {
                metric.append(Character.isLetterOrDigit(ch) || ch == '_' ? ch : '_');
            }
            sb.append("# TYPE ").append(metric).append(" counter\n");
            double v = e.getValue();
            String num = v == Math.rint(v) ? String.valueOf((long) v) : String.valueOf(v);
            sb.append(metric).append(' ').append(num).append('\n');
        }
        sb.append("# HELP yantu_http_request_duration_ms Request latency in milliseconds\n");
        sb.append("# TYPE yantu_http_request_duration_ms gauge\n");
        for (var r : snap.path("routes")) {
            String label = r.path("route").asText().replace("\\", "\\\\").replace("\"", "\\\"");
            sb.append("yantu_http_request_duration_ms{route=\"").append(label).append("\",quantile=\"0.5\"} ").append(r.path("p50").asDouble()).append('\n');
            sb.append("yantu_http_request_duration_ms{route=\"").append(label).append("\",quantile=\"0.95\"} ").append(r.path("p95").asDouble()).append('\n');
            sb.append("yantu_http_request_duration_ms{route=\"").append(label).append("\",quantile=\"0.99\"} ").append(r.path("p99").asDouble()).append('\n');
            sb.append("yantu_http_requests_total{route=\"").append(label).append("\"} ").append(r.path("count").asLong()).append('\n');
            sb.append("yantu_http_errors_total{route=\"").append(label).append("\"} ").append(r.path("errors").asLong()).append('\n');
        }
        return sb.toString();
    }
}
