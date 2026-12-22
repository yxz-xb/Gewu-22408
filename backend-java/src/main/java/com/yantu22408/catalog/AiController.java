package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.node.ObjectNode;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

import java.io.InputStream;
import java.io.OutputStream;
import java.net.http.HttpResponse;

/** AI 能力网关：鉴权与限流后转发至 Python AI 服务（RAG / 大模型 / 会话）。 */
@RestController
@RequestMapping("/api/ai")
public class AiController {

    private final AiClient aiClient;
    private final RateLimiter rateLimiter;

    public AiController(AiClient aiClient, RateLimiter rateLimiter) {
        this.aiClient = aiClient;
        this.rateLimiter = rateLimiter;
    }

    @GetMapping("/status")
    public ObjectNode status(@CurrentUser ObjectNode user) {
        return aiClient.getJson("/internal/ai/status");
    }

    @GetMapping("/sessions")
    public ObjectNode sessions(@CurrentUser ObjectNode user) {
        return aiClient.getJson("/internal/ai/sessions", "userId", JsonUtil.str(user, "id"));
    }

    @GetMapping("/sessions/{sessionId}")
    public ObjectNode sessionDetail(@PathVariable String sessionId, @CurrentUser ObjectNode user) {
        return aiClient.getJson("/internal/ai/sessions/" + sessionId, "userId", JsonUtil.str(user, "id"));
    }

    @DeleteMapping("/sessions/{sessionId}")
    public ObjectNode deleteSession(@PathVariable String sessionId, @CurrentUser ObjectNode user) {
        return aiClient.deleteJson("/internal/ai/sessions/" + sessionId, "userId", JsonUtil.str(user, "id"));
    }

    private ObjectNode proxyBody(ObjectNode user, ObjectNode body) {
        String message = JsonUtil.str(body, "message");
        if (message.length() > 4000) throw ApiException.badRequest("问题过长，请精简到 2000 字以内");
        ObjectNode proxy = JsonUtil.obj();
        proxy.put("userId", JsonUtil.str(user, "id"));
        proxy.put("message", message);
        if (body.has("sessionId") && !body.get("sessionId").isNull()) proxy.put("sessionId", JsonUtil.str(body, "sessionId"));
        else proxy.putNull("sessionId");
        String provider = JsonUtil.str(body, "provider");
        proxy.put("provider", provider.isEmpty() ? "auto" : provider);
        return proxy;
    }

    @PostMapping("/chat")
    public ObjectNode chat(@RequestBody ObjectNode body, @CurrentUser ObjectNode user, HttpServletRequest request) {
        rateLimiter.check(request, "ai_chat", 30);
        ObjectNode proxy = proxyBody(user, body);
        return aiClient.postJson("/internal/ai/chat", proxy, 90);
    }

    @PostMapping(value = "/chat/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public ResponseEntity<StreamingResponseBody> chatStream(@RequestBody ObjectNode body, @CurrentUser ObjectNode user,
                                                            HttpServletRequest request) {
        rateLimiter.check(request, "ai_chat", 30);
        ObjectNode proxy = proxyBody(user, body);
        HttpResponse<InputStream> upstream = aiClient.openStream("/internal/ai/chat/stream", proxy);
        StreamingResponseBody stream = (OutputStream out) -> {
            try (InputStream in = upstream.body()) {
                byte[] buf = new byte[1024];
                int n;
                while ((n = in.read(buf)) != -1) {
                    out.write(buf, 0, n);
                    out.flush();
                }
            } catch (Exception ignored) {
                // 客户端断开或上游流关闭
            }
        };
        return ResponseEntity.ok()
                .contentType(MediaType.TEXT_EVENT_STREAM)
                .header("Cache-Control", "no-cache")
                .header("X-Accel-Buffering", "no")
                .body(stream);
    }
}
