package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.NullNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeSet;

/** 内容目录业务：院校 / 路线 / 视频 / 真题的查询、覆盖层叠加、课程讲次构造与全局搜索。 */
@Service
public class CatalogService {

    public static final Map<String, String> SUBJECT_NAMES = Map.of(
            "politics", "思想政治理论",
            "english", "英语二",
            "math", "数学二",
            "408", "408 计算机学科专业基础"
    );

    public static final Map<String, String> SUB_SHORT = Map.of(
            "ds", "数据结构", "co", "计算机组成原理", "os", "操作系统", "cn", "计算机网络",
            "calculus", "高等数学", "linear", "线性代数", "reading", "阅读理解",
            "grammar", "语法", "translation", "翻译", "writing", "写作"
    );

    private final DataStore store;
    private final ContentService content;
    private final CatalogSyncService catalogSync;
    private final ObjectMapper mapper;
    private final AppProps props;

    public CatalogService(DataStore store, ContentService content, CatalogSyncService catalogSync, AppProps props) {
        this.store = store;
        this.content = content;
        this.catalogSync = catalogSync;
        this.props = props;
        this.mapper = store.mapper();
    }

    // ---------------------------------------------------------------- taxonomy

    private ObjectNode subject(String id, String name, String shortName, String code, String color, String english, String description) {
        ObjectNode m = JsonUtil.obj();
        m.put("id", id);
        m.put("name", name);
        m.put("short", shortName);
        m.put("code", code);
        m.put("color", color);
        m.put("english", english);
        m.put("description", description);
        return m;
    }

    private ObjectNode subSubject(String id, String name, String trackId, String color, int score, String description) {
        ObjectNode m = JsonUtil.obj();
        m.put("id", id);
        m.put("name", name);
        m.put("trackId", trackId);
        m.put("color", color);
        m.put("score", score);
        m.put("description", description);
        return m;
    }

    public ObjectNode taxonomy() {
        ObjectNode out = JsonUtil.obj();
        ArrayNode subjects = out.putArray("subjects");
        subjects.add(subject("politics", "思想政治理论", "政治", "101", "#B8523B", "Politics",
                "马原、毛中特、史纲、思修与当代世界经济与政治，选择题定下限，分析题定上限。"));
        subjects.add(subject("english", "英语二", "英语二", "204", "#3D5A80", "English II",
                "完形、阅读、新题型、翻译、写作。阅读是主战场，词汇与长难句是底盘。"));
        subjects.add(subject("math", "数学二", "数学二", "302", "#2E6B57", "Math II",
                "高等数学（不含三重积分、曲线曲面积分与无穷级数）+ 线性代数，计算能力决定稳定性。"));
        subjects.add(subject("408", "408 计算机学科专业基础", "408", "408", "#B8832C", "Computer Science 408",
                "数据结构 45 分、计算机组成原理 45 分、操作系统 35 分、计算机网络 25 分，共 150 分。"));
        ArrayNode subs = out.putArray("subSubjects");
        subs.add(subSubject("ds", "数据结构", "ds", "#C9502C", 45, "线性表、栈队列、树、图、查找与排序，算法设计题的主阵地。"));
        subs.add(subSubject("co", "计算机组成原理", "co", "#3D5A80", 45, "数据表示、运算器、存储系统、指令系统、CPU 与总线，概念多且细。"));
        subs.add(subSubject("os", "操作系统", "os", "#2E6B57", 35, "进程管理、内存管理、文件系统与 I/O，PV 操作与页表是高频难点。"));
        subs.add(subSubject("cn", "计算机网络", "cn", "#8A5A9E", 25, "体系结构、数据链路层、网络层、传输层与应用层，抓协议主线。"));
        out.set("stats", catalogStats());
        return out;
    }

    private ObjectNode catalogStats() {
        List<ObjectNode> schools = allSchoolsMerged();
        int c985 = 0, c211 = 0, cSf = 0;
        for (ObjectNode s : schools) {
            switch (JsonUtil.str(s, "level")) {
                case "985" -> c985++;
                case "211" -> c211++;
                default -> cSf++;
            }
        }
        int questionCount = 0;
        int papers = 0;
        for (JsonNode p : catalogSync.activeRoot("papers").path("papers")) {
            papers++;
            questionCount += p.path("questions").size();
        }
        ObjectNode m = JsonUtil.obj();
        m.put("schools", schools.size());
        m.put("schools985", c985);
        m.put("schools211", c211);
        m.put("schoolsShuangfei", cSf);
        m.put("tracks", size(catalogSync.activeRoot("routes").path("tracks")));
        m.put("videos", videosMerged().size());
        m.put("papers", papers);
        m.put("questions", questionCount);
        return m;
    }

    // ---------------------------------------------------------------- schools

    private ObjectNode publicMeta(String kind) {
        JsonNode metaNode = catalogSync.activeRoot(kind).path("meta");
        ObjectNode meta = metaNode.isObject() ? ((ObjectNode) metaNode).deepCopy() : JsonUtil.obj();
        meta.remove("feedUrl");
        return meta;
    }

    private ObjectNode schoolsMeta() {
        ObjectNode meta = publicMeta("schools");
        JsonNode root = catalogSync.activeRoot("schools");
        int latestYear = CatalogSyncService.yearOf(root);
        meta.put("latestYear", latestYear);
        JsonNode national = root.path("meta").path("nationalLine" + latestYear);
        if (!national.isObject()) national = root.path("meta").path("nationalLine2026");
        if (national.isObject()) meta.set("nationalLine", national.deepCopy());
        return meta;
    }

