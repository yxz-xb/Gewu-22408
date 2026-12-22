package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** Redis 访问层：所有个人学习数据以 JSON 字符串形式保存在 Redis，key 规则与历史版本保持一致。 */
@Component
public class RedisStore {

    private final StringRedisTemplate redis;

    public RedisStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public boolean ping() {
        try {
            String pong = redis.execute((org.springframework.data.redis.connection.RedisConnection c) -> c.ping());
            return pong != null;
        } catch (Exception e) {
            return false;
        }
    }

    // ---------------------------------------------------------------- string

    public String get(String key) {
        try {
            return redis.opsForValue().get(key);
        } catch (Exception e) {
            return null;
        }
    }

    public void set(String key, String value) {
        redis.opsForValue().set(key, value);
    }

    public void setEx(String key, String value, long seconds) {
        redis.opsForValue().set(key, value, Duration.ofSeconds(Math.max(1, seconds)));
    }

    public void delete(String... keys) {
        if (keys != null && keys.length > 0) redis.delete(List.of(keys));
    }

    public ObjectNode getJson(String key) {
        String raw = get(key);
        if (raw == null) return null;
        return JsonUtil.parseObject(raw);
    }

    public void setJson(String key, ObjectNode value) {
        set(key, JsonUtil.write(value));
    }

    public void setJsonEx(String key, ObjectNode value, long seconds) {
        setEx(key, JsonUtil.write(value), seconds);
    }

    public long incr(String key) {
        Long v = redis.opsForValue().increment(key);
        return v == null ? 0L : v;
    }

    public void expire(String key, long seconds) {
        redis.expire(key, Duration.ofSeconds(Math.max(1, seconds)));
    }

    // ---------------------------------------------------------------- hash

    public String hGet(String key, String field) {
        Object v = redis.opsForHash().get(key, field);
        return v == null ? null : String.valueOf(v);
    }

    public ObjectNode hGetJson(String key, String field) {
        String raw = hGet(key, field);
        if (raw == null) return null;
        return JsonUtil.parseObject(raw);
    }

    public void hPut(String key, String field, String value) {
        redis.opsForHash().put(key, field, value);
    }

    public void hPutJson(String key, String field, ObjectNode value) {
        hPut(key, field, JsonUtil.write(value));
    }

    public void hDel(String key, String field) {
        redis.opsForHash().delete(key, field);
    }

    public boolean hExists(String key, String field) {
        Object v = redis.opsForHash().get(key, field);
        return v != null;
    }

    public long hLen(String key) {
        try {
            Long n = redis.opsForHash().size(key);
            return n == null ? 0L : n;
        } catch (Exception e) {
            return 0L;
        }
    }

    public long hIncrBy(String key, String field, long delta) {
        Long v = redis.opsForHash().increment(key, field, delta);
        return v == null ? 0L : v;
    }

    public Map<String, String> hGetAllRaw(String key) {
        Map<Object, Object> raw = redis.opsForHash().entries(key);
        Map<String, String> out = new LinkedHashMap<>();
        if (raw != null) raw.forEach((k, v) -> out.put(String.valueOf(k), v == null ? "" : String.valueOf(v)));
        return out;
    }

    public Set<String> hKeys(String key) {
        return hGetAllRaw(key).keySet();
    }

    public Map<String, ObjectNode> hGetAllJson(String key) {
        Map<String, ObjectNode> out = new LinkedHashMap<>();
        hGetAllRaw(key).forEach((k, v) -> {
            ObjectNode n = JsonUtil.parseObject(v);
            if (n != null) out.put(k, n);
        });
        return out;
    }

    // ---------------------------------------------------------------- list

    public List<String> lRange(String key, long start, long end) {
        List<String> raw = redis.opsForList().range(key, start, end);
        return raw == null ? new ArrayList<>() : raw;
    }

    public List<ObjectNode> lRangeJson(String key, long start, long end) {
        List<ObjectNode> out = new ArrayList<>();
        for (String item : lRange(key, start, end)) {
            ObjectNode n = JsonUtil.parseObject(item);
            if (n != null) out.add(n);
        }
        return out;
    }

    public void rPush(String key, String... values) {
        redis.opsForList().rightPushAll(key, List.of(values));
    }

    public void lPush(String key, String value) {
        redis.opsForList().leftPush(key, value);
    }

    public String lPop(String key) {
        return redis.opsForList().leftPop(key);
    }

    public long lLen(String key) {
        try {
            Long n = redis.opsForList().size(key);
            return n == null ? 0L : n;
        } catch (Exception e) {
            return 0L;
        }
    }

    public void lTrim(String key, long start, long end) {
        redis.opsForList().trim(key, start, end);
    }

    // ---------------------------------------------------------------- set

    public void sAdd(String key, String... values) {
        redis.opsForSet().add(key, values);
    }

    public void sRem(String key, String... values) {
        redis.opsForSet().remove(key, values);
    }

    public boolean sIsMember(String key, String value) {
        Boolean b = redis.opsForSet().isMember(key, value);
        return Boolean.TRUE.equals(b);
    }

    public Set<String> sMembers(String key) {
        Set<String> members = redis.opsForSet().members(key);
        return members == null ? Set.of() : members;
    }
}
