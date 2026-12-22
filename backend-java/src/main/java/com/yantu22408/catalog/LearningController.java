package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

@RestController
@RequestMapping("/api")
public class LearningController {

    private static final Set<String> STOPWORDS = Set.of(
            "the", "a", "an", "and", "or", "but", "of", "to", "in", "on", "for", "with", "is", "are", "was", "were",
            "be", "been", "have", "has", "do", "not", "that", "this", "it", "they", "we", "you", "he", "she", "as",
            "by", "from", "at", "which", "who", "more", "may", "can", "will", "would", "their", "its", "our", "your"
    );

    private final LearningService learning;
    private final CatalogService catalog;
    private final RedisStore store;
    private final RateLimiter rateLimiter;
    private final AiClient aiClient;

    public LearningController(LearningService learning, CatalogService catalog, RedisStore store,
                              RateLimiter rateLimiter, AiClient aiClient) {
        this.learning = learning;
        this.catalog = catalog;
        this.store = store;
        this.rateLimiter = rateLimiter;
        this.aiClient = aiClient;
    }

    // ---------------------------------------------------------------- practice

    @PostMapping("/practice/start")
    public ObjectNode practiceStart(@RequestBody ObjectNode body, @CurrentUser ObjectNode user) {
        String paperId = JsonUtil.str(body, "paperId");
        String mode = body.has("mode") && !body.get("mode").isNull() ? JsonUtil.str(body, "mode") : "paper";
        String questionId = body.has("questionId") && !body.get("questionId").isNull() ? JsonUtil.str(body, "questionId") : null;
        return learning.startPractice(JsonUtil.str(user, "id"), paperId, mode, questionId);
    }

    @PostMapping("/practice/{attemptId}/submit")
    public ObjectNode practiceSubmit(@PathVariable String attemptId, @RequestBody(required = false) ObjectNode body,
                                     @CurrentUser ObjectNode user) {
        ObjectNode answers = body == null ? JsonUtil.obj() : JsonUtil.objOf(body, "answers");
        if (answers == null) answers = JsonUtil.obj();
        Integer elapsed = body != null && body.has("elapsedSec") && !body.get("elapsedSec").isNull()
                ? body.get("elapsedSec").asInt() : null;
        return learning.submitPractice(JsonUtil.str(user, "id"), attemptId, answers, elapsed);
    }

    @GetMapping("/practice/attempts")
    public ObjectNode practiceAttempts(@RequestParam(required = false) String subject,
                                       @RequestParam(defaultValue = "30") int limit,
                                       @CurrentUser ObjectNode user) {
        return learning.listPracticeAttempts(JsonUtil.str(user, "id"), subject, limit);
    }

    @GetMapping("/practice/attempts/{attemptId}")
    public ObjectNode practiceAttemptDetail(@PathVariable String attemptId, @CurrentUser ObjectNode user) {
        return learning.attemptDetail(JsonUtil.str(user, "id"), attemptId);
    }

    @PostMapping("/ai/micro-lesson")
    public ObjectNode microLesson(@RequestBody ObjectNode body, @CurrentUser ObjectNode user) {
        ObjectNode paper = catalog.paperFull(JsonUtil.str(body, "paperId"));
        String qid = JsonUtil.str(body, "questionId");
        JsonNode question = null;
        for (JsonNode q : paper.path("questions")) {
            if (qid.equals(JsonUtil.str(q, "id"))) {
                question = q;
                break;
            }
        }
        if (question == null) throw ApiException.notFound("题目不存在");
        ObjectNode lesson = Grader.buildMicroLesson(question);
        if (question.has("videoId") && !question.get("videoId").isNull()) lesson.put("videoId", question.get("videoId").asText());
        else lesson.putNull("videoId");
        return lesson;
    }

    // ---------------------------------------------------------------- wrongs

