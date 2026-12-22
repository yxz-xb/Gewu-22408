<script setup lang="ts">
import { computed } from 'vue'
import {
  Users,
  Database,
  RefreshCw,
  Cpu,
  Activity,
  Gauge,
  FileText,
  Server,
  CheckCircle2,
  AlertTriangle,
  Play,
  RotateCw,
} from 'lucide-vue-next'
import type { AdminOverview } from '@/types'

const props = defineProps<{ overview: AdminOverview | null; busy?: boolean }>()
const emit = defineEmits<{
  (e: 'refresh'): void
  (e: 'rebuild-rag'): void
  (e: 'eval-rag'): void
  (e: 'flush-sync'): void
}>()

const sync = computed(() => props.overview?.data?.sync)
const mysql = computed(() => props.overview?.mysql)
const rag = computed(() => props.overview?.rag)
const ai = computed(() => props.overview?.ai)
const ragEmbedding = computed(() => props.overview?.rag?.embedding)
const routes = computed(() => props.overview?.metrics?.routes || [])
const counters = computed(() => props.overview?.metrics?.counters || {})
const vitals = computed(() => props.overview?.webVitals || [])
const overrides = computed(() => props.overview?.content || { overrides: 0, byKind: {} })
const ragRate = computed(() => {
  const q = counters.value.rag_queries_total || 0
  return q ? Math.round(((counters.value.rag_hits_total || 0) / q) * 100) : 0
})
const ragAvgMs = computed(() => {
  const q = counters.value.rag_queries_total || 0
  return q ? Math.round((counters.value.rag_latency_ms_total || 0) / q) : 0
})

const ACTION_LABELS: Record<string, string> = {
  'content.update': '更新内容',
  'content.delete': '下线内容',
  'content.reset': '重置覆盖',
  'user.role.update': '调整角色',
  'rag.rebuild': '重建索引',
  'rag.eval': 'RAG 评测',
  'sync.flush': '手动同步',
}
</script>

