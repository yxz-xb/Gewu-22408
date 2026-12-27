package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.node.ObjectNode;
import org.junit.jupiter.api.Test;

import java.time.LocalDateTime;

import static org.junit.jupiter.api.Assertions.*;

class ReviewScheduleTest {

    private static final String T0 = "2026-01-01T09:00:00";

    @Test
    void correctReviewsFollowOneToThirtyDayLadder() {
        ObjectNode doc = JsonUtil.obj();
        ReviewSchedule.init(doc, T0, true);
        assertTrue(ReviewSchedule.isDue(doc, LocalDateTime.parse(T0)));

        int[] expected = {1, 2, 4, 7, 15, 30, 30};
        String now = T0;
        for (int i = 0; i < expected.length; i++) {
            ReviewSchedule.apply(doc, true, now);
            assertEquals(expected[i], ReviewSchedule.intervalDays(doc), "第 " + (i + 1) + " 次答对后的间隔");
            LocalDateTime next = TimeUtil.parseIso(JsonUtil.str(doc, "nextReviewAt"));
            assertEquals(TimeUtil.parseIso(now).plusDays(expected[i]), next);
            assertFalse(ReviewSchedule.isDue(doc, TimeUtil.parseIso(now)), "刚复习完不应立即再次到期");
            assertTrue(ReviewSchedule.isDue(doc, next.plusMinutes(1)));
            now = JsonUtil.str(doc, "nextReviewAt");
        }
    }

    @Test
    void wrongReviewResetsIntervalToOneDay() {
        ObjectNode doc = JsonUtil.obj();
        ReviewSchedule.init(doc, T0, true);
        ReviewSchedule.apply(doc, true, T0);
        ReviewSchedule.apply(doc, true, "2026-01-02T09:00:00");
        assertEquals(2, ReviewSchedule.intervalDays(doc));
        assertEquals(2, JsonUtil.intOf(doc, "reviewReps", 0));

        ReviewSchedule.apply(doc, false, "2026-01-04T09:00:00");
        assertEquals(1, ReviewSchedule.intervalDays(doc));
        assertEquals(0, JsonUtil.intOf(doc, "reviewReps", 0));
        assertEquals("2026-01-05T09:00:00", JsonUtil.str(doc, "nextReviewAt"));
    }

    @Test
    void masteredWrongIsNotDue() {
        ObjectNode doc = JsonUtil.obj();
        ReviewSchedule.init(doc, T0, false);
        assertFalse(ReviewSchedule.isDue(doc, LocalDateTime.parse("2026-01-01T10:00:00")), "新错题默认次日复习");
        assertTrue(ReviewSchedule.isDue(doc, LocalDateTime.parse("2026-01-02T09:00:00")));
        doc.put("mastered", true);
        assertFalse(ReviewSchedule.isDue(doc, LocalDateTime.parse("2026-02-01T09:00:00")));
        doc.put("mastered", false);
        assertTrue(ReviewSchedule.isDue(doc, LocalDateTime.parse("2026-02-01T09:00:00")));
    }

    @Test
    void legacyDocWithoutScheduleIsDue() {
        ObjectNode legacy = JsonUtil.obj();
        legacy.put("questionId", "q-legacy");
        assertTrue(ReviewSchedule.isDue(legacy, LocalDateTime.parse(T0)));
    }
}
