package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.Base64;

/** 轻量 HS256 JWT 实现（不引入额外安全依赖），claims: sub / tv / iat / exp。 */
public final class JwtUtil {

    private static final Base64.Encoder ENC = Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder DEC = Base64.getUrlDecoder();

    private JwtUtil() {}

    public static String createToken(String uid, int tokenVersion, String secret, int expireHours) {
        long now = Instant.now().getEpochSecond();
        ObjectNode header = JsonUtil.obj();
        header.put("alg", "HS256");
        header.put("typ", "JWT");
        ObjectNode payload = JsonUtil.obj();
        payload.put("sub", uid);
        payload.put("tv", tokenVersion);
        payload.put("exp", now + Math.max(1, expireHours) * 3600L);
        payload.put("iat", now);
        String h = ENC.encodeToString(JsonUtil.write(header).getBytes(StandardCharsets.UTF_8));
        String p = ENC.encodeToString(JsonUtil.write(payload).getBytes(StandardCharsets.UTF_8));
        String signingInput = h + "." + p;
        String sig = ENC.encodeToString(hmac(signingInput, secret));
        return signingInput + "." + sig;
    }

    public static ObjectNode decodeToken(String token, String secret) {
        if (token == null) return null;
        String[] parts = token.split("\\.");
        if (parts.length != 3) return null;
        try {
            String signingInput = parts[0] + "." + parts[1];
            byte[] expected = hmac(signingInput, secret);
            byte[] actual = DEC.decode(parts[2]);
            if (!MessageDigest.isEqual(expected, actual)) return null;
            byte[] headerBytes = DEC.decode(parts[0]);
            JsonNode header = JsonUtil.parse(new String(headerBytes, StandardCharsets.UTF_8));
            if (header == null || !"HS256".equals(JsonUtil.str(header, "alg"))) return null;
            byte[] payloadBytes = DEC.decode(parts[1]);
            JsonNode payload = JsonUtil.parse(new String(payloadBytes, StandardCharsets.UTF_8));
            if (payload == null || !payload.isObject()) return null;
            long exp = payload.path("exp").asLong(0);
            if (exp <= Instant.now().getEpochSecond()) return null;
            return payload.deepCopy();
        } catch (Exception e) {
            return null;
        }
    }

    private static byte[] hmac(String input, String secret) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec((secret == null ? "" : secret).getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
            return mac.doFinal(input.getBytes(StandardCharsets.UTF_8));
        } catch (Exception e) {
            throw new IllegalStateException("JWT 签名失败", e);
        }
    }
}