<template>
  <div class="admin-overview">
    <div class="ov-grid">
      <div class="ov-card">
        <span class="ov-ico primary"><Users :size="18" /></span>
        <div>
          <small>注册用户</small>
          <b>{{ overview?.users?.total ?? '—' }}</b>
          <em>管理员 {{ overview?.users?.admins ?? 0 }} 人</em>
        </div>
      </div>
      <div class="ov-card">
        <span class="ov-ico green"><Database :size="18" /></span>
        <div>
          <small>MySQL 状态</small>
          <b>{{ mysql?.connected ? '已连接' : '降级中' }}</b>
          <em>{{ mysql?.database || '未配置' }} · 笔记 {{ overview?.data?.mysql?.notes ?? 0 }} 条</em>
        </div>
      </div>
      <div class="ov-card">
        <span class="ov-ico gold"><RefreshCw :size="18" /></span>
        <div>
          <small>补偿队列</small>
          <b>{{ sync?.pending ?? 0 }} 待同步</b>
          <em>死信 {{ sync?.dead ?? 0 }} · 累计重放 {{ sync?.flushedTotal ?? 0 }}</em>
        </div>
      </div>
      <div class="ov-card">
        <span class="ov-ico blue"><Cpu :size="18" /></span>
        <div>
          <small>RAG 向量索引</small>
          <b>{{ rag?.docs ?? 0 }} 文档</b>
          <em>命中率 {{ ragRate }}% · 平均 {{ ragAvgMs }}ms</em>
        </div>
      </div>
    </div>

    <div class="ov-actions">
      <button class="btn btn-soft btn-sm" :disabled="busy" @click="emit('refresh')">
        <RotateCw :size="14" :class="{ spin: busy }" /> 刷新数据
      </button>
      <button class="btn btn-soft btn-sm" :disabled="busy" @click="emit('rebuild-rag')">
        <Play :size="14" /> 重建 RAG 索引
      </button>
      <button class="btn btn-soft btn-sm" :disabled="busy" @click="emit('eval-rag')">
        <Gauge :size="14" /> 运行 RAG 评测
      </button>
      <button class="btn btn-soft btn-sm" :disabled="busy" @click="emit('flush-sync')">
        <RefreshCw :size="14" /> 立即补偿同步
      </button>
      <span class="ov-sync-tip">
        <CheckCircle2 v-if="mysql?.connected && !sync?.pending" :size="13" />
        <AlertTriangle v-else :size="13" />
        {{
          mysql?.connected
            ? sync?.pending
              ? '存在待同步操作，后台任务每 10 秒重放一次'
              : '数据一致：Redis 与 MySQL 已同步'
            : 'MySQL 不可用，写操作已进入 Redis 补偿队列'
        }}
      </span>
    </div>

    <div class="ov-cols">
      <section class="ov-panel">
        <header>
          <Gauge :size="15" />
          <h3>首屏 Web Vitals（近 500 次采样）</h3>
        </header>
        <div v-if="!vitals.length" class="ov-empty">
          暂无前端上报数据，访问站点后会自动采集 LCP / CLS / INP / FCP / TTFB。
        </div>
        <table v-else class="ov-table">
          <thead>
            <tr>
              <th>指标</th>
              <th>采样</th>
              <th>P50</th>
              <th>P75</th>
              <th>P95</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="v in vitals" :key="v.name">
              <td>
                <span class="tag">{{ v.name }}</span>
              </td>
              <td>{{ v.count }}</td>
              <td>{{ v.p50 }}<small v-if="v.name === 'CLS'"> </small><small v-else>ms</small></td>
              <td>{{ v.p75 }}<small v-if="v.name !== 'CLS'">ms</small></td>
              <td>{{ v.p95 }}<small v-if="v.name !== 'CLS'">ms</small></td>
            </tr>
          </tbody>
        </table>
      </section>

      <section class="ov-panel">
        <header>
          <Activity :size="15" />
          <h3>热点接口延迟（进程内统计）</h3>
        </header>
        <div v-if="!routes.length" class="ov-empty">暂无请求数据。</div>
        <table v-else class="ov-table">
          <thead>
            <tr>
              <th>路由</th>
              <th>请求数</th>
              <th>P50</th>
              <th>P95</th>
              <th>错误</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in routes" :key="r.route">
              <td class="route-cell" :title="r.route">{{ r.route }}</td>
              <td>{{ r.count }}</td>
              <td>{{ r.p50 }}ms</td>
              <td>{{ r.p95 }}ms</td>
              <td>{{ r.errors }}</td>
            </tr>
          </tbody>
        </table>
      </section>
    </div>

    <div class="ov-cols">
      <section class="ov-panel">
        <header>
          <Server :size="15" />
          <h3>数据分布</h3>
        </header>
        <div class="kv-grid">
          <div>
            <small>MySQL 用户</small><b>{{ overview?.data?.mysql?.users ?? 0 }}</b>
          </div>
          <div>
            <small>MySQL 错题</small><b>{{ overview?.data?.mysql?.wrong_questions ?? 0 }}</b>
          </div>
          <div>
            <small>MySQL 笔记</small><b>{{ overview?.data?.mysql?.notes ?? 0 }}</b>
          </div>
          <div>
            <small>MySQL 生词</small><b>{{ overview?.data?.mysql?.vocab ?? 0 }}</b>
          </div>
          <div>
            <small>MySQL 做题记录</small><b>{{ overview?.data?.mysql?.attempts ?? 0 }}</b>
          </div>
          <div>
            <small>内容覆盖（院校/题/视频）</small
            ><b
              >{{ overrides.overrides }}
              <em
                >{{ overrides.byKind.school || 0 }}/{{ overrides.byKind.question || 0 }}/{{
                  overrides.byKind.video || 0
                }}</em
              ></b
            >
          </div>
        </div>
      </section>

      <section class="ov-panel">
        <header>
          <FileText :size="15" />
          <h3>最近管理操作</h3>
        </header>
        <div v-if="!overview?.recentAudit?.length" class="ov-empty">暂无审计记录。</div>
        <ul v-else class="audit-list">
          <li v-for="(a, i) in overview.recentAudit" :key="a.id || i">
            <span class="audit-dot" />
            <div>
              <b>{{ a.actorName || '管理员' }} · {{ ACTION_LABELS[a.action] || a.action }}</b>
              <small>{{ a.targetKind }} / {{ a.targetId }} · {{ a.createdAt?.replace('T', ' ').slice(0, 19) }}</small>
            </div>
          </li>
        </ul>
      </section>
    </div>

    <section class="ov-panel ov-ai">
      <header>
        <Cpu :size="15" />
        <h3>AI 调用观测（LLM 路由 / 延迟 / Token / 降级）</h3>
        <span class="ov-ai-tag">Prompt {{ ai?.promptVersion || '—' }}</span>
      </header>
      <div v-if="!ai?.calls" class="ov-empty">暂无 LLM 调用记录，用户发起 AI 问答后会自动统计。</div>
      <template v-else>
        <div class="kv-grid">
          <div>
            <small>调用次数</small><b>{{ ai.calls }}</b>
          </div>
          <div>
            <small>成功率</small><b>{{ Math.round((ai.successRate || 0) * 100) }}%</b>
          </div>
          <div>
            <small>降级 / 失败</small><b>{{ ai.fallbacks }} / {{ ai.failed }}</b>
          </div>
          <div>
            <small>平均延迟</small><b>{{ ai.avgLatencyMs }}ms</b>
          </div>
          <div>
            <small>Token 总量</small><b>{{ ai.tokens?.total ?? 0 }}</b>
          </div>
          <div>
            <small>向量检索</small>
            <b>{{ ragEmbedding?.provider || '—' }} · {{ ragEmbedding?.dim || rag?.dim || 0 }} 维</b>
          </div>
        </div>
        <table class="ov-table ai-recent">
          <thead>
            <tr>
              <th>时间</th>
              <th>模式</th>
              <th>供应商</th>
              <th>延迟</th>
              <th>Token</th>
              <th>状态</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(c, i) in ai.recent" :key="i">
              <td>{{ c.ts?.replace('T', ' ').slice(11, 19) }}</td>
              <td>
                <span class="tag">{{ c.mode }}</span>
              </td>
              <td class="route-cell" :title="c.provider">{{ c.provider }}</td>
              <td>{{ c.latencyMs }}ms</td>
              <td>{{ c.totalTokens }}<small v-if="c.estimated" title="按字符估算"> 估</small></td>
              <td>
                <span v-if="c.ok && !c.fallback" class="ai-ok">成功</span>
                <span v-else-if="c.fallback" class="ai-fallback">降级</span>
                <span v-else class="ai-fail" :title="c.error">{{ c.error ? '失败' : '异常' }}</span>
              </td>
            </tr>
          </tbody>
        </table>
      </template>
    </section>
  </div>
