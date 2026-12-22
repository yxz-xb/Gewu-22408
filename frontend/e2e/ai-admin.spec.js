import { test, expect } from '@playwright/test'

test('AI 问答：SSE 流式回答并展示可点击的 RAG 来源', async ({ page, request }) => {
  const suffix = `${Date.now()}${Math.floor(Math.random() * 1000)}`
  const studentId = `ea_${suffix}`
  const password = 'e2ePass123'
  const pageErrors = []
  page.on('pageerror', (err) => pageErrors.push(err.message))

  const reg = await request.post('/api/auth/register', {
    data: { name: 'E2E AI 同学', school: '格物测试大学', studentId, password },
  })
  expect(reg.ok(), await reg.text()).toBeTruthy()

  await page.goto('/login')
  await page.getByPlaceholder('你的学号').fill(studentId)
  await page.getByPlaceholder('你的密码').fill(password)
  await page.getByRole('button', { name: '登录并继续学习' }).click()
  await expect(page).toHaveURL(/\/$/)

  await page.goto('/ai')
  await expect(page.locator('.composer-input')).toBeVisible()
  await page.locator('.composer-input').fill('栈和队列的区别是什么')
  await page.locator('.send-btn').click()

  // 流式占位 → 最终回答与来源
  const bubble = page.locator('.msg-row.assistant .ai-bubble').last()
  await expect(bubble).toContainText('LIFO', { timeout: 30_000 })
  await expect(bubble).toContainText('FIFO', { timeout: 30_000 })
  const sources = page.locator('.msg-row.assistant .src-chip')
  await expect(sources.first()).toBeVisible()
  expect(await sources.count()).toBeGreaterThan(0)
  await expect(sources.first()).toHaveAttribute('href', /^\/(papers|videos|notes|wrongs)/)
  await expect(page.locator('.msg-row.assistant .rag-tag').last()).toBeVisible()

  // 刷新后会话仍保留回答与来源
  await page.reload()
  await expect(page.locator('.msg-row.assistant .ai-bubble').last()).toContainText('LIFO', { timeout: 20_000 })
  await expect(page.locator('.msg-row.assistant .src-chip').first()).toBeVisible()

  expect(pageErrors, `页面出现运行时错误: ${pageErrors.join(' | ')}`).toEqual([])
})

test('RBAC：普通用户无法访问管理后台，管理员可修改并重置院校分数线', async ({ page, request }) => {
  const suffix = `${Date.now()}${Math.floor(Math.random() * 1000)}`
  const studentId = `er_${suffix}`
  const password = 'e2ePass123'
  const pageErrors = []
  page.on('pageerror', (err) => pageErrors.push(err.message))
  page.on('dialog', (dialog) => dialog.accept())

  // 普通用户：接口 403 + 路由守卫重定向
  const reg = await request.post('/api/auth/register', {
    data: { name: 'E2E 普通同学', school: '格物测试大学', studentId, password },
  })
  expect(reg.ok(), await reg.text()).toBeTruthy()
  const regData = await reg.json()
  const forbidden = await request.get('/api/admin/overview', {
    headers: { Authorization: `Bearer ${regData.token}` },
  })
  expect(forbidden.status()).toBe(403)

  await page.goto('/login')
  await page.getByPlaceholder('你的学号').fill(studentId)
  await page.getByPlaceholder('你的密码').fill(password)
  await page.getByRole('button', { name: '登录并继续学习' }).click()
  await expect(page).toHaveURL(/\/$/)
  await expect(page.getByRole('link', { name: '管理后台' })).toHaveCount(0)
  await page.goto('/admin')
  await expect(page).toHaveURL(/\/$/)

  // 退出普通账号，改用演示账号（管理员）进入管理后台
  await page.evaluate(() => localStorage.removeItem('yantu_token'))
  await page.goto('/login')
  await page.getByRole('button', { name: /一键体验演示账号/ }).click()
  await expect(page).toHaveURL(/\/$/, { timeout: 30_000 })
  const adminLink = page.getByRole('link', { name: '管理后台' })
  await expect(adminLink).toBeVisible()
  await adminLink.click()
  await expect(page).toHaveURL(/\/admin$/)
  await expect(page.locator('.admin-view')).toBeVisible()
  await expect(page.locator('.ov-card').first()).toBeVisible()

  await page.getByRole('button', { name: '院校与分数线' }).click()
  await expect(page.locator('.admin-view .admin-table tbody tr').first()).toBeVisible({ timeout: 20_000 })
  const search = page.locator('.admin-view .search-box input')
  await search.fill('华中科技大学')
  const row = page.locator('.admin-view .admin-table tbody tr').first()
  await expect(row).toContainText('华中科技大学')
  const scoreCell = row.locator('.score-cell')
  const originalScore = (await scoreCell.innerText()).trim()
  const nextScore = originalScore === '399' ? '398' : '399'

  await row.getByRole('button', { name: /编辑/ }).click()
  const modal = page.locator('.admin-view .modal-card')
  await expect(modal).toBeVisible()
  await modal.locator('input[type="number"]').first().fill(nextScore)
  await modal.getByRole('button', { name: /保存修改/ }).click()
  await expect(modal).toBeHidden({ timeout: 15_000 })
  await expect(row.locator('.score-cell')).toHaveText(nextScore)
  await expect(row).toContainText('已修改')

  // 重置覆盖，恢复原始分数线
  await row.getByRole('button', { name: /重置/ }).click()
  await expect(row.locator('.score-cell')).toHaveText(originalScore, { timeout: 15_000 })
  await expect(row).not.toContainText('已修改')

  // 用户与权限页可正常加载
  await page.getByRole('button', { name: '用户与权限' }).click()
  await expect(page.locator('.admin-view .admin-table tbody tr').first()).toBeVisible({ timeout: 15_000 })
  await expect(page.locator('.role-badge').first()).toBeVisible()

  expect(pageErrors, `页面出现运行时错误: ${pageErrors.join(' | ')}`).toEqual([])
})
