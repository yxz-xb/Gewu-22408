package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class DataStoreTest {

    @Test
    void loadsAllCatalogData() throws Exception {
        DataStore store = new DataStore(new ObjectMapper());
        store.load();
        assertEquals(82, store.schoolsRoot().path("schools").size(), "22408 院校应为 82 所");
        assertEquals(7, store.routesRoot().path("tracks").size(), "学习路线应为 7 条");
        assertEquals(20, store.videosRoot().path("videos").size(), "精选视频应为 20 节");
        assertEquals(71, store.papersRoot().path("papers").size(), "真题应为 71 套");
        assertTrue(store.videosRoot().path("meta").path("biliCourses").size() >= 11, "课程章节元数据应完整");
        assertTrue(CatalogSyncService.yearOf(store.videosRoot()) >= 2026, "视频库应带版本年份");
    }
}