    @GetMapping("/wrongs")
    public ObjectNode wrongs(@RequestParam(required = false) String subject,
                             @RequestParam(required = false) String q,
                             @RequestParam(required = false) String type,
                             @RequestParam(required = false) String difficulty,
                             @RequestParam(required = false) String mastered,
                             @RequestParam(required = false, defaultValue = "default") String sort,
                             @CurrentUser ObjectNode user) {
        return learning.listWrongs(JsonUtil.str(user, "id"), subject, q, type, difficulty, mastered, sort);
    }

    @GetMapping("/wrongs/{questionId}")
    public ObjectNode wrongDetail(@PathVariable String questionId, @CurrentUser ObjectNode user) {
        ObjectNode out = JsonUtil.obj();
        out.set("item", learning.getWrong(JsonUtil.str(user, "id"), questionId));
        return out;
    }

    @PostMapping("/wrongs/{questionId}/redo")
    public ObjectNode wrongRedo(@PathVariable String questionId, @RequestBody(required = false) ObjectNode body,
                                @CurrentUser ObjectNode user) {
        JsonNode answer = body == null ? null : body.get("answer");
        Integer elapsed = body != null && body.has("elapsedSec") && !body.get("elapsedSec").isNull()
                ? body.get("elapsedSec").asInt() : null;
        return learning.redoWrong(JsonUtil.str(user, "id"), questionId, answer, elapsed);
    }

    @PatchMapping("/wrongs/{questionId}")
    public ObjectNode wrongPatch(@PathVariable String questionId, @RequestBody(required = false) ObjectNode body,
                                 @CurrentUser ObjectNode user) {
        Boolean mastered = body != null && body.has("mastered") && !body.get("mastered").isNull()
                ? JsonUtil.boolOf(body, "mastered", false) : null;
        String note = body != null && body.has("note") && !body.get("note").isNull() ? JsonUtil.str(body, "note") : null;
        ObjectNode item = learning.patchWrong(JsonUtil.str(user, "id"), questionId, mastered, note);
        ObjectNode out = JsonUtil.obj();
        out.set("item", item);
        out.put("updated", true);
        return out;
    }

    @DeleteMapping("/wrongs/{questionId}")
    public ObjectNode wrongDelete(@PathVariable String questionId, @CurrentUser ObjectNode user) {
        learning.removeWrong(JsonUtil.str(user, "id"), questionId);
        ObjectNode out = JsonUtil.obj();
        out.put("deleted", true);
        out.put("questionId", questionId);
        return out;
    }

    // ---------------------------------------------------------------- notes

    @GetMapping("/notes")
    public ObjectNode notesList(@RequestParam(required = false) String subject,
                                @RequestParam(required = false) String q,
                                @RequestParam(required = false) String sourceType,
                                @CurrentUser ObjectNode user) {
        String uid = JsonUtil.str(user, "id");
        List<ObjectNode> items = learning.listNotes(uid, subject, q, sourceType);
        Map<String, ObjectNode> raw = store.hGetAllJson("u:" + uid + ":notes");
        Map<String, Integer> bySubject = new LinkedHashMap<>();
        for (ObjectNode n : raw.values()) {
            String subj = JsonUtil.str(n, "subject");
            if (subj.isEmpty()) subj = "其他";
            bySubject.merge(subj, 1, Integer::sum);
        }
        ObjectNode out = JsonUtil.obj();
        ArrayNode arr = out.putArray("items");
        for (ObjectNode n : items) arr.add(n);
        out.put("total", items.size());
        out.put("allTotal", raw.size());
        ObjectNode bs = out.putObject("bySubject");
        bySubject.forEach(bs::put);
        return out;
    }

    @PostMapping("/notes")
    public ObjectNode notesCreate(@RequestBody ObjectNode body, @CurrentUser ObjectNode user) {
        return learning.createNote(JsonUtil.str(user, "id"), body);
    }

    @GetMapping("/notes/{noteId}")
    public ObjectNode notesGet(@PathVariable String noteId, @CurrentUser ObjectNode user) {
        return learning.getNote(JsonUtil.str(user, "id"), noteId);
    }

