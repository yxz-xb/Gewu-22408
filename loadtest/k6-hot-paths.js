// k6 热点接口压测脚本
// 用法：
//   k6 run -e BASE_URL=http://127.0.0.1:8000 -e STUDENT_ID=202422408 -e PASSWORD=22408 loadtest/k6-hot-paths.js
// 覆盖登录、学习总览、院校库、试卷列表/详情、错题本、笔记、视频列表等读多写少的热点接口。
import http from 'k6/http'
import { check, sleep } from 'k6'
import { Rate, Trend } from 'k6/metrics'

const BASE = __ENV.BASE_URL || 'http://127.0.0.1:8000'
const STUDENT_ID = __ENV.STUDENT_ID || '202422408'
const PASSWORD = __ENV.PASSWORD || '22408'

const errorRate = new Rate('business_errors')
const dashboardLatency = new Trend('dashboard_latency_ms', true)
const schoolsLatency = new Trend('schools_latency_ms', true)
const papersLatency = new Trend('papers_latency_ms', true)

export const options = {
  scenarios: {
    hot_paths: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
        { duration: '10s', target: 20 },
        { duration: '30s', target: 20 },
        { duration: '10s', target: 50 },
        { duration: '20s', target: 50 },
        { duration: '10s', target: 0 },
      ],
      gracefulRampDown: '5s',
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<500', 'p(99)<1000'],
    business_errors: ['rate<0.01'],
    checks: ['rate>0.99'],
  },
}

export function setup() {
  const resp = http.post(
    `${BASE}/api/auth/login`,
    JSON.stringify({ studentId: STUDENT_ID, password: PASSWORD }),
    { headers: { 'Content-Type': 'application/json' }, tags: { name: 'auth_login' } }
  )
  check(resp, { 'login ok': (r) => r.status === 200 && Boolean(r.json('token')) })
  return { token: resp.json('token') }
}

const ENDPOINTS = [
  { path: '/api/health', weight: 1, tag: 'health' },
  { path: '/api/dashboard', weight: 2, tag: 'dashboard' },
  { path: '/api/schools?sort=default', weight: 3, tag: 'schools' },
  { path: '/api/schools/sch-001', weight: 1, tag: 'school_detail' },
  { path: '/api/papers', weight: 2, tag: 'papers' },
  { path: '/api/papers/paper-408-2026', weight: 2, tag: 'paper_detail' },
  { path: '/api/wrongs', weight: 2, tag: 'wrongs' },
  { path: '/api/notes', weight: 1, tag: 'notes' },
  { path: '/api/videos', weight: 1, tag: 'videos' },
  { path: '/api/auth/me', weight: 1, tag: 'me' },
]

function pickEndpoint() {
  const total = ENDPOINTS.reduce((s, e) => s + e.weight, 0)
  let r = Math.random() * total
  for (const e of ENDPOINTS) {
    r -= e.weight
    if (r <= 0) return e
  }
  return ENDPOINTS[0]
}

export default function (data) {
  const endpoint = pickEndpoint()
  const headers = { Authorization: `Bearer ${data.token}` }
  const res = http.get(`${BASE}${endpoint.path}`, { headers, tags: { name: endpoint.tag } })

  if (endpoint.tag === 'dashboard') dashboardLatency.add(res.timings.duration)
  if (endpoint.tag === 'schools') schoolsLatency.add(res.timings.duration)
  if (endpoint.tag === 'papers') papersLatency.add(res.timings.duration)

  const ok = check(res, {
    'status is 200': (r) => r.status === 200,
    'body is json': (r) => (r.headers['Content-Type'] || '').includes('application/json'),
  })
  errorRate.add(!ok)
  sleep(0.2)
}
