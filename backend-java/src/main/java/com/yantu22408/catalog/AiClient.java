package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

/** Python AI 服务（RAG / 大模型 / 会话 / 观测）的内部 HTTP 客户端。 */
@Component
public class AiClient {

    private static final Logger log = LoggerFactory.getLogger("yantu.ai");

    private final AppProps props;
    private final HttpClient http;

    public AiClient(AppProps props) {
        this.props = props;
        this.http = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(4))
                .version(HttpClient.Version.HTTP_1_1)
                .build();
    }

    private String base() {
        String b = props.getAiServiceUrl() == null ? "http://localhost:8001" : props.getAiServiceUrl().trim();
        while (b.endsWith("/")) b = b.substring(0, b.length() - 1);
        return b;
    }

    private URI uri(String path, String... query) {
        StringBuilder url = new StringBuilder(base()).append(path);
        if (query != null && query.length >= 2) {
            url.append('?');
            for (int i = 0; i + 1 < query.length; i += 2) {
                if (i > 0) url.append('&');
                url.append(java.net.URLEncoder.encode(query[i], StandardCharsets.UTF_8))
                        .append('=')
                        .append(java.net.URLEncoder.encode(query[i + 1] == null ? "" : query[i + 1], StandardCharsets.UTF_8));
            }
        }
        return URI.create(url.toString());
    }

    private HttpRequest.Builder builder(String path, String... query) {
        return HttpRequest.newBuilder(uri(path, query))
                .header("X-Internal-Key", props.getInternalKey() == null ? "" : props.getInternalKey())
                .header("Accept", "application/json");
    }

    private ApiException unavailable(Exception e) {
        log.warn("AI 服务调用失败: {}", e.toString());
        return new ApiException(503, "AI 服务暂不可用，请稍后重试");
    }

    private ApiException statusError(int status, String body) {
        String detail = null;
        JsonNode node = JsonUtil.parse(body);
        if (node != null) {
            if (node.has("detail") && node.get("detail").isTextual()) detail = node.get("detail").asText();
            else if (node.has("message")) detail = node.get("message").asText();
        }
        if (detail == null || detail.isBlank()) {
            detail = status >= 500 ? "AI 服务暂时不可用，请稍后重试" : "请求失败（" + status + "）";
        }
        return new ApiException(status, detail);
    }

    public ObjectNode getJson(String path, String... query) {
        try {
            HttpRequest req = builder(path, query).timeout(Duration.ofSeconds(20)).GET().build();
            HttpResponse<String> resp = http.send(req, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            if (resp.statusCode() >= 400) throw statusError(resp.statusCode(), resp.body());
            ObjectNode node = JsonUtil.parseObject(resp.body());
            if (node == null) throw new ApiException(502, "AI 服务返回了无效响应");
            return node;
        } catch (ApiException e) {
            throw e;
        } catch (Exception e) {
            throw unavailable(e);
        }
    }

    public ObjectNode deleteJson(String path, String... query) {
        try {
            HttpRequest req = builder(path, query).timeout(Duration.ofSeconds(15)).DELETE().build();
            HttpResponse<String> resp = http.send(req, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            if (resp.statusCode() >= 400) throw statusError(resp.statusCode(), resp.body());
            ObjectNode node = JsonUtil.parseObject(resp.body());
            if (node == null) throw new ApiException(502, "AI 服务返回了无效响应");
            return node;
        } catch (ApiException e) {
            throw e;
        } catch (Exception e) {
            throw unavailable(e);
        }
    }

    public ObjectNode postJson(String path, JsonNode body) {
        return postJson(path, body, 20);
    }

    public ObjectNode postJson(String path, JsonNode body, int timeoutSeconds) {
        try {
            String payload = body == null ? "{}" : JsonUtil.write(body);
            HttpRequest req = builder(path)
                    .header("Content-Type", "application/json")
                    .timeout(Duration.ofSeconds(Math.max(1, timeoutSeconds)))
                    .POST(HttpRequest.BodyPublishers.ofString(payload, StandardCharsets.UTF_8))
                    .build();
            HttpResponse<String> resp = http.send(req, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            if (resp.statusCode() >= 400) throw statusError(resp.statusCode(), resp.body());
            ObjectNode node = JsonUtil.parseObject(resp.body());
            if (node == null) throw new ApiException(502, "AI 服务返回了无效响应");
            return node;
        } catch (ApiException e) {
            throw e;
        } catch (Exception e) {
            throw unavailable(e);
        }
    }

    /** 打开 SSE 流：用于 /api/ai/chat/stream 透传 Python 事件流。 */
    public HttpResponse<java.io.InputStream> openStream(String path, JsonNode body) {
        try {
            String payload = body == null ? "{}" : JsonUtil.write(body);
            HttpRequest req = builder(path)
                    .header("Content-Type", "application/json")
                    .header("Accept", "text/event-stream")
                    .POST(HttpRequest.BodyPublishers.ofString(payload, StandardCharsets.UTF_8))
                    .build();
            HttpResponse<java.io.InputStream> resp = http.send(req, HttpResponse.BodyHandlers.ofInputStream());
            if (resp.statusCode() >= 400) {
                String text = new String(resp.body().readAllBytes(), StandardCharsets.UTF_8);
                throw statusError(resp.statusCode(), text);
            }
            return resp;
        } catch (ApiException e) {
            throw e;
        } catch (Exception e) {
            throw unavailable(e);
        }
    }

    /** 健康检查 / 状态探测：失败返回 null，不抛异常。 */
    public ObjectNode statusOrNull() {
        try {
            HttpRequest req = builder("/internal/ai/status").timeout(Duration.ofSeconds(2)).GET().build();
            HttpResponse<String> resp = http.send(req, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            if (resp.statusCode() >= 400) return null;
            return JsonUtil.parseObject(resp.body());
        } catch (Exception e) {
            return null;
        }
    }

    /** 管理端内容变更后通知 AI 服务清理 RAG 索引（异步，不阻塞请求）。 */
    public void ragInvalidateAsync() {
        try {
            HttpRequest req = builder("/internal/ai/rag/invalidate")
                    .header("Content-Type", "application/json")
                    .timeout(Duration.ofSeconds(3))
                    .POST(HttpRequest.BodyPublishers.ofString("{}", StandardCharsets.UTF_8))
                    .build();
            http.sendAsync(req, HttpResponse.BodyHandlers.discarding())
                    .exceptionally(ex -> {
                        log.debug("RAG 索引失效通知失败: {}", ex.toString());
                        return null;
                    });
        } catch (Exception e) {
            log.debug("RAG 索引失效通知发送失败: {}", e.getMessage());
        }
    }

}
