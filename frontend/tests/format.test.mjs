import test from 'node:test'
import assert from 'node:assert/strict'
import { pad2, formatTimer, formatDuration, formatMinutes, formatDate, percent, scoreTone, wordCount } from '../src/utils/format.js'

test('pad2 / formatTimer', () => {
  assert.equal(pad2(3), '03')
  assert.equal(formatTimer(0), '00:00')
  assert.equal(formatTimer(65), '01:05')
  assert.equal(formatTimer(3661), '01:01:01')
  assert.equal(formatTimer(-5), '00:00')
})

test('duration and minutes', () => {
  assert.equal(formatDuration(30), '30 秒')
  assert.equal(formatDuration(120), '2 分钟')
  assert.equal(formatDuration(3900), '1 小时 5 分钟')
  assert.equal(formatMinutes(125), '2 小时 5 分')
  assert.equal(formatMinutes(30), '30 分钟')
})

test('date / percent / scoreTone', () => {
  assert.equal(formatDate(''), '—')
  assert.match(formatDate('2026-12-21T08:30:00'), /^2026\.12\.21( \d{2}:30)?$/)
  assert.equal(percent(0.756, 1), '75.6%')
  assert.equal(scoreTone(0.9), 'green')
  assert.equal(scoreTone(0.75), 'gold')
  assert.equal(scoreTone(0.62), 'primary')
  assert.equal(scoreTone(0.4), 'danger')
})

test('wordCount', () => {
  assert.equal(wordCount('hello world 2026'), 3)
  assert.equal(wordCount(''), 0)
})
