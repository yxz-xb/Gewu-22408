/** 首屏性能指标采集：LCP / FCP / CLS / INP / TTFB，通过 sendBeacon/fetch 上报到后端。 */

type MetricName = 'LCP' | 'FCP' | 'CLS' | 'INP' | 'TTFB'

interface MetricsState {
  lcp: number
  cls: number
  inp: number
  reported: Set<string>
}

const state: MetricsState = { lcp: 0, cls: 0, inp: 0, reported: new Set() }

function report(name: MetricName, value: number, key = ''): void {
  if (!Number.isFinite(value) || value <= 0) return
  const dedupe = `${name}:${key}`
  if (key && state.reported.has(dedupe)) return
  if (key) state.reported.add(dedupe)
  const body = JSON.stringify({ name, value: Math.round(value * 1000) / 1000, path: location.pathname })
  try {
    if (navigator.sendBeacon) {
      const blob = new Blob([body], { type: 'application/json' })
      if (navigator.sendBeacon('/api/metrics/web-vitals', blob)) return
    }
  } catch {
    /* fall through */
  }
  fetch('/api/metrics/web-vitals', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body,
    keepalive: true,
  }).catch(() => {})
}

function flushFinal(): void {
  if (state.lcp > 0) report('LCP', state.lcp, 'final')
  if (state.cls > 0) report('CLS', state.cls, 'final')
  if (state.inp > 0) report('INP', state.inp, 'final')
}

export function initWebVitals(): void {
  if (typeof window === 'undefined' || typeof PerformanceObserver === 'undefined') return

  // TTFB：来自导航计时
  try {
    const nav = performance.getEntriesByType('navigation')[0] as PerformanceNavigationTiming | undefined
    if (nav?.responseStart) report('TTFB', nav.responseStart, 'nav')
  } catch {
    /* ignore */
  }

  // FCP：首次内容绘制
  try {
    const po = new PerformanceObserver((list) => {
      for (const entry of list.getEntries()) {
        if (entry.name === 'first-contentful-paint') report('FCP', entry.startTime, 'fcp')
      }
    })
    po.observe({ type: 'paint', buffered: true })
  } catch {
    /* ignore */
  }

  // LCP：最大内容绘制（持续更新，取最后一次）
  try {
    const po = new PerformanceObserver((list) => {
      const entries = list.getEntries()
      const last = entries[entries.length - 1] as PerformanceEntry | undefined
      if (last) state.lcp = last.startTime
    })
    po.observe({ type: 'largest-contentful-paint', buffered: true })
  } catch {
    /* ignore */
  }

  // CLS：累计布局偏移（排除用户输入导致的偏移）
  try {
    const po = new PerformanceObserver((list) => {
      for (const entry of list.getEntries() as any[]) {
        if (!entry.hadRecentInput) state.cls += Number(entry.value) || 0
      }
    })
    po.observe({ type: 'layout-shift', buffered: true })
  } catch {
    /* ignore */
  }

  // INP：交互延迟近似值（取最长交互耗时）
  try {
    const po = new PerformanceObserver((list) => {
      for (const entry of list.getEntries() as any[]) {
        if (entry.interactionId && entry.duration > state.inp) state.inp = entry.duration
      }
    })
    po.observe({ type: 'event', buffered: true, durationThreshold: 40 } as PerformanceObserverInit)
  } catch {
    /* ignore */
  }

  let flushed = false
  const flushOnce = () => {
    if (flushed) return
    flushed = true
    flushFinal()
  }
  // 首屏稳定后上报一次，页面隐藏/离开时再补报最终值
  setTimeout(flushOnce, 8000)
  window.addEventListener('pagehide', flushOnce, { once: true })
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden') flushOnce()
  })
}
