package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

@RestController
@RequestMapping("/api")
public class CatalogController {

    private static final List<Map<String, Object>> SUBJECTS = List.of(
            subject("politics", "思想政治理论", "政治", "101", "#B8523B", "Politics",
                    "马原、毛中特、史纲、思修与当代世界经济与政治，选择题定下限，分析题定上限。"),
            subject("english", "英语二", "英语二", "204", "#3D5A80", "English II",
                    "完形、阅读、新题型、翻译、写作。阅读是主战场，词汇与长难句是底盘。"),
            subject("math", "数学二", "数学二", "302", "#2E6B57", "Math II",
                    "高等数学（不含三重积分、曲线曲面积分与无穷级数）+ 线性代数，计算能力决定稳定性。"),
            subject("408", "408 计算机学科专业基础", "408", "408", "#B8832C", "Computer Science 408",
                    "数据结构 45 分、计算机组成原理 45 分、操作系统 35 分、计算机网络 25 分，共 150 分。")
    );

    private static final List<Map<String, Object>> SUB_SUBJECTS = List.of(
            subSubject("ds", "数据结构", "ds", "#C9502C", 45, "线性表、栈队列、树、图、查找与排序，算法设计题的主阵地。"),
            subSubject("co", "计算机组成原理", "co", "#3D5A80", 45, "数据表示、运算器、存储系统、指令系统、CPU 与总线，概念多且细。"),
            subSubject("os", "操作系统", "os", "#2E6B57", 35, "进程管理、内存管理、文件系统与 I/O，PV 操作与页表是高频难点。"),
            subSubject("cn", "计算机网络", "cn", "#8A5A9E", 25, "体系结构、数据链路层、网络层、传输层与应用层，抓协议主线。")
    );

    private final DataStore store;
    private final ObjectMapper mapper;
    private final String internalKey;

    public CatalogController(DataStore store,
                             @Value("${catalog.internal-key:yantu-internal-key}") String internalKey) {
        this.store = store;
        this.mapper = store.mapper();
        this.internalKey = internalKey;
    }

