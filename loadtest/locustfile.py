# -*- coding: utf-8 -*-
"""Locust 压测脚本（k6 的替代方案）。

用法：
    locust -f loadtest/locustfile.py --host http://127.0.0.1:8000
    # 无头模式示例：
    locust -f loadtest/locustfile.py --host http://127.0.0.1:8000 --headless -u 50 -r 5 -t 60s
"""
from locust import HttpUser, between, task


class LearningPlatformUser(HttpUser):
    wait_time = between(0.2, 0.6)

    def on_start(self):
        student_id = self.environment.parsed_options.student_id if hasattr(self.environment, "parsed_options") else "202422408"
        password = self.environment.parsed_options.password if hasattr(self.environment, "parsed_options") else "22408"
        resp = self.client.post("/api/auth/login", json={"studentId": student_id, "password": password}, name="auth_login")
        self.token = resp.json().get("token", "")
        self.headers = {"Authorization": f"Bearer {self.token}"}

    @task(3)
    def schools(self):
        self.client.get("/api/schools?sort=default", headers=self.headers, name="schools")

    @task(2)
    def dashboard(self):
        self.client.get("/api/dashboard", headers=self.headers, name="dashboard")

    @task(2)
    def papers(self):
        self.client.get("/api/papers", headers=self.headers, name="papers")

    @task(2)
    def paper_detail(self):
        self.client.get("/api/papers/paper-408-2026", headers=self.headers, name="paper_detail")

    @task(2)
    def wrongs(self):
        self.client.get("/api/wrongs", headers=self.headers, name="wrongs")

    @task(1)
    def notes(self):
        self.client.get("/api/notes", headers=self.headers, name="notes")

    @task(1)
    def videos(self):
        self.client.get("/api/videos", headers=self.headers, name="videos")

    @task(1)
    def school_detail(self):
        self.client.get("/api/schools/sch-001", headers=self.headers, name="school_detail")