    /** 按 meta.years 与院校自身 score{年份} 字段动态计算最新年份/最新复试线/近三年均值与历史趋势。 */
    private ObjectNode decorateSchool(ObjectNode s) {
        JsonNode meta = catalogSync.activeRoot("schools").path("meta");
        java.util.TreeSet<Integer> yearSet = new java.util.TreeSet<>();
        JsonNode metaYears = meta.path("years");
        if (metaYears.isArray()) {
            for (JsonNode y : metaYears) {
                int year = y.asInt(0);
                if (year > 0 && s.has("score" + year)) yearSet.add(year);
            }
        }
        // 即使发布方忘记更新 meta.years，只要院校数据里出现 score2027 等新字段也能识别最新年份
        java.util.Iterator<String> fieldNames = s.fieldNames();
        while (fieldNames.hasNext()) {
            String field = fieldNames.next();
            if (field.matches("score\\d{4}") && s.path(field).isNumber()) {
                int year = Integer.parseInt(field.substring(5));
                if (year >= 2000 && year <= 2100) yearSet.add(year);
            }
        }
        if (yearSet.isEmpty()) {
            for (int y = 2024; y <= 2026; y++) if (s.has("score" + y)) yearSet.add(y);
        }
        if (yearSet.isEmpty()) return s;
        List<Integer> years = new ArrayList<>(yearSet);
        int latestYear = years.get(years.size() - 1);
        int prevYear = years.size() >= 2 ? years.get(years.size() - 2) : latestYear - 1;
        int from = Math.max(0, years.size() - 3);
        List<Integer> last3 = years.subList(from, years.size());
        int sum = 0;
        ArrayNode series = JsonUtil.arr();
        for (int y : years) {
            int score = JsonUtil.intOf(s, "score" + y, 0);
            ObjectNode row = series.addObject();
            row.put("year", y);
            row.put("score", score);
            if (y >= last3.get(0)) sum += score;
        }
        int avg = (int) Math.round((double) sum / last3.size());
        s.put("latestYear", latestYear);
        s.put("latestScore", JsonUtil.intOf(s, "score" + latestYear, 0));
        s.put("prevYear", prevYear);
        s.put("prevScore", JsonUtil.intOf(s, "score" + prevYear, 0));
        s.put("avgScore3y", avg);
        s.set("scoreSeries", series);
        ObjectNode singleLines = JsonUtil.objOf(s, "singleLines" + latestYear);
        if (singleLines == null) singleLines = JsonUtil.objOf(s, "singleLines2026");
        if (singleLines != null) {
            s.set("singleLinesLatest", singleLines.deepCopy());
            s.put("singleLinesYear", latestYear);
        }
        // 重建近三年历史趋势，避免新一年分数线更新后图表仍停留在旧年份
        JsonNode oldHistory = s.path("history");
        ArrayNode history = JsonUtil.arr();
        for (int y : last3) {
            ObjectNode row = null;
            if (oldHistory.isArray()) {
                for (JsonNode h : oldHistory) {
                    if (h.isObject() && h.path("year").asInt(0) == y) {
                        row = ((ObjectNode) h).deepCopy();
                        break;
                    }
                }
            }
            if (row == null) {
                row = JsonUtil.obj();
                ObjectNode lines = JsonUtil.objOf(s, "singleLines" + y);
                if (lines == null) lines = singleLines;
                row.put("politics", lines != null ? lines.path("politics").asInt(0) : 0);
                row.put("english", lines != null ? lines.path("english").asInt(0) : 0);
                row.put("math", lines != null ? lines.path("math").asInt(0) : 0);
                row.put("major", lines != null ? lines.path("major").asInt(0) : 0);
            }
            row.put("year", y);
            row.put("score", JsonUtil.intOf(s, "score" + y, 0));
            history.add(row);
        }
        s.set("history", history);
        return s;
    }

    public List<ObjectNode> allSchoolsMerged() {
        List<ObjectNode> out = new ArrayList<>();
        for (JsonNode s : catalogSync.activeRoot("schools").path("schools")) {
            ObjectNode merged = content.applySchool(s);
            if (merged != null) out.add(decorateSchool(merged));
        }
        return out;
    }

