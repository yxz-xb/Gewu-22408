# -*- coding: utf-8 -*-
import json
import urllib.request

base = "http://127.0.0.1:8000"


def req(method, path, data=None, token=None):
    h = {"Content-Type": "application/json"}
    if token:
        h["Authorization"] = "Bearer " + token
    body = json.dumps(data).encode() if data is not None else None
    r = urllib.request.Request(base + path, data=body, headers=h, method=method)
    return json.load(urllib.request.urlopen(r, timeout=60))


auth = req("POST", "/api/auth/demo", {})
tok = auth["token"]
print("login", auth["user"]["name"], tok[:10])

v = req("GET", "/api/videos", token=tok)
print("videos", v["total"], "courses", len(v["courses"]), "stats", v["stats"])
item0 = v["items"][0]
print("video0", item0["id"], item0.get("lectureLabel"), item0.get("courseTitle"), item0.get("coursePageCount"))
v1 = req("GET", "/api/videos/v-ds-02", token=tok)
print("detail", v1["lectureLabel"], "pages", len(v1["biliCourse"]["pages"]), "scenes", len(v1["scenes"]), "quiz", len(v1["quiz"]))
print("active part", v1["biliCourse"]["pages"][v1["biliStart"]]["page"], v1["biliCourse"]["pages"][v1["biliStart"]]["part"])
print("quiz stripped", "answer" not in v1["quiz"][0], "explanation" not in v1["quiz"][0])

vd = json.load(open("backend-java/src/main/resources/data/videos.json", encoding="utf-8"))
ans = {x["id"]: x["answer"] for x in next(z for z in vd["videos"] if z["id"] == "v-ds-02")["quiz"]}
res = req("POST", "/api/videos/v-ds-02/quiz", {"answers": ans}, token=tok)
print("quiz submit", res["score"], res["correctCount"], res["totalCount"], list(res["results"][0].keys()), list(res["results"][0]["explanation"].keys()))

pa = req("GET", "/api/papers?year=2025", token=tok)
print("papers 2025", pa["total"], [(x["id"], x["totalScore"], x["questionCount"]) for x in pa["items"]])
print("facets years", len(pa["facets"]["years"]), [y["year"] for y in pa["facets"]["years"]][:4])
pd = req("GET", "/api/papers/paper-english-2025", token=tok)
print("english public", len(pd["questions"]), len(pd["passages"]), "answer stripped", "answer" not in pd["questions"][0])

pdata = json.load(open("backend-java/src/main/resources/data/papers.json", encoding="utf-8"))
for pid, qfilter in [("paper-politics-2025", lambda q: q["type"] == "single"),
                     ("paper-math-2025", lambda q: q["type"] == "fill"),
                     ("paper-english-2025", lambda q: q["type"] == "single" and q.get("passageId", "").startswith("eng-2025-text")),
                     ("paper-408-2025", lambda q: q["type"] == "essay")]:
    pp = next(x for x in pdata["papers"] if x["id"] == pid)
    q = next(x for x in pp["questions"] if qfilter(x))
    at = req("POST", "/api/practice/start", {"paperId": pp["id"], "mode": "single", "questionId": q["id"]}, token=tok)
    sub = req("POST", "/api/practice/%s/submit" % at["attemptId"], {"answers": {q["id"]: q["answer"]}, "elapsedSec": 30}, token=tok)
    it = sub["result"]["items"][0]
    print("single", pid, q["id"], q["type"], "ok", it["isCorrect"], "award", it["scoreAwarded"], "video", it.get("videoId"), "exp", sorted(it["explanation"].keys()))

s = req("GET", "/api/schools?sort=score_desc&keyword=", token=tok)
x = s["items"][0]
print("schools", s["total"], "first", x["name"], x["program"], [(h["year"], h["score"]) for h in x["history"]], "avg", x["avgScore3y"])
sd = req("GET", "/api/schools/" + x["id"], token=tok)
print("school detail trend", sd.get("trend"), "note has avg", "平均复试线" in sd.get("dataNote", ""))

# theme/dashboard taxonomy quick
tax = req("GET", "/api/taxonomy", token=tok)
print("taxonomy keys", list(tax.keys()))
