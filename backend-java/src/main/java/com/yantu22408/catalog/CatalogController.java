package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

/** 对外内容与学习接口：院校 / 路线 / 视频 / 真题 / 搜索（登录态 + 个人进度聚合）。 */
@RestController
@RequestMapping("/api")
public class CatalogController {

    private final CatalogService catalog;
    private final ContentService content;
    private final LearningService learning;
    private final AuthService auth;
    private final RedisStore store;

    public CatalogController(CatalogService catalog, ContentService content, LearningService learning,
                             AuthService auth, RedisStore store) {
        this.catalog = catalog;
        this.content = content;
        this.learning = learning;
        this.auth = auth;
        this.store = store;
    }

    // ---------------------------------------------------------------- taxonomy / schools

    @GetMapping("/taxonomy")
    public ObjectNode taxonomy(@CurrentUser ObjectNode user) {
        return catalog.taxonomy();
    }

    @GetMapping("/schools")
    public ObjectNode schools(@RequestParam(required = false) String keyword,
                              @RequestParam(required = false) String region,
                              @RequestParam(required = false) String level,
                              @RequestParam(required = false) String tier,
                              @RequestParam(required = false) String exam,
                              @RequestParam(required = false) Boolean featured,
                              @RequestParam(required = false, defaultValue = "default") String sort,
                              @CurrentUser ObjectNode user) {
        ObjectNode data = catalog.listSchools(keyword, region, level, tier, exam, featured, sort);
        String uid = JsonUtil.str(user, "id");
        Set<String> targets = store.sMembers("u:" + uid + ":targets");
        ArrayNode targetIds = data.putArray("targetIds");
        for (String t : new TreeSet<>(targets)) targetIds.add(t);
        String primary = JsonUtil.str(user, "targetSchoolId");
        data.put("targetSchoolId", primary);
        for (JsonNode item : data.path("items")) {
            if (item instanceof ObjectNode io) {
                String id = JsonUtil.str(io, "id");
                io.put("isTarget", targets.contains(id));
                io.put("isPrimaryTarget", id.equals(primary));
            }
        }
        return data;
    }

    @GetMapping("/schools/{schoolId}")
    public ObjectNode schoolDetail(@PathVariable String schoolId, @CurrentUser ObjectNode user) {
        ObjectNode data = catalog.school(schoolId);
        String uid = JsonUtil.str(user, "id");
        Set<String> targets = store.sMembers("u:" + uid + ":targets");
        data.put("isTarget", targets.contains(schoolId));
        data.put("isPrimaryTarget", schoolId.equals(JsonUtil.str(user, "targetSchoolId")));
        ArrayNode targetIds = data.putArray("targetIds");
        for (String t : new TreeSet<>(targets)) targetIds.add(t);
        return data;
    }

    @PostMapping("/schools/{schoolId}/target")
    public ObjectNode toggleTarget(@PathVariable String schoolId, @RequestBody(required = false) ObjectNode body,
                                   @CurrentUser ObjectNode user) {
        ObjectNode school = catalog.school(schoolId);
        String uid = JsonUtil.str(user, "id");
        String key = "u:" + uid + ":targets";
        boolean isMember = store.sIsMember(key, schoolId);
        String action = body == null ? "toggle" : JsonUtil.str(body, "action", "toggle");
        if ("toggle".equals(action)) action = isMember ? "remove" : "add";
        if ("add".equals(action)) {
            store.sAdd(key, schoolId);
            user.put("targetSchoolId", schoolId);
            user.put("targetSchoolName", JsonUtil.str(school, "name"));
            auth.saveUser(user);
        } else if ("remove".equals(action)) {
            store.sRem(key, schoolId);
            if (schoolId.equals(JsonUtil.str(user, "targetSchoolId"))) {
                List<String> remaining = new ArrayList<>(new TreeSet<>(store.sMembers(key)));
                if (!remaining.isEmpty()) {
                    ObjectNode nxt = catalog.school(remaining.get(0));
                    user.put("targetSchoolId", JsonUtil.str(nxt, "id"));
                    user.put("targetSchoolName", JsonUtil.str(nxt, "name"));
                } else {
                    user.put("targetSchoolId", "");
                    user.put("targetSchoolName", "");
                }
                auth.saveUser(user);
            }
        } else {
            throw ApiException.badRequest("action 仅支持 add / remove / toggle");
        }
        ObjectNode out = JsonUtil.obj();
        ArrayNode targets = out.putArray("targetIds");
        for (String t : new TreeSet<>(store.sMembers(key))) targets.add(t);
        out.put("isTarget", "add".equals(action));
        out.put("targetSchoolId", JsonUtil.str(user, "targetSchoolId"));
        out.put("targetSchoolName", JsonUtil.str(user, "targetSchoolName"));
        return out;
    }

    // ---------------------------------------------------------------- routes