    public ObjectNode listSchools(String keyword, String region, String level, String tier, String exam,
                                  Boolean featured, String sort) {
        List<ObjectNode> all = allSchoolsMerged();
        String examFilter = upper(exam);
        String kw = lower(keyword);
        List<ObjectNode> filtered = new ArrayList<>();
        for (ObjectNode s : all) {
            if (!blank(region) && !region.equals(JsonUtil.str(s, "region"))) continue;
            if (!blank(level) && !level.equals(JsonUtil.str(s, "level"))) continue;
            if (!blank(tier) && !tier.equals(JsonUtil.str(s, "tier"))) continue;
            if (!examFilter.isEmpty() && !examFilter.equals(upper(JsonUtil.str(s, "exam")))) continue;
            if (featured != null && featured != JsonUtil.boolOf(s, "featured", false)) continue;
            if (!kw.isEmpty() && !schoolMatches(s, kw)) continue;
            filtered.add(s);
        }
        Comparator<ObjectNode> cmp = switch (lower(sort)) {
            case "score_asc" -> Comparator.comparingInt(n -> JsonUtil.intOf(n, "latestScore", 0));
            case "score_desc" -> Comparator.<ObjectNode>comparingInt(n -> JsonUtil.intOf(n, "latestScore", 0)).reversed();
            case "name" -> Comparator.comparing(n -> JsonUtil.str(n, "name"));
            default -> Comparator.<ObjectNode>comparingInt(n -> JsonUtil.boolOf(n, "featured", false) ? 0 : 1)
                    .thenComparing(n -> -JsonUtil.intOf(n, "latestScore", 0));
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
        int sum = 0;
        for (ObjectNode s : all) sum += JsonUtil.intOf(s, "latestScore", 0);
        stats.put("avgScore", all.isEmpty() ? 0 : Math.round((double) sum / all.size()));
        stats.set("meta", schoolsMeta());
        return out;
    }

    private boolean schoolMatches(JsonNode s, String kw) {
        String haystack = String.join(" ",
                JsonUtil.str(s, "name"), JsonUtil.str(s, "province"), JsonUtil.str(s, "city"),
                JsonUtil.str(s, "region"), JsonUtil.str(s, "college"), JsonUtil.str(s, "program"),
                JsonUtil.str(s, "csRating"), text(s, "tags"), JsonUtil.str(s, "exam"), text(s, "examSubjects"));
        return haystack.toLowerCase(Locale.ROOT).contains(kw);
    }

    public ObjectNode school(String id) {
        JsonNode raw = findById(catalogSync.activeRoot("schools").path("schools"), id);
        if (raw == null) throw ApiException.notFound("院校不存在: " + id);
        ObjectNode merged = content.applySchool(raw);
        if (merged == null) throw ApiException.notFound("院校不存在或已下线");
        decorateSchool(merged);
        attachTrend(merged);
        return merged;
    }

    /** 管理员视角的原始院校数据（未叠加覆盖层，用于补丁基线与存在性校验）。 */
    public ObjectNode rawSchool(String id) {
        JsonNode raw = findById(catalogSync.activeRoot("schools").path("schools"), id);
        if (raw == null) throw ApiException.notFound("院校不存在: " + id);
        ObjectNode out = ((ObjectNode) raw).deepCopy();
        attachTrend(out);
        return out;
    }

    private void attachTrend(ObjectNode out) {
        JsonNode history = out.path("history");
        if (history.isArray() && !history.isEmpty()) {
            int first = history.get(0).path("score").asInt();
            int last = history.get(history.size() - 1).path("score").asInt();
            int min = last, max = last;
            for (JsonNode h : history) {
                int sc = h.path("score").asInt();
                min = Math.min(min, sc);
                max = Math.max(max, sc);
            }
            ObjectNode stats = out.putObject("trend");
            stats.put("from", first);
            stats.put("to", last);
            stats.put("delta", last - first);
            stats.put("min", min);
            stats.put("max", max);
        }
    }

    // ---------------------------------------------------------------- routes

    public ObjectNode routes() {
        ObjectNode out = catalogSync.activeRoot("routes").deepCopy();
        if (out.path("meta").isObject()) ((ObjectNode) out.path("meta")).remove("feedUrl");
        return out;
    }

    public ObjectNode route(String trackId) {
        JsonNode track = findById(catalogSync.activeRoot("routes").path("tracks"), trackId);
        if (track == null) throw ApiException.notFound("学习路线不存在: " + trackId);
        return ((ObjectNode) track).deepCopy();
    }

    public List<ObjectNode> flattenTrackNodes(JsonNode track) {
        List<ObjectNode> nodes = new ArrayList<>();
        for (JsonNode stage : track.path("stages")) {
            for (JsonNode node : stage.path("nodes")) {
                ObjectNode n = ((ObjectNode) node).deepCopy();
                n.put("stageId", JsonUtil.str(stage, "id"));
                n.put("stageName", JsonUtil.str(stage, "name"));
                n.put("trackId", JsonUtil.str(track, "id"));
                n.put("trackShortName", JsonUtil.str(track, "shortName"));
                n.put("subject", JsonUtil.str(track, "subject"));
                nodes.add(n);
            }
        }
        return nodes;
    }

    // ---------------------------------------------------------------- videos

    public List<ObjectNode> videosMerged() {
        List<ObjectNode> out = new ArrayList<>();
        for (JsonNode v : catalogSync.activeRoot("videos").path("videos")) {
            ObjectNode merged = content.applyVideo(v);
            if (merged != null) out.add(merged);
        }
        out.sort(Comparator.comparingInt(n -> JsonUtil.intOf(n, "order", 0)));
        return out;
    }

    private ObjectNode videoSummary(JsonNode v) {
        ObjectNode copy = ((ObjectNode) v).deepCopy();
        int questionCount = v.path("quiz").size();
        copy.remove(List.of("quiz", "scenes"));
        copy.put("questionCount", questionCount);
        return copy;
    }

    public List<ObjectNode> videoSummaries() {
        List<ObjectNode> out = new ArrayList<>();
        for (ObjectNode v : videosMerged()) out.add(videoSummary(v));
        return out;
    }

    public ObjectNode listVideos(String subject, String difficulty, String keyword) {
        List<ObjectNode> all = videosMerged();
        String kw = lower(keyword);
        List<ObjectNode> filtered = new ArrayList<>();
        for (ObjectNode v : all) {
            if (!blank(subject) && !subject.equals(JsonUtil.str(v, "subject"))) continue;
            if (!blank(difficulty) && !difficulty.equals(JsonUtil.str(v, "difficulty"))) continue;
            if (!kw.isEmpty()) {
                String haystack = (JsonUtil.str(v, "title") + " " + JsonUtil.str(v, "instructor") + " "
                        + JsonUtil.str(v, "description") + " " + text(v, "tags") + " " + JsonUtil.str(v, "subSubject"))
                        .toLowerCase(Locale.ROOT);
                if (!haystack.contains(kw)) continue;
            }
            filtered.add(v);
        }
        ObjectNode out = JsonUtil.obj();
        ArrayNode items = out.putArray("items");
        for (ObjectNode v : filtered) items.add(videoSummary(v));
        out.put("total", filtered.size());
        ObjectNode stats = out.putObject("stats");
        stats.put("total", all.size());
        ObjectNode bySubject = stats.putObject("bySubject");
        for (ObjectNode v : all) {
            String s = JsonUtil.str(v, "subject");
            bySubject.put(s, bySubject.path(s).asInt(0) + 1);
        }
        out.set("courses", catalogSync.activeRoot("videos").path("meta").path("biliCourses").deepCopy());
        ObjectNode metaCopy = ((ObjectNode) catalogSync.activeRoot("videos").path("meta")).deepCopy();
        metaCopy.remove("feedUrl");
        out.set("meta", metaCopy);
        return out;
    }

    /** 公开视频详情：叠加覆盖层、附带所属课程元数据，并剥离课后题答案与解析。 */
    public ObjectNode videoPublic(String id) {
        JsonNode raw = findById(catalogSync.activeRoot("videos").path("videos"), id);
        if (raw == null) throw ApiException.notFound("视频不存在: " + id);
        ObjectNode merged = content.applyVideo(raw);
        if (merged == null) throw ApiException.notFound("视频不存在或已下线");
        ObjectNode out = merged.deepCopy();
        attachBiliCourse(out);
        stripQuizAnswers(out);
        return out;
    }

    private void attachBiliCourse(ObjectNode out) {
        String courseId = JsonUtil.str(out, "biliCourseId");
        if (courseId.isEmpty()) return;
        JsonNode course = findById(catalogSync.activeRoot("videos").path("meta").path("biliCourses"), courseId);
        if (course != null) out.set("biliCourse", course.deepCopy());
    }

    private void stripQuizAnswers(ObjectNode video) {
        JsonNode quiz = video.path("quiz");
        if (quiz.isArray()) {
            for (JsonNode q : quiz) {
                if (q instanceof ObjectNode qo) {
                    qo.remove(List.of("answer", "acceptedAnswers", "explanation", "scorePoints", "answerText", "errorType"));
                }
            }
        }
    }

    public ObjectNode videoFull(String id) {
        JsonNode raw = findById(catalogSync.activeRoot("videos").path("videos"), id);
        if (raw == null) throw ApiException.notFound("视频不存在: " + id);
        ObjectNode merged = content.applyVideo(raw);
        if (merged == null) throw ApiException.notFound("视频不存在或已下线");
        return merged;
    }

    /** 管理员视角的原始视频数据（未叠加覆盖层）。 */
    public ObjectNode rawVideo(String id) {
        JsonNode raw = findById(catalogSync.activeRoot("videos").path("videos"), id);
        if (raw == null) throw ApiException.notFound("视频不存在: " + id);
        return ((ObjectNode) raw).deepCopy();
    }

    public ObjectNode videoFullOrCourse(String id) {
        try {
            return videoFull(id);
        } catch (ApiException e) {
            if (e.getStatus() == 404 && id != null && id.startsWith("course-")) {
                return buildCourseLecture(id);
            }
            throw e;
        }
    }

    public Map<String, String> videoTitles() {
        Map<String, String> out = new LinkedHashMap<>();
        for (ObjectNode v : videosMerged()) out.put(JsonUtil.str(v, "id"), JsonUtil.str(v, "title"));
        return out;
    }

    public List<JsonNode> coursesMeta() {
        List<JsonNode> out = new ArrayList<>();
        for (JsonNode c : catalogSync.activeRoot("videos").path("meta").path("biliCourses")) out.add(c);
        return out;
    }

    /** 把任意课程的某个 B 站分 P 包装成一节「原课课堂」（用于章节首讲访问）。 */
    public ObjectNode buildCourseLecture(String videoId) {
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("^course-(.+)-p(\\d+)$").matcher(videoId == null ? "" : videoId);
        if (!m.matches()) throw ApiException.notFound("课程讲次不存在");
        String courseId = m.group(1);
        int pageNo = Integer.parseInt(m.group(2));
        JsonNode course = null;
        for (JsonNode c : coursesMeta()) {
            if (courseId.equals(JsonUtil.str(c, "id"))) {
                course = c;
                break;
            }
        }
        if (course == null) throw ApiException.notFound("课程不存在");
        JsonNode pages = course.path("pages");
        int idx = -1;
        for (int i = 0; i < pages.size(); i++) {
            if (pages.get(i).path("page").asInt(-1) == pageNo) {
                idx = i;
                break;
            }
        }
        if (idx < 0) throw ApiException.notFound("该讲次不存在");
        JsonNode page = pages.get(idx);
        String chapter = blank(JsonUtil.str(page, "chapter")) ? "课程章节" : JsonUtil.str(page, "chapter");
        List<JsonNode> chapterPages = new ArrayList<>();
        int chapterStartIdx = -1;
        for (int i = 0; i < pages.size(); i++) {
            String pc = blank(JsonUtil.str(pages.get(i), "chapter")) ? "课程章节" : JsonUtil.str(pages.get(i), "chapter");
            if (pc.equals(chapter)) {
                if (chapterStartIdx < 0) chapterStartIdx = i;
                chapterPages.add(pages.get(i));
            }
        }
        int firstPage = chapterPages.isEmpty() ? pageNo : chapterPages.get(0).path("page").asInt(pageNo);
        JsonNode prevPage = idx > 0 ? pages.get(idx - 1) : null;
        JsonNode nextPage = idx + 1 < pages.size() ? pages.get(idx + 1) : null;
        String rawPart = blank(JsonUtil.str(page, "part")) ? ("第 " + pageNo + " 讲") : JsonUtil.str(page, "part");
        String title = cleanLessonTitle(rawPart);
        String owner = JsonUtil.str(course, "owner");
        String courseTitle = JsonUtil.str(course, "title");
        String subject = blank(JsonUtil.str(course, "subject")) ? "408" : JsonUtil.str(course, "subject");
        String subSubject = JsonUtil.str(course, "subSubject");
        String subjectName = SUBJECT_NAMES.getOrDefault(subject, subject);
        String subName = SUB_SHORT.getOrDefault(subSubject, "");
        int durationRaw = JsonUtil.intOf(page, "duration", 0);
        int durMin = durationRaw > 0 ? Math.max(1, (int) Math.round(durationRaw / 60.0)) : 25;
        int chapterPos = idx - chapterStartIdx + 1;

        ObjectNode out = JsonUtil.obj();
        out.put("id", videoId);
        out.put("isCourseLecture", true);
        out.put("subject", subject);
        out.put("subjectName", subjectName);
        out.put("subSubject", subSubject);
        out.put("subSubjectName", subName.isEmpty() ? subjectName : subName);
        out.put("title", title);
        out.put("instructor", owner);
        out.put("instructorTag", blank(JsonUtil.str(course, "qualityTag")) ? "原课精讲" : JsonUtil.str(course, "qualityTag"));
        out.put("durationMin", durMin);
        out.put("durationLabel", durMin + " 分钟");
        out.put("difficulty", "基础");
        out.put("rating", 9.5);
        out.put("learners", JsonUtil.intOf(course.path("stats"), "views", 0));
        ArrayNode tags = out.putArray("tags");
        tags.add(chapter);
        tags.add(courseTitle.length() > 20 ? courseTitle.substring(0, 20) : courseTitle);
        tags.add(subjectName);
        out.put("description", "《" + courseTitle + "》" + chapter + " 第 " + pageNo + " 讲：" + rawPart
                + "。来自 " + owner + " 原课，对应 B 站第 " + pageNo + " 个分 P。");
        out.put("summary", "本节是《" + courseTitle + "》" + chapter + " 的第 " + pageNo + " 讲「" + title
                + "」，主要围绕该小节的讲义内容展开。学习时先观看原课理解概念与例题，再用图文精讲梳理本节脉络，最后对照章节目录把前后讲次串联起来。");

        ArrayNode highlights = out.putArray("highlights");
        highlights.add(chapter);
        highlights.add("原课第 " + pageNo + " 讲");
        highlights.add(rawPart);

        ArrayNode scenes = out.putArray("scenes");
        // 01 本节定位
        ObjectNode s1 = scenes.addObject();
        s1.put("kicker", "01 / 本节定位");
        s1.put("title", chapter + " · 第 " + pageNo + " 讲");
        s1.put("narration", "本节是《" + courseTitle + "》" + chapter + " 的第 " + (pageNo - firstPage + 1)
                + " 讲，来自 " + owner + " 原课第 " + pageNo + " 个分 P：" + rawPart + "。");
        ArrayNode b1 = s1.putArray("bullets");
        b1.add("所属章节：" + chapter + "（本章共 " + chapterPages.size() + " 讲）");
        b1.add("原课分 P：第 " + pageNo + " 讲 · " + rawPart);
        b1.add("课程版本：" + JsonUtil.str(course, "edition"));
        s1.put("tip", "先完整观看本节原课，再结合章节目录把前后小节串起来。");
        s1.put("duration", 120);

        // 02 前后讲衔接
        ObjectNode s2 = scenes.addObject();
        s2.put("kicker", "02 / 前后讲衔接");
        s2.put("title", "第 " + pageNo + " 讲在" + chapter + "中的位置");
        String prevTitle = prevPage == null ? "" : cleanLessonTitle(JsonUtil.str(prevPage, "part"));
        String nextTitle = nextPage == null ? "" : cleanLessonTitle(JsonUtil.str(nextPage, "part"));
        String narration2 = "本讲「" + title + "」位于《" + courseTitle + "》第 " + pageNo + " 个分 P，是" + chapter + "的第 "
                + chapterPos + " 讲。"
                + (prevPage != null ? "上一讲是第 " + prevPage.path("page").asInt() + " 讲「" + prevTitle + "」；" : "这是课程的第一讲；")
                + (nextPage != null ? "下一讲是第 " + nextPage.path("page").asInt() + " 讲「" + nextTitle + "」。" : "这是课程的最后一讲。");
        s2.put("narration", narration2);
        ArrayNode b2 = s2.putArray("bullets");
        b2.add(prevPage != null ? "上一讲：第 " + prevPage.path("page").asInt() + " 讲 " + prevTitle : "上一讲：无（本节为第一讲）");
        b2.add("本讲：第 " + pageNo + " 讲 " + rawPart);
        b2.add(nextPage != null ? "下一讲：第 " + nextPage.path("page").asInt() + " 讲 " + nextTitle : "下一讲：无（本节为最后一讲）");
        b2.add("本章共 " + chapterPages.size() + " 讲：第 " + chapterPages.get(0).path("page").asInt()
                + " 讲 — 第 " + chapterPages.get(chapterPages.size() - 1).path("page").asInt() + " 讲");
        s2.put("tip", "遇到听不懂的推导先记下时间点，看完本节后回看右侧目录定位到对应小节。");
        s2.put("duration", 150);

        // 03 本节学习任务
        ObjectNode s3 = scenes.addObject();
        s3.put("kicker", "03 / 本节学习任务");
        s3.put("title", "学完「" + title + "」要掌握什么");
        s3.put("narration", "观看 " + owner + " 原课本节后，用 3 句话写下「" + title + "」的核心结论；完成后从右侧目录进入下一讲。");
        ArrayNode b3 = s3.putArray("bullets");
        b3.add("第一遍：1.0—1.25 倍速完整观看第 " + pageNo + " 讲原课，标记卡点");
        b3.add("第二遍：只看卡点片段，结合本页图文精讲梳理「" + title + "」的结构");
        b3.add("收尾：写下核心结论与易错点，完成页面下方配套练习检验掌握度");
        s3.put("tip", "本节为原课分 P 导学，配套练习选自本课程精选精讲的同类课后题，可随时反复练习。");
        s3.put("duration", 90);

        // 配套练习：取同课程最接近的精选精讲课后题
        ArrayNode quiz = JsonUtil.arr();
        ObjectNode quizFrom = null;
        try {
            List<ObjectNode> vids = videoSummaries();
            List<ObjectNode> same = new ArrayList<>();
            for (ObjectNode v : vids) if (courseId.equals(JsonUtil.str(v, "biliCourseId"))) same.add(v);
            if (same.isEmpty()) {
                for (ObjectNode v : vids) if (subject.equals(JsonUtil.str(v, "subject"))) same.add(v);
            }
            if (!same.isEmpty()) {
                ObjectNode nearest = same.get(0);
                int bestDist = Math.abs(JsonUtil.intOf(nearest, "biliStart", 0) - idx);
                for (ObjectNode v : same) {
                    int dist = Math.abs(JsonUtil.intOf(v, "biliStart", 0) - idx);
                    if (dist < bestDist) {
                        nearest = v;
                        bestDist = dist;
                    }
                }
                ObjectNode full = videoFull(JsonUtil.str(nearest, "id"));
                JsonNode fullQuiz = full.path("quiz");
                if (fullQuiz.isArray()) {
                    for (JsonNode q : fullQuiz) quiz.add(q.deepCopy());
                }
                quizFrom = JsonUtil.obj();
                quizFrom.put("videoId", JsonUtil.str(nearest, "id"));
                quizFrom.put("title", JsonUtil.str(nearest, "title"));
            }
        } catch (Exception ignored) {
            quiz = JsonUtil.arr();
        }
        out.set("quiz", quiz);
        if (quizFrom != null) out.set("quizFromVideo", quizFrom);
        else out.set("quizFromVideo", NullNode.instance);
        out.put("bilibiliUrl", "https://www.bilibili.com/video/" + JsonUtil.str(course, "bvid") + "?p=" + pageNo);
        out.put("order", 999);
        out.put("lessonCount", 3);
        out.put("biliCourseId", courseId);
        out.put("biliStart", idx);
        out.put("biliPage", pageNo);
        out.put("biliPagePart", rawPart);
        out.put("courseTitle", courseTitle);
        out.put("courseOwner", owner);
        out.put("courseEdition", JsonUtil.str(course, "edition"));
        int pageCount = JsonUtil.intOf(course, "pageCount", pages.size());
        out.put("coursePageCount", pageCount);
        out.put("lectureLabel", "第 " + pageNo + " 讲");
        out.put("lessonNo", pageNo);
        out.put("chapterTitle", chapter);
        out.put("chapterRange", chapter);
        out.put("chapterNo", idx + 1);
        out.put("lessonRangeLabel", "课程第 " + pageNo + " 讲");
        out.put("chapterFirstPage", firstPage);
        out.set("biliCourse", course.deepCopy());
        return out;
    }

    public static String cleanLessonTitle(String raw) {
        String s = raw == null ? "" : raw;
        s = s.replaceAll("^\\d+(?:[._]\\d+)*[._]\\s*", "").replace("_", " · ").trim();
        return s.isEmpty() ? (raw == null ? "" : raw) : s;
    }

    // ---------------------------------------------------------------- papers

    public List<ObjectNode> papersMerged() {
        List<ObjectNode> out = new ArrayList<>();
        for (JsonNode p : catalogSync.activeRoot("papers").path("papers")) {
            ObjectNode merged = content.applyPaper(p);
            if (merged != null) out.add(merged);
        }
        return out;
    }

    public ObjectNode paperSummary(JsonNode p) {
        ObjectNode s = JsonUtil.obj();
        s.put("id", JsonUtil.str(p, "id"));
        s.put("year", p.path("year").asInt());
        s.put("subject", JsonUtil.str(p, "subject"));
        s.put("subjectName", JsonUtil.str(p, "subjectName"));
        s.put("title", JsonUtil.str(p, "title"));
        s.put("shortTitle", JsonUtil.str(p, "shortTitle"));
        s.put("durationMin", JsonUtil.intOf(p, "durationMin", 180));
        s.put("difficulty", JsonUtil.str(p, "difficulty"));
        s.put("description", JsonUtil.str(p, "description"));
        s.put("source", JsonUtil.str(p, "source"));
        s.set("tags", p.path("tags").deepCopy());
        JsonNode questions = p.path("questions");
        s.put("questionCount", questions.size());
        double totalScore = 0;
        for (JsonNode q : questions) totalScore += q.path("score").asDouble(0);
        s.put("totalScore", totalScore == Math.rint(totalScore) ? (long) totalScore : totalScore);
        ArrayNode sections = s.putArray("sections");
        for (JsonNode sec : p.path("sections")) {
            ObjectNode so = sections.addObject();
            so.put("name", JsonUtil.str(sec, "name"));
            so.put("type", JsonUtil.str(sec, "type"));
            so.put("count", sec.path("questionIds").size());
            int secScore = 0;
            for (JsonNode q : questions) {
                if (JsonUtil.str(sec, "name").equals(JsonUtil.str(q, "section"))) secScore += q.path("score").asDouble(0);
            }
            so.put("score", secScore);
        }
        s.put("passageCount", p.path("passages").size());
        if (JsonUtil.boolOf(p, "hasOverride", false)) {
            s.put("hasOverride", true);
            s.put("overrideUpdatedAt", JsonUtil.str(p, "overrideUpdatedAt"));
        }
        return s;
    }

    private ObjectNode paperFacets(JsonNode all) {
        ObjectNode facets = JsonUtil.obj();
        ArrayNode subjects = facets.putArray("subjects");
        String[][] subs = {{"politics", "政治"}, {"english", "英语二"}, {"math", "数学二"}, {"408", "408"}};
        for (String[] sub : subs) {
            int count = 0;
            for (JsonNode p : all) if (sub[0].equals(JsonUtil.str(p, "subject"))) count++;
            ObjectNode so = subjects.addObject();
            so.put("id", sub[0]);
            so.put("name", sub[1]);
            so.put("count", count);
        }
        ArrayNode years = facets.putArray("years");
        TreeSet<Integer> yearSet = new TreeSet<>(Comparator.reverseOrder());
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
        ObjectNode stats = JsonUtil.obj();
        stats.put("total", all.size());
        int q = 0;
        for (JsonNode p : all) q += p.path("questions").size();
        stats.put("questions", q);
        return stats;
    }

    public ObjectNode listPapers(String subject, Integer year, String keyword) {
        List<ObjectNode> merged = papersMerged();
        String kw = lower(keyword);
        List<ObjectNode> filtered = new ArrayList<>();
        for (ObjectNode p : merged) {
            if (!blank(subject) && !subject.equals(JsonUtil.str(p, "subject"))) continue;
            if (year != null && p.path("year").asInt() != year) continue;
            if (!kw.isEmpty()) {
                String haystack = (JsonUtil.str(p, "title") + " " + JsonUtil.str(p, "subjectName") + " "
                        + JsonUtil.str(p, "description") + " " + text(p, "tags") + " " + JsonUtil.str(p, "year"))
                        .toLowerCase(Locale.ROOT);
                if (!haystack.contains(kw)) continue;
            }
            filtered.add(p);
        }
        filtered.sort(Comparator.<ObjectNode>comparingInt(n -> -n.path("year").asInt())
                .thenComparingInt(n -> subjectOrder(JsonUtil.str(n, "subject"))));
        ObjectNode out = JsonUtil.obj();
        ArrayNode items = out.putArray("items");
        for (ObjectNode p : filtered) items.add(paperSummary(p));
        out.put("total", filtered.size());
        ArrayNode allArr = JsonUtil.arr();
        for (ObjectNode p : merged) allArr.add(p);
        out.set("facets", paperFacets(allArr));
        out.set("stats", paperStats(allArr));
        out.set("meta", publicMeta("papers"));
        return out;
    }

    public ObjectNode paperPublic(String id) {
        JsonNode raw = findById(catalogSync.activeRoot("papers").path("papers"), id);
        if (raw == null) throw ApiException.notFound("试卷不存在: " + id);
        ObjectNode merged = content.applyPaper(raw);
        ObjectNode out = merged == null ? ((ObjectNode) raw).deepCopy() : merged;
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

    public ObjectNode paperFull(String id) {
        JsonNode raw = findById(catalogSync.activeRoot("papers").path("papers"), id);
        if (raw == null) throw ApiException.notFound("试卷不存在: " + id);
        ObjectNode merged = content.applyPaper(raw);
        return merged == null ? ((ObjectNode) raw).deepCopy() : merged;
    }

    /** 管理员视角的原始试卷数据（未叠加覆盖层）。 */
    public ObjectNode rawPaperFull(String id) {
        JsonNode raw = findById(catalogSync.activeRoot("papers").path("papers"), id);
        if (raw == null) throw ApiException.notFound("试卷不存在: " + id);
        return ((ObjectNode) raw).deepCopy();
    }

    // ---------------------------------------------------------------- glossary / search

    public ObjectNode glossary(String word) {
        String target = lower(word);
        ObjectNode out = JsonUtil.obj();
        out.put("word", word);
        out.put("found", false);
        if (target.isEmpty()) return out;
        for (JsonNode p : catalogSync.activeRoot("papers").path("papers")) {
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
                        out.put("phonetic", JsonUtil.str(v, "phonetic"));
                        out.put("pos", JsonUtil.str(v, "pos"));
                        out.put("meaning", JsonUtil.str(v, "meaning"));
                        out.put("example", JsonUtil.str(v, "example"));
                        out.put("sourcePaperId", JsonUtil.str(p, "id"));
                        out.put("sourcePaperTitle", JsonUtil.str(p, "title"));
                        out.put("sourcePassageTitle", JsonUtil.str(passage, "title"));
                        return out;
                    }
                }
            }
        }
        return out;
    }

    public ObjectNode search(String q) {
        String kw = lower(q);
        ObjectNode out = JsonUtil.obj();
        out.put("query", q);
        ArrayNode schools = out.putArray("schools");
        ArrayNode tracks = out.putArray("tracks");
        ArrayNode videos = out.putArray("videos");
        ArrayNode papers = out.putArray("papers");
        if (kw.isEmpty()) return out;

        for (ObjectNode s : allSchoolsMerged()) {
            if (schools.size() >= 6) break;
            if (schoolMatches(s, kw)) {
                ObjectNode o = schools.addObject();
                o.put("type", "school");
                o.put("id", JsonUtil.str(s, "id"));
                o.put("title", JsonUtil.str(s, "name"));
                o.put("subtitle", JsonUtil.str(s, "province") + " · " + JsonUtil.str(s, "level") + " · 2026 平均复试线 "
                        + JsonUtil.str(s, "score2026"));
                o.put("url", "/schools?id=" + JsonUtil.str(s, "id"));
            }
        }
        for (JsonNode t : catalogSync.activeRoot("routes").path("tracks")) {
            if (tracks.size() >= 5) break;
            String hay = (JsonUtil.str(t, "name") + " " + JsonUtil.str(t, "description") + " "
                    + JsonUtil.str(t, "subjectName") + " " + text(t, "tags")).toLowerCase(Locale.ROOT);
            if (hay.contains(kw)) {
                ObjectNode o = tracks.addObject();
                o.put("type", "track");
                o.put("id", JsonUtil.str(t, "id"));
                o.put("title", JsonUtil.str(t, "name"));
                o.put("subtitle", JsonUtil.str(t, "subjectName") + " · " + t.path("totalHours").asInt() + " 小时 · "
                        + t.path("stages").size() + " 个阶段");
                o.put("url", "/routes/" + JsonUtil.str(t, "id"));
            }
        }
        for (ObjectNode v : videosMerged()) {
            if (videos.size() >= 6) break;
            String hay = (JsonUtil.str(v, "title") + " " + JsonUtil.str(v, "instructor") + " "
                    + JsonUtil.str(v, "description") + " " + text(v, "tags")).toLowerCase(Locale.ROOT);
            if (hay.contains(kw)) {
                ObjectNode o = videos.addObject();
                o.put("type", "video");
                o.put("id", JsonUtil.str(v, "id"));
                o.put("title", JsonUtil.str(v, "title"));
                o.put("subtitle", JsonUtil.str(v, "subjectName") + " · " + JsonUtil.str(v, "instructor") + " · "
                        + JsonUtil.str(v, "durationLabel"));
                o.put("url", "/videos/" + JsonUtil.str(v, "id"));
            }
        }
        for (ObjectNode p : papersMerged()) {
            if (papers.size() >= 6) break;
            String hay = (JsonUtil.str(p, "title") + " " + JsonUtil.str(p, "subjectName") + " "
                    + JsonUtil.str(p, "description") + " " + text(p, "tags") + " " + JsonUtil.str(p, "year"))
                    .toLowerCase(Locale.ROOT);
            if (hay.contains(kw)) {
                ObjectNode o = papers.addObject();
                o.put("type", "paper");
                o.put("id", JsonUtil.str(p, "id"));
                o.put("title", JsonUtil.str(p, "title"));
                o.put("subtitle", p.path("questions").size() + " 题 · " + p.path("durationMin").asInt() + " 分钟 · "
                        + JsonUtil.str(p, "difficulty"));
                o.put("url", "/papers/" + JsonUtil.str(p, "id"));
            }
        }
        return out;
    }

    // ---------------------------------------------------------------- helpers

    private ArrayNode facet(List<ObjectNode> array, String field) {
        Map<String, Integer> counts = new LinkedHashMap<>();
        for (ObjectNode n : array) {
            String v = field(n, field);
            counts.merge(v, 1, Integer::sum);
        }
        ArrayNode arr = JsonUtil.arr();
        counts.forEach((k, v) -> {
            ObjectNode o = arr.addObject();
            o.put("value", k);
            o.put("count", v);
        });
        return arr;
    }

    private static String field(JsonNode node, String name) {
        return JsonUtil.str(node, name);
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

    private JsonNode findById(JsonNode array, String id) {
        if (array == null || !array.isArray() || id == null) return null;
        for (JsonNode n : array) {
            if (id.equals(JsonUtil.str(n, "id"))) return n;
        }
        return null;
    }

    private int size(JsonNode node) {
        return node != null && node.isArray() ? node.size() : 0;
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
}