</template>

<style scoped>
.ov-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}
.ov-card {
  display: flex;
  gap: 11px;
  align-items: flex-start;
  padding: 14px;
  border: 1px solid var(--line);
  border-radius: 16px;
  background: var(--surface);
}
.ov-ico {
  width: 36px;
  height: 36px;
  border-radius: 11px;
  display: grid;
  place-items: center;
  flex: none;
}
.ov-ico.primary {
  background: var(--primary-soft);
  color: var(--primary-dark);
}
.ov-ico.green {
  background: var(--green-soft);
  color: var(--green);
}
.ov-ico.gold {
  background: var(--gold-soft);
  color: #8a611d;
}
.ov-ico.blue {
  background: var(--blue-soft);
  color: var(--blue);
}
.ov-card small {
  display: block;
  font-size: 11px;
  color: var(--muted);
}
.ov-card b {
  display: block;
  font-family: var(--font-latin);
  font-size: 19px;
  color: var(--ink);
  line-height: 1.35;
}
.ov-card em {
  display: block;
  font-style: normal;
  font-size: 10.5px;
  color: var(--ink-3);
  margin-top: 2px;
}
.ov-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin: 14px 0;
}
.ov-sync-tip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-left: auto;
  font-size: 11.5px;
  color: var(--ink-3);
}
.ov-cols {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  margin-top: 12px;
}
.ov-panel {
  border: 1px solid var(--line);
  border-radius: 16px;
  background: var(--surface);
  padding: 14px;
  min-width: 0;
}
.ov-panel header {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 10px;
  color: var(--ink-2);
}
.ov-ai {
  margin-top: 12px;
}
.ov-ai-tag {
  margin-left: auto;
  font-size: 10.5px;
  color: var(--muted);
  font-family: var(--font-latin);
}
.ai-recent {
  margin-top: 12px;
}
.ai-ok {
  color: var(--green);
  font-weight: 600;
}
.ai-fallback {
  color: #8a611d;
  font-weight: 600;
}
.ai-fail {
  color: var(--danger, #c0392b);
  font-weight: 600;
}
.ov-panel h3 {
  font-size: 13px;
  font-weight: 700;
  color: var(--ink);
}
.ov-empty {
  font-size: 12px;
  color: var(--muted);
  padding: 14px 4px;
}
.ov-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
}
.ov-table th {
  text-align: left;
  font-size: 10.5px;
  font-weight: 600;
  color: var(--muted);
  padding: 4px 6px;
  border-bottom: 1px solid var(--line);
}
.ov-table td {
  padding: 7px 6px;
  border-bottom: 1px dashed var(--line);
  color: var(--ink-2);
  font-family: var(--font-latin);
}
.ov-table td small {
  font-size: 9.5px;
  color: var(--muted);
  margin-left: 2px;
}
.route-cell {
  max-width: 190px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-family: var(--font-sans) !important;
}
.kv-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
}
.kv-grid > div {
  padding: 9px 10px;
  border-radius: 11px;
  background: var(--surface-2);
  border: 1px solid var(--line);
}
.kv-grid small {
  display: block;
  font-size: 10.5px;
  color: var(--muted);
}
.kv-grid b {
  font-family: var(--font-latin);
  font-size: 17px;
  color: var(--ink);
}
.kv-grid b em {
  font-style: normal;
  font-size: 10px;
  color: var(--muted);
  font-weight: 500;
}
.audit-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 190px;
  overflow-y: auto;
}
.audit-list li {
  display: flex;
  gap: 8px;
  align-items: flex-start;
}
.audit-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--primary);
  margin-top: 6px;
  flex: none;
}
.audit-list b {
  display: block;
  font-size: 12px;
  color: var(--ink-2);
  font-weight: 600;
}
.audit-list small {
  display: block;
  font-size: 10.5px;
  color: var(--muted);
  word-break: break-all;
}
@media (max-width: 1080px) {
  .ov-grid {
    grid-template-columns: repeat(2, 1fr);
  }
  .ov-cols {
    grid-template-columns: 1fr;
  }
}
@media (max-width: 640px) {
  .ov-grid {
    grid-template-columns: 1fr;
  }
  .kv-grid {
    grid-template-columns: repeat(2, 1fr);
  }
  .ov-sync-tip {
    margin-left: 0;
  }
}
</style>
