package com.yantu22408.catalog;

import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.spec.KeySpec;

/** PBKDF2-HMAC-SHA256 密码哈希，与既有 Python 数据格式保持一致（salt 十六进制、hash 十六进制）。 */
public final class PasswordUtil {

    public static final int PBKDF2_ROUNDS = 120_000;

    private PasswordUtil() {}

    public static String[] hashPassword(String password, String salt) {
        if (salt == null || salt.isEmpty()) salt = TimeUtil.randomHex(16);
        try {
            KeySpec spec = new PBEKeySpec(password.toCharArray(), salt.getBytes(StandardCharsets.UTF_8), PBKDF2_ROUNDS, 256);
            SecretKeyFactory factory = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
            byte[] digest = factory.generateSecret(spec).getEncoded();
            return new String[]{TimeUtil.hex(digest), salt};
        } catch (Exception e) {
            throw new IllegalStateException("密码哈希失败", e);
        }
    }

    public static String[] hashPassword(String password) {
        return hashPassword(password, null);
    }

    public static boolean verifyPassword(String password, String salt, String expectedHash) {
        if (salt == null || salt.isEmpty() || expectedHash == null || expectedHash.isEmpty()) return false;
        String actual = hashPassword(password, salt)[0];
        return MessageDigest.isEqual(actual.getBytes(StandardCharsets.UTF_8), expectedHash.getBytes(StandardCharsets.UTF_8));
    }
}
