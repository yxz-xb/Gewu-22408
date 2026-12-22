package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.List;

/** 内部接口：供 Python AI 服务读取学习上下文与内容目录，使用 X-Internal-Key 鉴权。 */
@RestController
@RequestMapping("/api/internal/ai")
public class InternalController {

    private final AppProps props;
    private final AuthService auth;
    private final LearningService learning;
    private final CatalogService catalog;

    public InternalController(AppProps props, AuthService auth, LearningService learning, CatalogService catalog) {
        this.props = props;
        this.auth = auth;
        this.learning = learning;
        this.catalog = catalog;
    }

    private void requireInternal(String key) {
        String expected = props.getInternalKey();
        boolean ok = key != null && expected != null && !expected.isEmpty()
                && MessageDigest.isEqual(key.getBytes(StandardCharsets.UTF_8), expected.getBytes(StandardCharsets.UTF_8));
        if (!ok) throw ApiException.forbidden("内部接口需要有效的 X-Internal-Key");
    }

    @GetMapping("/context/{uid}")
    public ObjectNode context(@PathVariable String uid,
                              @RequestHeader(value = "X-Internal-Key", required = false) String key) {
        requireInternal(key);
        ObjectNode user = auth.loadUser(uid);
        if (user == null) throw ApiException.notFound("用户不存在");
        return learning.buildAiContext(uid, user);
    }

    @GetMapping("/corpus/{uid}")
    public ObjectNode corpus(@PathVariable String uid,
                             @RequestHeader(value = "X-Internal-Key", required = false) String key) {
        requireInternal(key);
        ObjectNode user = auth.loadUser(uid);
        if (user == null) throw ApiException.notFound("用户不存在");
        List<ObjectNode> notes = learning.listNotes(uid, null, null, null);
        ObjectNode wrongData = learning.listWrongs(uid, null, null, null, null, null, "default");
        ObjectNode out = JsonUtil.obj();
        ArrayNode noteArr = out.putArray("notes");
        for (int i = 0; i < notes.size() && i < 80; i++) noteArr.add(notes.get(i));
        ArrayNode wrongArr = out.putArray("wrongs");
        JsonNode items = wrongData.path("items");
        for (int i = 0; i < items.size() && i < 120; i++) wrongArr.add(items.get(i));
        return out;
    }

    @GetMapping("/papers")
    public ObjectNode papers(@RequestHeader(value = "X-Internal-Key", required = false) String key) {
        requireInternal(key);
        return catalog.listPapers(null, null, null);
    }

    @GetMapping("/papers/{paperId}")
    public ObjectNode paperFull(@PathVariable String paperId,
                                @RequestHeader(value = "X-Internal-Key", required = false) String key) {
        requireInternal(key);
        return catalog.paperFull(paperId);
    }

    @GetMapping("/videos")
    public ObjectNode videos(@RequestHeader(value = "X-Internal-Key", required = false) String key) {
        requireInternal(key);
        ObjectNode out = JsonUtil.obj();
        ArrayNode items = out.putArray("items");
        for (ObjectNode v : catalog.videoSummaries()) items.add(v);
        out.put("total", items.size());
        return out;
    }

    @GetMapping("/schools")
    public ObjectNode schools(@RequestParam(required = false) String keyword,
                              @RequestParam(required = false) String region,
                              @RequestParam(required = false) String level,
                              @RequestParam(required = false) String tier,
                              @RequestParam(required = false) String exam,
                              @RequestParam(required = false) Boolean featured,
                              @RequestParam(required = false, defaultValue = "default") String sort,
                              @RequestHeader(value = "X-Internal-Key", required = false) String key) {
        requireInternal(key);
        return catalog.listSchools(keyword, region, level, tier, exam, featured, sort);
    }

    @GetMapping("/search")
    public ObjectNode search(@RequestParam String q,
                             @RequestHeader(value = "X-Internal-Key", required = false) String key) {
        requireInternal(key);
        return catalog.search(q);
    }
}