    @PutMapping("/notes/{noteId}")
    public ObjectNode notesUpdate(@PathVariable String noteId, @RequestBody ObjectNode body, @CurrentUser ObjectNode user) {
        return learning.updateNote(JsonUtil.str(user, "id"), noteId, body);
    }

    @DeleteMapping("/notes/{noteId}")
    public ObjectNode notesDelete(@PathVariable String noteId, @CurrentUser ObjectNode user) {
        learning.deleteNote(JsonUtil.str(user, "id"), noteId);
        ObjectNode out = JsonUtil.obj();
        out.put("deleted", true);
        out.put("id", noteId);
        return out;
    }

    // ---------------------------------------------------------------- vocab

    @GetMapping("/vocab")
    public ObjectNode vocabList(@RequestParam(required = false) String status,
                                @RequestParam(required = false) String q,
                                @CurrentUser ObjectNode user) {
        return learning.listVocab(JsonUtil.str(user, "id"), status, q);
    }

    @PostMapping("/vocab")
    public ObjectNode vocabAdd(@RequestBody ObjectNode body, @CurrentUser ObjectNode user) {
        String uid = JsonUtil.str(user, "id");
        String word = JsonUtil.str(body, "word").trim();
        if (word.isEmpty()) throw ApiException.badRequest("单词不能为空");
        ObjectNode info = JsonUtil.obj();
        info.put("phonetic", JsonUtil.str(body, "phonetic"));
        info.put("pos", JsonUtil.str(body, "pos"));
        info.put("meaning", JsonUtil.str(body, "meaning"));
        info.put("example", JsonUtil.str(body, "example"));
        info.put("displayWord", word);
        if (JsonUtil.str(info, "meaning").isEmpty()) {
            try {
                ObjectNode g = catalog.glossary(word);
                if (JsonUtil.boolOf(g, "found", false)) {
                    for (String f : List.of("phonetic", "pos", "meaning", "example")) {
                        String val = JsonUtil.str(g, f);
                        if (!val.isEmpty()) info.put(f, val);
                    }
                }
            } catch (Exception ignored) {
                // ignore
            }
        }
        if (JsonUtil.str(info, "meaning").isEmpty()) {
            ObjectNode lookup = wordLookup(word);
            if (lookup != null) {
                ObjectNode fb = JsonUtil.objOf(lookup, "fallback");
                if (fb != null) {
                    for (String f : List.of("phonetic", "pos", "meaning", "example")) {
                        String val = JsonUtil.str(fb, f);
                        if (!val.isEmpty()) info.put(f, val);
                    }
                }
            }
        }
        ObjectNode source = body.has("source") && body.get("source").isObject()
                ? (ObjectNode) body.get("source").deepCopy() : null;
        if (source == null) {
            source = JsonUtil.obj();
            source.put("type", "manual");
            source.put("title", "手动添加");
        }
        ObjectNode item = learning.addOrUpdateVocab(uid, word, info, source);
        ObjectNode out = JsonUtil.obj();
        out.set("item", item);
        out.set("stats", learning.vocabStats(store.hGetAllJson("u:" + uid + ":vocab")));
        return out;
    }

    @PostMapping("/vocab/review")
    public ObjectNode vocabReview(@RequestBody ObjectNode body, @CurrentUser ObjectNode user) {
        String word = JsonUtil.str(body, "word");
        boolean known = JsonUtil.boolOf(body, "known", false);
        return learning.reviewVocab(JsonUtil.str(user, "id"), word, known);
    }

    @PatchMapping("/vocab/{word}")
    public ObjectNode vocabPatch(@PathVariable String word, @RequestBody ObjectNode body, @CurrentUser ObjectNode user) {
        return learning.patchVocab(JsonUtil.str(user, "id"), word, body);
    }

