import test from 'node:test'
import assert from 'node:assert/strict'
import { parseSseBlock, createSseReader } from '../src/api/sse.js'

test('parseSseBlock parses event and multi-line data', () => {
  const parsed = parseSseBlock('event: delta\ndata: {"text":"你好"}')
  assert.deepEqual(parsed, { event: 'delta', data: { text: '你好' } })

  const multiline = parseSseBlock('event: done\ndata: {"a": 1,\ndata: "b": 2}')
  assert.deepEqual(multiline, { event: 'done', data: { a: 1, b: 2 } })
})

test('parseSseBlock ignores blocks without data and invalid JSON', () => {
  assert.equal(parseSseBlock('event: delta'), null)
  assert.equal(parseSseBlock('event: delta\ndata: {bad json'), null)
})

test('createSseReader handles chunk boundaries and ordering', () => {
  const events = []
  const reader = createSseReader({
    onMeta: (m) => events.push(['meta', m]),
    onDelta: (t) => events.push(['delta', t]),
    onReset: () => events.push(['reset']),
    onDone: (d) => events.push(['done', d.reply]),
  })
  // 模拟一个事件被拆成多个网络分片到达
  reader.push('event: meta\ndata: {"sessionId":"s1"}\n')
  reader.push('\nevent: delta\ndata: {"text":"你"}\n\nevent: del')
  reader.push('ta\ndata: {"text":"好"}\n\n')
  reader.push('event: reset\ndata: {"reason":"stream_interrupted"}\n\n')
  reader.push('event: delta\ndata: {"text":"兜底"}\n\n')
  reader.push('event: done\ndata: {"reply":"兜底"}')
  const finished = reader.flush()

  assert.equal(finished, true)
  assert.equal(reader.finished, true)
  assert.deepEqual(events, [
    ['meta', { sessionId: 's1' }],
    ['delta', '你'],
    ['delta', '好'],
    ['reset'],
    ['delta', '兜底'],
    ['done', '兜底'],
  ])
})

test('createSseReader normalizes CRLF and reports unfinished stream', () => {
  const events = []
  const reader = createSseReader({ onDelta: (t) => events.push(t) })
  reader.push('event: delta\r\ndata: {"text":"a"}\r\n\r\n')
  assert.equal(reader.finished, false)
  assert.equal(reader.flush(), false)
  assert.deepEqual(events, ['a'])
})
