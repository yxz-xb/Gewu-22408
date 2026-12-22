import { test, expect } from '@playwright/test'

test('登录 → 逐题练习答错 → 错题本收录 → 独立重做计时并答对', async ({ page, request }) => {
  const suffix = `${Date.now()}${Math.floor(Math.random() * 1000)}`
  const studentId = `e2e_${suffix}`
  const password = 'e2ePass123'
  const pageErrors = []
  page.on('pageerror', (err) => pageErrors.push(err.message))

  // 通过 API 注册一个独立测试账号，避免污染演示账号
  const reg = await request.post('/api/auth/register', {
    data: { name: 'E2E 测试同学', school: '格物测试大学', studentId, password },
  })
  expect(reg.ok(), await reg.text()).toBeTruthy()

  await test.step('登录', async () => {
    await page.goto('/login')
    await page.getByPlaceholder('你的学号').fill(studentId)
    await page.getByPlaceholder('你的密码').fill(password)
    await page.getByRole('button', { name: '登录并继续学习' }).click()
    await expect(page).toHaveURL(/\/$/)
    await expect(page.getByText('E2E 测试同学').first()).toBeVisible()
  })

  await test.step('新用户可直接查看生词本（不被重定向回笔记）', async () => {
    await page.goto('/notes?tab=vocab')
    await expect(page).toHaveURL(/\/notes\?tab=vocab$/)
    await expect(page.locator('.vocab-banner')).toBeVisible()
    await expect(page.locator('.vl-loading')).toHaveCount(0)
    await expect(page.locator('.vl-empty')).toContainText('生词本还是空的')
    await expect(page.getByRole('button', { name: /生词本/ })).toHaveClass(/active/)
  })

  await test.step('逐题练习选错并进入错题本', async () => {
    await page.goto('/papers/paper-politics-2025/practice?mode=single&q=politics-2025-01')
    await expect(page.locator('.single-item').first()).toBeVisible()
    const options = page.locator('.q-opt')
    await expect(options.first()).toBeVisible()
    // 第一题正确答案为 C，这里故意选 A 制造错题
    await options.first().click()
    await page.locator('.single-foot button.btn-primary').click()
    await expect(page.locator('.single-explain')).toBeVisible({ timeout: 20_000 })
    await expect(page.locator('.sf-submitted.wrong')).toContainText('本题答错')
    await expect(page.locator('.single-item .si-wrong')).toBeVisible()

    await page.getByRole('link', { name: '我的错题' }).first().click()
    await expect(page).toHaveURL(/\/wrongs$/)
    await expect(page.locator('.redo-btn')).toHaveCount(1)
  })

  await test.step('错题本独立重做并计时', async () => {
    await page.locator('.redo-btn').click()
    await expect(page).toHaveURL(/\/wrongs\/politics-2025-01\/redo$/)
    await expect(page.locator('.redo-timer')).toBeVisible()
    await expect(page.locator('.redo-timer')).toContainText('作答计时中')
    await page.waitForTimeout(1600)
    const timerText = await page.locator('.redo-timer').innerText()
    const m = timerText.match(/本题用时\s*(\d{2}):(\d{2})/)
    expect(m, `未读取到计时: ${timerText}`).not.toBeNull()
    expect(Number(m[1]) * 60 + Number(m[2])).toBeGreaterThan(0)

    // 重做选择正确答案 C（第三个选项）
    await page.locator('.q-opt').nth(2).click()
    await page.getByRole('button', { name: '提交答案并查看解析' }).click()
    await expect(page.locator('.result-card.ok')).toBeVisible({ timeout: 15_000 })
    await expect(page.locator('.result-card.ok')).toContainText('回答正确')
    await expect(page.locator('.result-card.ok')).toContainText('本次用时')

    await page.getByRole('button', { name: '返回错题本' }).click()
    await expect(page).toHaveURL(/\/wrongs$/)
    await expect(page.locator('.redo-btn')).toHaveCount(1)
  })

  expect(pageErrors, `页面出现运行时错误: ${pageErrors.join(' | ')}`).toEqual([])
})