    @DeleteMapping("/vocab/{word}")
    public ObjectNode vocabDelete(@PathVariable String word, @CurrentUser ObjectNode user) {
        return learning.deleteVocab(JsonUtil.str(user, "id"), word);
    }

    // ---------------------------------------------------------------- dashboard / plan

    @GetMapping("/dashboard")
    public ObjectNode dashboard(@CurrentUser ObjectNode user) {
        return learning.getDashboard(JsonUtil.str(user, "id"), user);
    }

    @PostMapping("/dashboard/plan/toggle")
    public ObjectNode planToggle(@RequestBody ObjectNode body, @CurrentUser ObjectNode user) {
        return learning.togglePlanTask(JsonUtil.str(user, "id"), JsonUtil.str(body, "taskId"));
    }

    // ---------------------------------------------------------------- AI word lookup

    @PostMapping("/ai/word")
    public ObjectNode aiWord(@RequestBody ObjectNode body, @CurrentUser ObjectNode user, HttpServletRequest request) {
        rateLimiter.check(request, "ai_word", 120);
        String uid = JsonUtil.str(user, "id");
        String rawWord = JsonUtil.str(body, "word").trim();
        if (rawWord.isEmpty()) throw ApiException.badRequest("单词不能为空");
        if (rawWord.length() > 64) throw ApiException.badRequest("单词长度不能超过 64");
        String low = rawWord.toLowerCase();
        ObjectNode info = JsonUtil.obj();
        ObjectNode source = JsonUtil.obj();
        source.put("type", "ai");
        source.put("title", "AI 查词");
        String contextMeaning = "";

        String paperId = JsonUtil.str(body, "paperId");
        String passageId = JsonUtil.str(body, "passageId");
        if (!paperId.isEmpty()) {
            try {
                ObjectNode paper = catalog.paperFull(paperId);
                outer:
                for (JsonNode passage : paper.path("passages")) {
                    if (!passageId.isEmpty() && !passageId.equals(JsonUtil.str(passage, "id"))) continue;
                    JsonNode vocab = passage.path("vocab");
                    if (!vocab.isObject()) continue;
                    var fields = vocab.fields();
                    while (fields.hasNext()) {
                        var entry = fields.next();
                        if (entry.getKey().equalsIgnoreCase(low)) {
                            info = ((ObjectNode) entry.getValue()).deepCopy();
                            contextMeaning = JsonUtil.str(info, "meaning");
                            source = JsonUtil.obj();
                            source.put("type", "paper");
                            source.put("id", JsonUtil.str(paper, "id"));
                            source.put("title", JsonUtil.str(paper, "title"));
                            source.put("passageId", JsonUtil.str(passage, "id"));
                            break outer;
                        }
                    }
                }
            } catch (ApiException ignored) {
                // ignore
            }
        }
        if (info.size() == 0) {
            try {
                ObjectNode g = catalog.glossary(low);
                if (JsonUtil.boolOf(g, "found", false)) {
                    info = JsonUtil.obj();
                    for (String f : List.of("phonetic", "pos", "meaning", "example")) info.put(f, JsonUtil.str(g, f));
                    contextMeaning = JsonUtil.str(info, "meaning");
                    source = JsonUtil.obj();
                    source.put("type", "paper");
                    source.put("id", JsonUtil.str(g, "sourcePaperId"));
                    source.put("title", JsonUtil.str(g, "sourcePaperTitle"));
                    source.putNull("passageId");
                }
            } catch (ApiException ignored) {
                // ignore
            }
        }

        ObjectNode lookup = wordLookup(rawWord);
        ObjectNode common = lookup == null ? null : JsonUtil.objOf(lookup, "common");
        if (common == null) {
            common = JsonUtil.obj();
            common.put("found", false);
            common.put("raw", "");
            common.putArray("senses");
            common.put("phonetic", "");
        }
        ArrayNode senses = common.path("senses").isArray() ? (ArrayNode) common.path("senses") : JsonUtil.arr();
        String commonRaw = JsonUtil.str(common, "raw");
        if (JsonUtil.boolOf(common, "found", false)) {
            if (info.size() == 0) {
                ObjectNode first;
                if (senses.size() > 0 && senses.get(0).isObject()) first = (ObjectNode) senses.get(0);
                else {
                    first = JsonUtil.obj();
                    first.put("pos", "");
                    first.put("text", commonRaw);
                }
                info = JsonUtil.obj();
                info.put("phonetic", JsonUtil.str(common, "phonetic"));
                info.put("pos", JsonUtil.str(first, "pos"));
                info.put("meaning", JsonUtil.str(first, "text"));
                info.put("example", "");
                info.put("fallback", false);
                source = JsonUtil.obj();
                source.put("type", "dictionary");
                source.put("title", "常用词典");
            } else if (JsonUtil.str(info, "phonetic").isEmpty()) {
                info.put("phonetic", JsonUtil.str(common, "phonetic"));
            }
        }
        boolean found = info.size() > 0 || JsonUtil.boolOf(common, "found", false);
        if (info.size() == 0) {
            ObjectNode fb = lookup == null ? null : JsonUtil.objOf(lookup, "fallback");
            info = JsonUtil.obj();
            if (fb != null) {
                for (String f : List.of("phonetic", "pos", "meaning", "example")) info.put(f, JsonUtil.str(fb, f));
                found = JsonUtil.boolOf(fb, "found", false);
            } else {
                for (String f : List.of("phonetic", "pos", "meaning", "example")) info.put(f, "");
                found = false;
            }
            info.put("fallback", true);
        }
        String meaningMain = !contextMeaning.isEmpty() ? contextMeaning : JsonUtil.str(info, "meaning");
        if (meaningMain.isEmpty() && senses.size() > 0) meaningMain = JsonUtil.str(senses.get(0), "text");
        String key = "u:" + uid + ":vocab";
        ObjectNode existing = store.hGetJson(key, low);
        boolean recorded = false;
        boolean record = !body.has("record") || JsonUtil.boolOf(body, "record", true);
        if (record && !STOPWORDS.contains(low) && (found || isAsciiAlpha(low))) {
            boolean before = existing != null;
            ObjectNode mergedInfo = info.deepCopy();
            mergedInfo.put("displayWord", rawWord);
            mergedInfo.put("meaning", meaningMain);
            mergedInfo.put("common", commonRaw);
            mergedInfo.set("commonMeanings", senses.deepCopy());
            mergedInfo.put("contextMeaning", contextMeaning);
            ObjectNode src = (found || low.length() > 2) ? source : null;
            existing = learning.addOrUpdateVocab(uid, low, mergedInfo, src);
            recorded = !before;
        }
        ObjectNode out = JsonUtil.obj();
        out.put("word", low);
        out.put("displayWord", rawWord);
        out.put("phonetic", JsonUtil.str(info, "phonetic"));
        out.put("pos", JsonUtil.str(info, "pos"));
        out.put("meaning", meaningMain);
        out.put("contextMeaning", contextMeaning);
        out.put("common", commonRaw);
        out.set("commonMeanings", senses.deepCopy());
        out.put("example", JsonUtil.str(info, "example"));
        out.put("found", found);
        out.put("fallback", JsonUtil.boolOf(info, "fallback", false));
        out.set("source", source);
        out.put("recorded", recorded);
        out.put("inVocab", existing != null);
        if (existing != null) out.set("vocabItem", existing.deepCopy());
        else out.putNull("vocabItem");
        out.set("vocabStats", learning.vocabStats(store.hGetAllJson(key)));
        return out;
    }

    private ObjectNode wordLookup(String word) {
        try {
            return aiClient.getJson("/internal/ai/word-lookup", "word", word);
        } catch (Exception e) {
            return null;
        }
    }

    private static boolean isAsciiAlpha(String s) {
        if (s == null || s.isEmpty()) return false;
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z'))) return false;
        }
        return true;
    }
}
