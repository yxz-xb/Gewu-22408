package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import jakarta.annotation.PostConstruct;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.io.InputStream;

/**
 * 启动时把 data/*.json 载入内存。内容目录为只读数据，个人学习数据全部存放在 Python + Redis 侧。
 */
@Component
public class DataStore {

    private static final Logger log = LoggerFactory.getLogger(DataStore.class);

    private final ObjectMapper mapper;
    private ObjectNode schoolsRoot;
    private ObjectNode routesRoot;
    private ObjectNode videosRoot;
    private ObjectNode papersRoot;

    public DataStore(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @PostConstruct
    void load() throws IOException {
        schoolsRoot = read("data/schools.json");
        routesRoot = read("data/routes.json");
        videosRoot = read("data/videos.json");
        papersRoot = read("data/papers.json");
        log.info("内容目录已载入: 院校 {} 所, 路线 {} 条, 视频 {} 节, 试卷 {} 套",
                size(schoolsRoot.path("schools")),
                size(routesRoot.path("tracks")),
                size(videosRoot.path("videos")),
                size(papersRoot.path("papers")));
    }

    private ObjectNode read(String path) throws IOException {
        try (InputStream in = new ClassPathResource(path).getInputStream()) {
            JsonNode node = mapper.readTree(in);
            if (!(node instanceof ObjectNode obj)) {
                throw new IOException("数据文件格式错误: " + path);
            }
            return obj;
        }
    }

    private int size(JsonNode node) {
        return node.isArray() ? node.size() : 0;
    }

    public ObjectMapper mapper() {
        return mapper;
    }

    public ObjectNode schoolsRoot() {
        return schoolsRoot;
    }

    public ObjectNode routesRoot() {
        return routesRoot;
    }

    public ObjectNode videosRoot() {
        return videosRoot;
    }

    public ObjectNode papersRoot() {
        return papersRoot;
    }
}