    @GetMapping("/routes")
    public ObjectNode routes(@CurrentUser ObjectNode user) {
        ObjectNode data = catalog.routes();
        Set<String> doneIds = store.hKeys("u:" + JsonUtil.str(user, "id") + ":route_progress");
        for (JsonNode track : data.path("tracks")) {
            if (track instanceof ObjectNode to) attachRouteProgress(to, doneIds);
        }
        return data;
    }

    @GetMapping("/routes/{trackId}")
    public ObjectNode routeDetail(@PathVariable String trackId, @CurrentUser ObjectNode user) {
        ObjectNode track = catalog.route(trackId);
        Set<String> doneIds = store.hKeys("u:" + JsonUtil.str(user, "id") + ":route_progress");
        return attachRouteProgress(track, doneIds);
    }

    private ObjectNode attachRouteProgress(ObjectNode track, Set<String> doneIds) {
        List<ObjectNode> nodes = catalog.flattenTrackNodes(track);
        ArrayNode done = JsonUtil.arr();
        for (ObjectNode n : nodes) {
            String id = JsonUtil.str(n, "id");
            if (doneIds.contains(id)) done.add(id);
        }
        int total = nodes.size();
        ObjectNode prog = track.putObject("progress");
        prog.set("doneNodeIds", done);
        prog.put("doneCount", done.size());
        prog.put("totalNodes", total);
        prog.put("percent", total == 0 ? 0 : (int) Math.round((double) done.size() / total * 100));
        return track;
    }

    @PostMapping("/progress/routes/toggle")
    public ObjectNode toggleRouteNode(@RequestBody ObjectNode body, @CurrentUser ObjectNode user) {
        String nodeId = JsonUtil.str(body, "nodeId");
        boolean done = !body.has("done") || JsonUtil.boolOf(body, "done", true);
        return learning.toggleRouteNode(JsonUtil.str(user, "id"), nodeId, done);
    }

    // ---------------------------------------------------------------- videos

    @GetMapping("/videos")
    public ObjectNode videos(@RequestParam(required = false) String subject,
                             @RequestParam(required = false) String difficulty,
                             @RequestParam(required = false) String keyword,
                             @CurrentUser ObjectNode user) {
        ObjectNode data = catalog.listVideos(subject, difficulty, keyword);
        Map<String, ObjectNode> progress = store.hGetAllJson("u:" + JsonUtil.str(user, "id") + ":video_progress");
        for (JsonNode item : data.path("items")) {
            if (item instanceof ObjectNode io) {
                ObjectNode p = progress.get(JsonUtil.str(io, "id"));
                if (p != null) io.set("progress", p.deepCopy());
                else io.putNull("progress");
            }
        }
        ArrayNode completedIds = data.putArray("completedIds");
        for (Map.Entry<String, ObjectNode> e : progress.entrySet()) {
            if (JsonUtil.boolOf(e.getValue(), "completed", false)) completedIds.add(e.getKey());
        }
        return data;
    }

    @GetMapping("/videos/{videoId}")
    public ObjectNode videoDetail(@PathVariable String videoId, @CurrentUser ObjectNode user) {
        ObjectNode data;
        try {
            data = catalog.videoPublic(videoId);
        } catch (ApiException e) {
            if (e.getStatus() == 404 && videoId.startsWith("course-")) {
                data = catalog.buildCourseLecture(videoId);
                JsonNode quiz = data.path("quiz");
                if (quiz.isArray()) {
                    for (JsonNode q : quiz) {
                        if (q instanceof ObjectNode qo) {
                            qo.remove(List.of("answer", "acceptedAnswers", "explanation", "scorePoints", "answerText", "errorType"));
                        }
                    }
                }
            } else {
                throw e;
            }
        }
        Map<String, ObjectNode> progress = store.hGetAllJson("u:" + JsonUtil.str(user, "id") + ":video_progress");
        ObjectNode p = progress.get(videoId);
        if (p != null) data.set("progress", p.deepCopy());
        else data.putNull("progress");
        return data;
    }

    @PostMapping("/videos/{videoId}/quiz")
    public ObjectNode submitVideoQuiz(@PathVariable String videoId, @RequestBody(required = false) ObjectNode body,
                                      @CurrentUser ObjectNode user) {
        ObjectNode answers = body == null ? JsonUtil.obj() : JsonUtil.objOf(body, "answers");
        if (answers == null) answers = JsonUtil.obj();
        Integer minutes = body != null && body.has("minutes") && !body.get("minutes").isNull()
                ? body.get("minutes").asInt() : null;
        return learning.submitVideoQuiz(JsonUtil.str(user, "id"), videoId, answers, minutes);
    }

    // ---------------------------------------------------------------- papers

