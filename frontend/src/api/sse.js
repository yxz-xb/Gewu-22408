// SSE 事件块解析（纯函数，无浏览器依赖，便于单元测试与复用）
// 服务端事件：meta（元信息/来源）、delta（文本增量）、reset（丢弃已收到的残缺增量）、done（完整结果）

export function parseSseBlock(rawBlock) {
  let event = 'message'
  const dataLines = []
  for (const line of rawBlock.split('\n')) {
    if (line.startsWith('event:')) event = line.slice(6).trim()
    else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim())
  }
  if (!dataLines.length) return null
  let data
  try {
    data = JSON.parse(dataLines.join('\n'))
  } catch {
    return null
  }
  return { event, data }
}

export function createSseReader(handlers = {}) {
  let buffer = ''
  let finished = false

  const dispatch = (rawBlock) => {
    if (!rawBlock || !rawBlock.trim()) return
    const parsed = parseSseBlock(rawBlock)
    if (!parsed) return
    const { event, data } = parsed
    if (event === 'meta') handlers.onMeta?.(data)
    else if (event === 'delta') handlers.onDelta?.(String(data.text ?? ''))
    else if (event === 'reset') handlers.onReset?.(data)
    else if (event === 'done') {
      finished = true
      handlers.onDone?.(data)
    }
  }

  return {
    push(chunk) {
      buffer += String(chunk ?? '').replace(/\r\n/g, '\n')
      let idx = buffer.indexOf('\n\n')
      while (idx >= 0) {
        dispatch(buffer.slice(0, idx))
        buffer = buffer.slice(idx + 2)
        idx = buffer.indexOf('\n\n')
      }
    },
    flush() {
      if (buffer.trim()) dispatch(buffer)
      buffer = ''
      return finished
    },
    get finished() {
      return finished
    },
  }
}