    private static Map<String, Object> subject(String id, String name, String shortName, String code,
                                               String color, String english, String description) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("id", id);
        m.put("name", name);
        m.put("short", shortName);
        m.put("code", code);
        m.put("color", color);
        m.put("english", english);
        m.put("description", description);
        return m;
    }

    private static Map<String, Object> subSubject(String id, String name, String trackId, String color,
                                                  int score, String description) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("id", id);
        m.put("name", name);
        m.put("trackId", trackId);
        m.put("color", color);
        m.put("score", score);
        m.put("description", description);
        return m;
    }

    // ------------------------------------------------------------------ health / taxonomy

    @GetMapping("/health")
    public Map<String, Object> health() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("status", "UP");
        m.put("service", "yantu22408-catalog-service");
        m.put("schools", size(store.schoolsRoot().path("schools")));
        m.put("tracks", size(store.routesRoot().path("tracks")));
        m.put("videos", size(store.videosRoot().path("videos")));
        m.put("papers", size(store.papersRoot().path("papers")));
        return m;
    }

    @GetMapping("/taxonomy")
    public Map<String, Object> taxonomy() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("subjects", SUBJECTS);
        m.put("subSubjects", SUB_SUBJECTS);
        m.put("stats", catalogStats());
        return m;
    }

    private Map<String, Object> catalogStats() {
        JsonNode schools = store.schoolsRoot().path("schools");
        int c985 = 0, c211 = 0, cSf = 0;
        for (JsonNode s : schools) {
            switch (text(s, "level")) {
                case "985" -> c985++;
                case "211" -> c211++;
                default -> cSf++;
            }
        }
        int questionCount = 0;
        for (JsonNode p : store.papersRoot().path("papers")) {
            questionCount += p.path("questions").size();
        }
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("schools", schools.size());
        m.put("schools985", c985);
        m.put("schools211", c211);
        m.put("schoolsShuangfei", cSf);
        m.put("tracks", size(store.routesRoot().path("tracks")));
        m.put("videos", size(store.videosRoot().path("videos")));
        m.put("papers", size(store.papersRoot().path("papers")));
        m.put("questions", questionCount);
        return m;
    }

    // ------------------------------------------------------------------ schools

    @GetMapping("/schools")
    public ObjectNode listSchools(@RequestParam(required = false) String keyword,
                                  @RequestParam(required = false) String region,
                                  @RequestParam(required = false) String level,
                                  @RequestParam(required = false) String tier,
                                  @RequestParam(required = false) String exam,
                                  @RequestParam(required = false) Boolean featured,
                                  @RequestParam(required = false, defaultValue = "default") String sort) {
        JsonNode all = store.schoolsRoot().path("schools");
        String examFilter = upper(exam);
        String kw = lower(keyword);
        List<JsonNode> filtered = new ArrayList<>();
        for (JsonNode s : all) {
            if (!blank(region) && !region.equals(text(s, "region"))) continue;
            if (!blank(level) && !level.equals(text(s, "level"))) continue;
            if (!blank(tier) && !tier.equals(text(s, "tier"))) continue;
            if (!examFilter.isEmpty() && !examFilter.equals(upper(text(s, "exam")))) continue;
            if (featured != null && featured != s.path("featured").asBoolean(false)) continue;
            if (!kw.isEmpty() && !schoolMatches(s, kw)) continue;
            filtered.add(s);
        }
        Comparator<JsonNode> cmp = switch (lower(sort)) {
            case "score_asc" -> Comparator.comparingInt(n -> n.path("score2026").asInt());
            case "score_desc" -> Comparator.<JsonNode>comparingInt(n -> n.path("score2026").asInt()).reversed();
            case "name" -> Comparator.comparing(n -> text(n, "name"));
            default -> Comparator.<JsonNode>comparingInt(n -> n.path("featured").asBoolean(false) ? 0 : 1)
                    .thenComparing(n -> -n.path("score2026").asInt());
        };
        filtered.sort(cmp);

        ObjectNode out = mapper.createObjectNode();
        ArrayNode items = out.putArray("items");
        filtered.forEach(s -> items.add(s.deepCopy()));
        out.put("total", filtered.size());

        ObjectNode facets = out.putObject("facets");
        facets.set("regions", facet(all, "region"));
        facets.set("levels", facet(all, "level"));
        facets.set("tiers", facet(all, "tier"));
        facets.set("exams", facet(all, "exam"));

        ObjectNode stats = out.putObject("stats");
        stats.put("total", all.size());
        stats.put("avgScore", Math.round(all.findValues("score2026").stream()
                .mapToInt(JsonNode::asInt).average().orElse(0)));
        stats.set("meta", store.schoolsRoot().path("meta").deepCopy());
        return out;
    }

    private boolean schoolMatches(JsonNode s, String kw) {
        String haystack = String.join(" ",
                text(s, "name"), text(s, "province"), text(s, "city"), text(s, "region"),
                text(s, "college"), text(s, "program"), text(s, "csRating"), text(s, "tags"),
                text(s, "exam"), text(s, "examSubjects"));
        return haystack.toLowerCase(Locale.ROOT).contains(kw);
    }

    @GetMapping("/schools/{id}")
    public ObjectNode schoolDetail(@PathVariable String id) {
        JsonNode school = findById(store.schoolsRoot().path("schools"), id);
        if (school == null) throw notFound("院校不存在: " + id);
        ObjectNode out = school.deepCopy();
        JsonNode history = school.path("history");
        if (history.isArray() && !history.isEmpty()) {
            ObjectNode stats = out.putObject("trend");
            int first = history.get(0).path("score").asInt();
            int last = history.get(history.size() - 1).path("score").asInt();
            stats.put("from", first);
            stats.put("to", last);
            stats.put("delta", last - first);
            stats.put("min", history.findValues("score").stream().mapToInt(JsonNode::asInt).min().orElse(last));
            stats.put("max", history.findValues("score").stream().mapToInt(JsonNode::asInt).max().orElse(last));
        }
        return out;
    }

    // ------------------------------------------------------------------ routes

    @GetMapping("/routes")
    public ObjectNode listRoutes() {
        return store.routesRoot().deepCopy();
    }

    @GetMapping("/routes/{trackId}")
    public ObjectNode routeDetail(@PathVariable String trackId) {
        JsonNode track = findById(store.routesRoot().path("tracks"), trackId);
        if (track == null) throw notFound("学习路线不存在: " + trackId);
        return track.deepCopy();
    }

    // ------------------------------------------------------------------ videos

    @GetMapping("/videos")
    public ObjectNode listVideos(@RequestParam(required = false) String subject,
                                 @RequestParam(required = false) String difficulty,
                                 @RequestParam(required = false) String keyword) {
        JsonNode all = store.videosRoot().path("videos");
        String kw = lower(keyword);
        List<JsonNode> filtered = new ArrayList<>();
        for (JsonNode v : all) {
            if (!blank(subject) && !subject.equals(text(v, "subject"))) continue;
            if (!blank(difficulty) && !difficulty.equals(text(v, "difficulty"))) continue;
            if (!kw.isEmpty()) {
                String haystack = (text(v, "title") + " " + text(v, "instructor") + " " + text(v, "description")
                        + " " + text(v, "tags") + " " + text(v, "subSubject")).toLowerCase(Locale.ROOT);
                if (!haystack.contains(kw)) continue;
            }
            filtered.add(v);
        }
        filtered.sort(Comparator.comparingInt(n -> n.path("order").asInt(0)));
        ObjectNode out = mapper.createObjectNode();
        ArrayNode items = out.putArray("items");
        for (JsonNode v : filtered) items.add(videoSummary(v));
        out.put("total", filtered.size());
        out.set("stats", videoStats(all));
        out.set("courses", store.videosRoot().path("meta").path("biliCourses").deepCopy());
        out.set("meta", store.videosRoot().path("meta").deepCopy());
        return out;
    }

    private ObjectNode videoSummary(JsonNode v) {
        ObjectNode copy = v.deepCopy();
        copy.remove(List.of("quiz", "scenes"));
        copy.put("questionCount", v.path("quiz").size());
        return copy;
    }

    private ObjectNode videoStats(JsonNode all) {
        ObjectNode stats = mapper.createObjectNode();
        stats.put("total", all.size());
        ObjectNode bySubject = stats.putObject("bySubject");
        for (JsonNode v : all) {
            String s = text(v, "subject");
            bySubject.put(s, bySubject.path(s).asInt(0) + 1);
        }
        return stats;
    }

    @GetMapping("/videos/{id}")
    public ObjectNode videoDetail(@PathVariable String id) {
        JsonNode v = findById(store.videosRoot().path("videos"), id);
        if (v == null) throw notFound("视频不存在: " + id);
        ObjectNode out = v.deepCopy();
        JsonNode course = findById(store.videosRoot().path("meta").path("biliCourses"), text(v, "biliCourseId"));
        if (course != null) out.set("biliCourse", course.deepCopy());
        JsonNode quiz = out.path("quiz");
        if (quiz.isArray()) {
            for (JsonNode q : quiz) {
                if (q instanceof ObjectNode qo) {
                    qo.remove(List.of("answer", "acceptedAnswers", "explanation", "scorePoints"));
                }
            }
        }
        return out;
    }

    @GetMapping("/videos/{id}/full")
    public ObjectNode videoFull(@PathVariable String id,
                                @RequestHeader(value = "X-Internal-Key", required = false) String key) {
        requireInternal(key);
        JsonNode v = findById(store.videosRoot().path("videos"), id);
        if (v == null) throw notFound("视频不存在: " + id);
        return v.deepCopy();
    }

    // ------------------------------------------------------------------ papers

    @GetMapping("/papers")
    public ObjectNode listPapers(@RequestParam(required = false) String subject,
                                 @RequestParam(required = false) Integer year,
                                 @RequestParam(required = false) String keyword) {
        JsonNode all = store.papersRoot().path("papers");
        String kw = lower(keyword);
        List<JsonNode> filtered = new ArrayList<>();
        for (JsonNode p : all) {
            if (!blank(subject) && !subject.equals(text(p, "subject"))) continue;
            if (year != null && p.path("year").asInt() != year) continue;
            if (!kw.isEmpty()) {
                String haystack = (text(p, "title") + " " + text(p, "subjectName") + " " + text(p, "description")
                        + " " + text(p, "tags") + " " + text(p, "year")).toLowerCase(Locale.ROOT);
                if (!haystack.contains(kw)) continue;
            }
            filtered.add(p);
        }
        filtered.sort(Comparator.<JsonNode>comparingInt(n -> -n.path("year").asInt())
                .thenComparingInt(n -> subjectOrder(text(n, "subject"))));

        ObjectNode out = mapper.createObjectNode();
        ArrayNode items = out.putArray("items");
        for (JsonNode p : filtered) items.add(paperSummary(p));
        out.put("total", filtered.size());
        out.set("facets", paperFacets(all));
        out.set("stats", paperStats(all));
        return out;
    }

    private ObjectNode paperSummary(JsonNode p) {
        ObjectNode s = mapper.createObjectNode();
        s.put("id", text(p, "id"));
        s.put("year", p.path("year").asInt());
        s.put("subject", text(p, "subject"));
        s.put("subjectName", text(p, "subjectName"));
        s.put("title", text(p, "title"));
        s.put("shortTitle", text(p, "shortTitle"));
        s.put("durationMin", p.path("durationMin").asInt(180));
        s.put("difficulty", text(p, "difficulty"));
        s.put("description", text(p, "description"));
        s.put("source", text(p, "source"));
        s.put("tags", p.path("tags").deepCopy());
        JsonNode questions = p.path("questions");
        s.put("questionCount", questions.size());
        double totalScore = 0;
        for (JsonNode q : questions) totalScore += q.path("score").asDouble(0);
        s.put("totalScore", totalScore == Math.rint(totalScore) ? (long) totalScore : totalScore);
        ArrayNode sections = s.putArray("sections");
        for (JsonNode sec : p.path("sections")) {
            ObjectNode so = sections.addObject();
            so.put("name", text(sec, "name"));
            so.put("type", text(sec, "type"));
            so.put("count", sec.path("questionIds").size());
            int secScore = 0;
            for (JsonNode q : questions) {
                if (text(sec, "name").equals(text(q, "section"))) secScore += q.path("score").asDouble(0);
            }
            so.put("score", secScore);
        }
        int passages = p.path("passages").size();
        s.put("passageCount", passages);
        return s;
    }

    private ObjectNode paperFacets(JsonNode all) {
        ObjectNode facets = mapper.createObjectNode();
        ArrayNode subjects = facets.putArray("subjects");
        ArrayNode years = facets.putArray("years");
        for (Map<String, Object> sub : SUBJECTS) {
            int count = 0;
            for (JsonNode p : all) if (sub.get("id").equals(text(p, "subject"))) count++;
            ObjectNode so = subjects.addObject();
            so.put("id", (String) sub.get("id"));
            so.put("name", (String) sub.get("short"));
            so.put("count", count);
        }
        java.util.Set<Integer> yearSet = new java.util.TreeSet<>(java.util.Comparator.reverseOrder());
        for (JsonNode p : all) yearSet.add(p.path("year").asInt());
        for (int y : yearSet) {
            int count = 0;
            for (JsonNode p : all) if (p.path("year").asInt() == y) count++;
            if (count > 0) {
                ObjectNode yo = years.addObject();
                yo.put("year", y);
                yo.put("count", count);
            }
        }
        return facets;
    }

    private ObjectNode paperStats(JsonNode all) {
        ObjectNode stats = mapper.createObjectNode();
        stats.put("total", all.size());
        int q = 0;
        for (JsonNode p : all) q += p.path("questions").size();
        stats.put("questions", q);
        return stats;
    }

    @GetMapping("/papers/{id}")
    public ObjectNode paperPublic(@PathVariable String id) {
        JsonNode p = findById(store.papersRoot().path("papers"), id);
        if (p == null) throw notFound("试卷不存在: " + id);
        ObjectNode out = p.deepCopy();
        JsonNode questions = out.path("questions");
        if (questions.isArray()) {
            for (JsonNode q : questions) {
                if (q instanceof ObjectNode qo) {
                    qo.remove(List.of("answer", "acceptedAnswers", "explanation", "scorePoints", "errorType", "answerText"));
                }
            }
        }
        out.remove("answerKey");
        return out;
    }

    @GetMapping("/papers/{id}/full")
    public ObjectNode paperFull(@PathVariable String id,
                                @RequestHeader(value = "X-Internal-Key", required = false) String key) {
        requireInternal(key);
        JsonNode p = findById(store.papersRoot().path("papers"), id);
        if (p == null) throw notFound("试卷不存在: " + id);
        return p.deepCopy();
    }

    // ------------------------------------------------------------------ glossary

    @GetMapping("/glossary")
    public ObjectNode glossary(@RequestParam String word) {
        String target = lower(word);
        ObjectNode out = mapper.createObjectNode();
        out.put("word", word);
        out.put("found", false);
        if (target.isEmpty()) return out;
        for (JsonNode p : store.papersRoot().path("papers")) {
            for (JsonNode passage : p.path("passages")) {
                JsonNode vocab = passage.path("vocab");
                if (!vocab.isObject()) continue;
                var it = vocab.fields();
                while (it.hasNext()) {
                    var entry = it.next();
                    if (entry.getKey().equalsIgnoreCase(target)) {
                        JsonNode v = entry.getValue();
                        out.put("found", true);
                        out.put("word", entry.getKey());
                        out.put("phonetic", text(v, "phonetic"));
                        out.put("pos", text(v, "pos"));
                        out.put("meaning", text(v, "meaning"));
                        out.put("example", text(v, "example"));
                        out.put("sourcePaperId", text(p, "id"));
                        out.put("sourcePaperTitle", text(p, "title"));
                        out.put("sourcePassageTitle", text(passage, "title"));
                        return out;
                    }
                }
            }
        }
        return out;
    }

    // ------------------------------------------------------------------ search

    @GetMapping("/search")
    public ObjectNode search(@RequestParam String q) {
        String kw = lower(q);
        ObjectNode out = mapper.createObjectNode();
        out.put("query", q);
        ArrayNode schools = out.putArray("schools");
        ArrayNode tracks = out.putArray("tracks");
        ArrayNode videos = out.putArray("videos");
        ArrayNode papers = out.putArray("papers");
        if (kw.isEmpty()) return out;

        for (JsonNode s : store.schoolsRoot().path("schools")) {
            if (schools.size() >= 6) break;
            if (schoolMatches(s, kw)) {
                ObjectNode o = schools.addObject();
                o.put("type", "school");
                o.put("id", text(s, "id"));
                o.put("title", text(s, "name"));
                o.put("subtitle", text(s, "province") + " · " + text(s, "level") + " · 2026 平均复试线 " + text(s, "score2026"));
                o.put("url", "/schools?id=" + text(s, "id"));
            }
        }
        for (JsonNode t : store.routesRoot().path("tracks")) {
            if (tracks.size() >= 5) break;
            String hay = (text(t, "name") + " " + text(t, "description") + " " + text(t, "subjectName") + " " + text(t, "tags")).toLowerCase(Locale.ROOT);
            if (hay.contains(kw)) {
                ObjectNode o = tracks.addObject();
                o.put("type", "track");
                o.put("id", text(t, "id"));
                o.put("title", text(t, "name"));
                o.put("subtitle", text(t, "subjectName") + " · " + t.path("totalHours").asInt() + " 小时 · " + t.path("stages").size() + " 个阶段");
                o.put("url", "/routes/" + text(t, "id"));
            }
        }
        for (JsonNode v : store.videosRoot().path("videos")) {
            if (videos.size() >= 6) break;
            String hay = (text(v, "title") + " " + text(v, "instructor") + " " + text(v, "description") + " " + text(v, "tags")).toLowerCase(Locale.ROOT);
            if (hay.contains(kw)) {
                ObjectNode o = videos.addObject();
                o.put("type", "video");
                o.put("id", text(v, "id"));
                o.put("title", text(v, "title"));
                o.put("subtitle", text(v, "subjectName") + " · " + text(v, "instructor") + " · " + text(v, "durationLabel"));
                o.put("url", "/videos/" + text(v, "id"));
            }
        }
        for (JsonNode p : store.papersRoot().path("papers")) {
            if (papers.size() >= 6) break;
            String hay = (text(p, "title") + " " + text(p, "subjectName") + " " + text(p, "description") + " " + text(p, "tags") + " " + text(p, "year")).toLowerCase(Locale.ROOT);
            if (hay.contains(kw)) {
                ObjectNode o = papers.addObject();
                o.put("type", "paper");
                o.put("id", text(p, "id"));
                o.put("title", text(p, "title"));
                o.put("subtitle", p.path("questions").size() + " 题 · " + p.path("durationMin").asInt() + " 分钟 · " + text(p, "difficulty"));
                o.put("url", "/papers/" + text(p, "id"));
            }
        }
        return out;
    }

    // ------------------------------------------------------------------ helpers

    private void requireInternal(String key) {
        if (!internalKey.equals(key)) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "内部接口需要有效的 X-Internal-Key");
        }
    }

    private ResponseStatusException notFound(String msg) {
        return new ResponseStatusException(HttpStatus.NOT_FOUND, msg);
    }

    private JsonNode findById(JsonNode array, String id) {
        if (array == null || !array.isArray()) return null;
        for (JsonNode n : array) {
            if (id.equals(text(n, "id"))) return n;
        }
        return null;
    }

    private ArrayNode facet(JsonNode array, String field) {
        Map<String, Integer> counts = new LinkedHashMap<>();
        for (JsonNode n : array) {
            String v = text(n, field);
            counts.merge(v, 1, Integer::sum);
        }
        ArrayNode arr = mapper.createArrayNode();
        counts.forEach((k, v) -> {
            ObjectNode o = arr.addObject();
            o.put("value", k);
            o.put("count", v);
        });
        return arr;
    }

    private int subjectOrder(String subject) {
        return switch (subject) {
            case "politics" -> 0;
            case "english" -> 1;
            case "math" -> 2;
            case "408" -> 3;
            default -> 9;
        };
    }

    private static String text(JsonNode node, String field) {
        JsonNode v = node.get(field);
        if (v == null || v.isNull()) return "";
        if (v.isArray()) {
            StringBuilder sb = new StringBuilder();
            for (JsonNode item : v) {
                if (item.isValueNode()) {
                    if (sb.length() > 0) sb.append(' ');
                    sb.append(item.asText());
                }
            }
            return sb.toString();
        }
        return v.asText();
    }

    private static String lower(String s) {
        return s == null ? "" : s.trim().toLowerCase(Locale.ROOT);
    }

    private static String upper(String s) {
        return s == null ? "" : s.trim().toUpperCase(Locale.ROOT);
    }

    private static boolean blank(String s) {
        return s == null || s.isBlank();
    }

    private int size(JsonNode node) {
        return node != null && node.isArray() ? node.size() : 0;
    }
}