    @GetMapping("/papers")
    public ObjectNode papers(@RequestParam(required = false) String subject,
                             @RequestParam(required = false) Integer year,
                             @RequestParam(required = false) String keyword,
                             @CurrentUser ObjectNode user) {
        ObjectNode data = catalog.listPapers(subject, year, keyword);
        List<ObjectNode> attempts = learning.listAttempts(JsonUtil.str(user, "id"), 100, true);
        Map<String, List<ObjectNode>> byPaper = new LinkedHashMap<>();
        for (ObjectNode a : attempts) byPaper.computeIfAbsent(JsonUtil.str(a, "paperId"), k -> new ArrayList<>()).add(a);
        for (JsonNode item : data.path("items")) {
            if (!(item instanceof ObjectNode io)) continue;
            List<ObjectNode> atts = byPaper.getOrDefault(JsonUtil.str(io, "id"), List.of());
            io.put("attemptsCount", atts.size());
            if (atts.isEmpty()) io.putNull("lastAttempt");
            else io.set("lastAttempt", learning.attemptSummary(atts.get(0)));
            applyBestScore(io, atts);
        }
        return data;
    }

    @GetMapping("/papers/{paperId}")
    public ObjectNode paperDetail(@PathVariable String paperId, @CurrentUser ObjectNode user) {
        ObjectNode data = catalog.paperPublic(paperId);
        List<ObjectNode> attempts = learning.listAttempts(JsonUtil.str(user, "id"), 100, true);
        List<ObjectNode> atts = new ArrayList<>();
        for (ObjectNode a : attempts) if (paperId.equals(JsonUtil.str(a, "paperId"))) atts.add(a);
        data.put("attemptsCount", atts.size());
        if (atts.isEmpty()) data.putNull("lastAttempt");
        else data.set("lastAttempt", learning.attemptSummary(atts.get(0)));
        applyBestScore(data, atts);
        return data;
    }

    private void applyBestScore(ObjectNode target, List<ObjectNode> atts) {
        List<ObjectNode> scored = new ArrayList<>();
        for (ObjectNode a : atts) {
            ObjectNode res = JsonUtil.objOf(a, "result");
            if (res != null && res.has("score") && !res.get("score").isNull()) scored.add(a);
        }
        if (scored.isEmpty()) return;
        ObjectNode best = scored.get(0);
        double bestRate = JsonUtil.doubleOf(JsonUtil.objOrEmpty(best, "result"), "scoreRate", 0);
        double bestScore = JsonUtil.doubleOf(JsonUtil.objOrEmpty(best, "result"), "score", 0);
        for (ObjectNode a : scored) {
            ObjectNode res = JsonUtil.objOrEmpty(a, "result");
            double rate = JsonUtil.doubleOf(res, "scoreRate", 0);
            double sc = JsonUtil.doubleOf(res, "score", 0);
            if (rate > bestRate || (rate == bestRate && sc > bestScore)) {
                best = a;
                bestRate = rate;
                bestScore = sc;
            }
        }
        ObjectNode bestRes = JsonUtil.objOrEmpty(best, "result");
        if (bestRes.has("score") && !bestRes.get("score").isNull()) target.put("bestScore", bestRes.get("score").asDouble());
        if (bestRes.has("scoreRate") && !bestRes.get("scoreRate").isNull()) target.put("bestScoreRate", bestRes.get("scoreRate").asDouble());
    }

    // ---------------------------------------------------------------- search / glossary

    @GetMapping("/search")
    public ObjectNode search(@RequestParam(defaultValue = "") String q, @CurrentUser ObjectNode user) {
        String query = q == null ? "" : q.trim();
        if (query.isEmpty()) {
            ObjectNode empty = JsonUtil.obj();
            empty.put("query", "");
            empty.putArray("schools");
            empty.putArray("tracks");
            empty.putArray("videos");
            empty.putArray("papers");
            empty.putArray("notes");
            return empty;
        }
        ObjectNode data = catalog.search(query);
        List<ObjectNode> notes = learning.listNotes(JsonUtil.str(user, "id"), null, query, null);
        Map<String, String> subjectNames = Map.of("politics", "政治", "english", "英语二", "math", "数学二", "408", "408");
        ArrayNode noteArr = data.putArray("notes");
        for (int i = 0; i < notes.size() && i < 6; i++) {
            ObjectNode n = notes.get(i);
            ObjectNode item = noteArr.addObject();
            item.put("type", "note");
            item.put("id", JsonUtil.str(n, "id"));
            item.put("title", JsonUtil.str(n, "title"));
            String upd = JsonUtil.str(n, "updatedAt");
            item.put("subtitle", "笔记 · " + subjectNames.getOrDefault(JsonUtil.str(n, "subject"), "其他")
                    + " · " + (upd.length() >= 10 ? upd.substring(0, 10) : upd));
            item.put("url", "/notes?open=" + JsonUtil.str(n, "id"));
        }
        return data;
    }

    @GetMapping("/glossary")
    public ObjectNode glossary(@RequestParam String word) {
        return catalog.glossary(word);
    }
}
