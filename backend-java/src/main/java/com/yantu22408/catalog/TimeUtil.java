package com.yantu22408.catalog;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;

/** 时间 / ID 工具：与 Python 侧 now_iso / today_str / new_id 输出保持一致。 */
public final class TimeUtil {

    private static final DateTimeFormatter ISO_SECONDS = DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss");
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final char[] HEX = "0123456789abcdef".toCharArray();

    private TimeUtil() {}

    public static LocalDateTime now() {
        return LocalDateTime.now();
    }

    public static String nowIso() {
        return LocalDateTime.now().format(ISO_SECONDS);
    }

    public static String dtIso(LocalDateTime dt) {
        return dt.format(ISO_SECONDS);
    }

    public static String todayStr() {
        return LocalDate.now().toString();
    }

    public static String dateStr(int offsetDays) {
        return LocalDate.now().plusDays(offsetDays).toString();
    }

    public static String newId(String prefix, int length) {
        int bytes = Math.max(1, length / 2);
        byte[] buf = new byte[bytes];
        RANDOM.nextBytes(buf);
        StringBuilder sb = new StringBuilder(prefix).append('_');
        for (int i = 0; i < length; i++) {
            sb.append(HEX[buf[i % bytes] & 0x0f]);
        }
        return sb.toString();
    }

    public static String hex(byte[] bytes) {
        StringBuilder sb = new StringBuilder(bytes.length * 2);
        for (byte b : bytes) sb.append(HEX[(b >> 4) & 0x0f]).append(HEX[b & 0x0f]);
        return sb.toString();
    }

    public static String randomHex(int bytes) {
        byte[] buf = new byte[bytes];
        RANDOM.nextBytes(buf);
        return hex(buf);
    }

    public static String randomToken(int bytes) {
        byte[] buf = new byte[bytes];
        RANDOM.nextBytes(buf);
        return java.util.Base64.getUrlEncoder().withoutPadding().encodeToString(buf);
    }

    public static double clamp(double value, double low, double high) {
        return Math.max(low, Math.min(high, value));
    }

    public static LocalDateTime parseIso(String value) {
        if (value == null || value.isBlank()) return LocalDateTime.now();
        try {
            return LocalDateTime.parse(value.trim(), ISO_SECONDS);
        } catch (DateTimeParseException ignored) {
            // fall through
        }
        try {
            return LocalDateTime.parse(value.trim());
        } catch (DateTimeParseException ignored) {
            // fall through
        }
        try {
            return OffsetDateTime.parse(value.trim()).atZoneSameInstant(ZoneId.systemDefault()).toLocalDateTime();
        } catch (DateTimeParseException ignored) {
            // fall through
        }
        try {
            return LocalDate.parse(value.trim()).atStartOfDay();
        } catch (DateTimeParseException ignored) {
            return LocalDateTime.now();
        }
    }

    public static String avatarColor(String seed) {
        String[] palette = {"#C9502C", "#2E6B57", "#3D5A80", "#B8832C", "#8A5A9E", "#A8583E"};
        try {
            MessageDigest md = MessageDigest.getInstance("MD5");
            byte[] digest = md.digest((seed == null ? "" : seed).getBytes(StandardCharsets.UTF_8));
            String h = hex(digest).substring(0, 6);
            int idx = Integer.parseInt(h, 16) % palette.length;
            return palette[idx];
        } catch (Exception e) {
            return palette[0];
        }
    }

    public static long round(double v) {
        return Math.round(v);
    }

    /** 四舍五入到指定小数位（Python round 语义近似）。 */
    public static double roundTo(double value, int places) {
        double scale = Math.pow(10, places);
        double r = Math.round(value * scale) / scale;
        if (r == Math.rint(r) && places == 0) return r;
        return r;
    }
}
