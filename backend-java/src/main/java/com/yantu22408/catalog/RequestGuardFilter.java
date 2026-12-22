package com.yantu22408.catalog;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ReadListener;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletInputStream;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.servlet.HandlerMapping;

import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.regex.Pattern;

/** 请求守卫：X-Request-ID、安全响应头、请求体大小上限（含 chunked）、访问日志与接口指标采集。 */
@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class RequestGuardFilter extends OncePerRequestFilter {

    private static final Logger log = LoggerFactory.getLogger("yantu.api");
    private static final Pattern REQUEST_ID_RE = Pattern.compile("^[A-Za-z0-9._-]{4,64}$");
    private static final String CSP = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            + "img-src 'self' data: https:; font-src 'self' data:; connect-src 'self'; "
            + "media-src 'self' https: blob:; frame-src 'self' https://player.bilibili.com https://*.bilibili.com; "
            + "object-src 'none'; base-uri 'self'; frame-ancestors 'self'";

    private final AppProps props;
    private final MetricsService metrics;

    public RequestGuardFilter(AppProps props, MetricsService metrics) {
        this.props = props;
        this.metrics = metrics;
    }

    private void writeJson(HttpServletResponse response, int status, String detail) throws IOException {
        response.setStatus(status);
        response.setContentType("application/json;charset=UTF-8");
        response.getWriter().write(JsonUtil.write(JsonUtil.obj().put("detail", detail)));
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        long started = System.currentTimeMillis();
        String uri = request.getRequestURI() == null ? "" : request.getRequestURI();
        String incomingId = request.getHeader("X-Request-ID");
        String requestId = incomingId != null && REQUEST_ID_RE.matcher(incomingId.trim()).matches()
                ? incomingId.trim() : TimeUtil.newId("req", 10);
        response.setHeader("X-Request-ID", requestId);
        request.setAttribute("reqId", requestId);

        // 请求体大小上限
        String contentLength = request.getHeader("Content-Length");
        if (contentLength != null && !contentLength.isBlank()) {
            try {
                if (Long.parseLong(contentLength.trim()) > props.getMaxBodyBytes()) {
                    writeJson(response, 413, "请求体过大，请缩短内容后重试");
                    return;
                }
            } catch (NumberFormatException e) {
                writeJson(response, 400, "无效的 Content-Length 请求头");
                return;
            }
        }

        HttpServletRequest actual = request;
        String method = request.getMethod();
        if ((contentLength == null || contentLength.isBlank())
                && ("POST".equals(method) || "PUT".equals(method) || "PATCH".equals(method))
                && uri.startsWith("/api/")) {
            long max = props.getMaxBodyBytes();
            byte[] raw = request.getInputStream().readNBytes((int) Math.min(max + 1, Integer.MAX_VALUE - 8));
            if (raw.length > max) {
                writeJson(response, 413, "请求体过大，请缩短内容后重试");
                return;
            }
            actual = new CachedBodyRequest(request, raw);
        }

        response.setHeader("X-Content-Type-Options", "nosniff");
        response.setHeader("X-Frame-Options", "SAMEORIGIN");
        response.setHeader("Referrer-Policy", "strict-origin-when-cross-origin");
        response.setHeader("Permissions-Policy", "camera=(), microphone=(), geolocation=()");
        response.setHeader("Content-Security-Policy", CSP);
        if (props.isProduction()) {
            response.setHeader("Strict-Transport-Security", "max-age=31536000; includeSubDomains");
        }

        try {
            chain.doFilter(actual, response);
        } finally {
            double elapsedMs = System.currentTimeMillis() - started;
            if (uri.startsWith("/api/")) {
                Object pattern = request.getAttribute(HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
                String route = pattern != null ? pattern.toString() : uri;
                metrics.observeRequest(method + " " + route, response.getStatus(), elapsedMs);
                if (!"/api/health".equals(uri)) {
                    long ms = Math.round(elapsedMs);
                    if (elapsedMs > 1000) {
                        log.warn("[{}] {} {} -> {} {}ms", requestId, method, uri, response.getStatus(), ms);
                    } else {
                        log.info("[{}] {} {} -> {} {}ms", requestId, method, uri, response.getStatus(), ms);
                    }
                }
            }
        }
    }

    private static class CachedBodyRequest extends HttpServletRequestWrapper {
        private final byte[] body;

        CachedBodyRequest(HttpServletRequest request, byte[] body) {
            super(request);
            this.body = body;
        }

        @Override
        public ServletInputStream getInputStream() {
            ByteArrayInputStream in = new ByteArrayInputStream(body);
            return new ServletInputStream() {
                @Override
                public boolean isFinished() {
                    return in.available() == 0;
                }

                @Override
                public boolean isReady() {
                    return true;
                }

                @Override
                public void setReadListener(ReadListener readListener) {
                    // not used
                }

                @Override
                public int read() {
                    return in.read();
                }

                @Override
                public int read(byte[] b, int off, int len) {
                    return in.read(b, off, len);
                }
            };
        }

        @Override
        public BufferedReader getReader() {
            return new BufferedReader(new InputStreamReader(getInputStream(), StandardCharsets.UTF_8));
        }

        @Override
        public int getContentLength() {
            return body.length;
        }

        @Override
        public long getContentLengthLong() {
            return body.length;
        }
    }
}
