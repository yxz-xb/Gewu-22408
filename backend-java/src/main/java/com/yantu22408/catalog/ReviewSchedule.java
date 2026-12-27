package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.time.LocalDateTime;

/**
 * 错题 / 生词间隔复习调度：1 → 2 → 4 → 7 → 15 → 30 天阶梯。
 * 答对推进一级间隔，答错重置为 1 天后重新复习；已掌握的错题不再计入待复习。
 */
public final class ReviewSchedule {

    private static final int[] STEPS = {1, 2, 4, 7, 15, 30};

    private ReviewSchedule() {}

    /** 按本次复习结果推进计划，写入 reviewReps / reviewInterval / lastReviewedAt / nextReviewAt。 */
    public static void apply(ObjectNode doc, boolean correct, String nowIso) {
        String ts = (nowIso == null || nowIso.isBlank()) ? TimeUtil.nowIso() : nowIso;
        int reps = Math.max(0, JsonUtil.intOf(doc, "reviewReps", 0));
        int interval;
        if (correct) {
            reps = Math.min(reps + 1, STEPS.length);
            interval = STEPS[reps - 1];
        } else {
            reps = 0;
            interval = STEPS[0];
        }
        doc.put("reviewReps", reps);
        doc.put("reviewInterval", interval);
        doc.put("lastReviewedAt", ts);
        doc.put("nextReviewAt", TimeUtil.dtIso(TimeUtil.parseIso(ts).plusDays(interval)));
    }

    /** 首次收录时的初始计划：生词立即进入待复习队列，错题默认 1 天后首次复习。 */
    public static void init(ObjectNode doc, String nowIso, boolean dueNow) {
        String ts = (nowIso == null || nowIso.isBlank()) ? TimeUtil.nowIso() : nowIso;
        doc.put("reviewReps", 0);
        doc.put("reviewInterval", dueNow ? 0 : STEPS[0]);
        doc.put("lastReviewedAt", "");
        doc.put("nextReviewAt", dueNow ? ts : TimeUtil.dtIso(TimeUtil.parseIso(ts).plusDays(STEPS[0])));
    }

    /** 是否到达复习时间；已掌握的错题不再待复习，缺少 nextReviewAt 的历史数据视为待复习。 */
    public static boolean isDue(JsonNode doc, LocalDateTime now) {
        if (doc == null) return false;
        if (JsonUtil.boolOf(doc, "mastered", false)) return false;
        String next = JsonUtil.str(doc, "nextReviewAt");
        if (next.isEmpty()) return true;
        return !TimeUtil.parseIso(next).isAfter(now == null ? TimeUtil.now() : now);
    }

    public static int intervalDays(JsonNode doc) {
        return Math.max(0, JsonUtil.intOf(doc, "reviewInterval", 0));
    }
}
