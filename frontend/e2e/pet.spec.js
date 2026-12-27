import { test, expect } from '@playwright/test'

// 网页宠「小格」：Claude 橙发形象；舞狮头使用已重绘的 Claude 视频，其余动作使用 Claude 立绘逐帧 + 特效
test('网页宠：Claude 动作池、舞狮头 Claude 视频与随机点击回应', async ({ page, request }) => {
  const suffix = `${Date.now()}${Math.floor(Math.random() * 1000)}`
  const studentId = `ep_${suffix}`
  const password = 'e2ePass123'
  const pageErrors = []
  page.on('pageerror', (err) => pageErrors.push(err.message))

  const reg = await request.post('/api/auth/register', {
    data: { name: 'E2E 宠物同学', school: '格物测试大学', studentId, password },
  })
  expect(reg.ok(), await reg.text()).toBeTruthy()

  await page.goto('/login')
  await page.getByPlaceholder('你的学号').fill(studentId)
  await page.getByPlaceholder('你的密码').fill(password)
  await page.getByRole('button', { name: '登录并继续学习' }).click()
  await expect(page).toHaveURL(/\/$/)

  const stage = page.locator('.pet-stage')
  const menu = page.locator('.pet-actions')
  await expect(stage).toBeVisible()

  // 初始为 Claude 立绘待机，不加载任何蓝发大肥鱼视频
  await expect(page.locator('.pet-sprite')).toBeVisible()
  await expect(page.locator('video.pet-video')).toHaveCount(0)

  // 双击：从 Claude 动作池随机播放动作，不打开菜单
  await stage.dblclick()
  await expect(menu).toHaveCount(0)
  await expect(page.locator('.pet-bubble')).toBeVisible({ timeout: 5000 })
  const videosAfterDoubleClick = page.locator('video.pet-video')
  if ((await videosAfterDoubleClick.count()) > 0) {
    await expect(videosAfterDoubleClick).toHaveAttribute('src', /\/pet\/anim\/lion\.webm$/)
  } else {
    await expect(page.locator('.pet-float')).toHaveClass(
      /action-(spin|flower|fireworks|dance|sleep|study|cheer|startle|stretch|jump|shy|pout|tickle|napwake)/
    )
  }

  // 右键：菜单动作名保持与桌宠一致
  await stage.click({ button: 'right' })
  await expect(menu).toBeVisible()
  const labels = await page.locator('.pa-action-main b').allInnerTexts()
  expect(labels).toEqual(
    expect.arrayContaining([
      '舞狮头',
      '小幅度原地360度旋转展示',
      '凭空生花',
      '放烟花',
      '轻快摇摆舞',
      '原地小憩沉眠',
      '写代码',
      '点击回应-元气挥手',
    ])
  )

  // 点播「凭空生花」：使用 Claude 立绘 + Canvas 特效，不再播放蓝发大肥鱼 webm
  await page.locator('.pa-action', { hasText: '凭空生花' }).click()
  await expect(menu).toHaveCount(0)
  await expect(page.locator('video.pet-video')).toHaveCount(0)
  await expect(page.locator('.pet-float.action-flower')).toBeVisible()
  await expect(page.locator('canvas.pet-fx')).toBeVisible()
  await expect(page.locator('.pet-bubble').filter({ hasText: '凭空生花' })).toBeVisible()

  // 点播「舞狮头」：播放已重绘为 Claude 形象的 lion.webm，而非蓝发原片或 SVG 兜底
  await stage.click({ button: 'right' })
  await page.locator('.pa-action', { hasText: '舞狮头' }).click()
  await expect(page.locator('video.pet-video')).toHaveAttribute('src', /\/pet\/anim\/lion\.webm$/)
  await expect(page.locator('.pet-lion')).toHaveCount(0)
  await expect(page.locator('.pet-bubble').filter({ hasText: '舞狮头' })).toBeVisible()

  // 单击：随机播放 Claude 的「点击回应」立绘动作，不再出现蓝发大肥鱼
  await stage.click()
  await expect(page.locator('.pet-bubble').filter({ hasText: '点击回应-' })).toBeVisible({ timeout: 5000 })
  await expect(page.locator('video.pet-video')).toHaveCount(0)
  await expect(page.locator('.pet-float')).toHaveClass(/action-(cheer|jump|shy|pout|tickle)/)
  await expect(menu).toHaveCount(0)

  // 悬停时出现菜单按钮，可打开完整功能菜单（AI 问答 / 设置 / 隐藏）
  await page.locator('.pet-root').hover()
  await page.locator('.pet-more').click()
  await expect(menu).toBeVisible()
  await expect(menu.getByRole('button', { name: /AI 问答/ })).toBeVisible()

  expect(pageErrors, `页面出现运行时错误: ${pageErrors.join(' | ')}`).toEqual([])
})

// 形象切换：小格设置里切换大肥鱼后播放原版大肥鱼动作、头像/隐藏入口同步切换，大肥鱼设置可切回小格
test('网页宠：设置中可切换小格与大肥鱼形象并联动动作与头像', async ({ page, request }) => {
  const suffix = `${Date.now()}${Math.floor(Math.random() * 1000)}`
  const studentId = `ef_${suffix}`
  const password = 'e2ePass123'
  const pageErrors = []
  page.on('pageerror', (err) => pageErrors.push(err.message))

  const reg = await request.post('/api/auth/register', {
    data: { name: 'E2E 形象同学', school: '格物测试大学', studentId, password },
  })
  expect(reg.ok(), await reg.text()).toBeTruthy()

  await page.goto('/login')
  await page.getByPlaceholder('你的学号').fill(studentId)
  await page.getByPlaceholder('你的密码').fill(password)
  await page.getByRole('button', { name: '登录并继续学习' }).click()
  await expect(page).toHaveURL(/\/$/)

  const stage = page.locator('.pet-stage')
  const menu = page.locator('.pet-actions')
  await expect(stage).toBeVisible()
  await expect(page.locator('.pet-sprite')).toBeVisible()

  // 小格设置 → 切换为大肥鱼
  await page.locator('.pet-more').click()
  await menu.getByRole('button', { name: '设置' }).click()
  await menu.getByRole('button', { name: /切换为大肥鱼/ }).click()
  await expect(menu).toHaveCount(0)
  await expect(page.locator('video.pet-video')).toHaveAttribute('src', /\/pet\/fish\/anim\/idle\.webm$/)
  await expect(page.locator('.pet-sprite')).toHaveCount(0)

  // 聊天头像与名称切换为大肥鱼
  await page.locator('.pet-more').click()
  await menu.getByRole('button', { name: /AI 问答/ }).click()
  await expect(page.locator('.pc-head img')).toHaveAttribute('src', /\/pet\/fish\/avatar\.png$/)
  await expect(page.locator('.pc-head b')).toContainText('大肥鱼')
  await page.getByRole('button', { name: '收起对话' }).click()

  // 大肥鱼模式下动作播放原版大肥鱼 webm
  await stage.click({ button: 'right' })
  await page.locator('.pa-action', { hasText: '凭空生花' }).click()
  await expect(page.locator('video.pet-video')).toHaveAttribute('src', /\/pet\/fish\/anim\/flower\.webm$/)
  await expect(page.locator('.pet-bubble').filter({ hasText: '凭空生花' })).toBeVisible()
  await expect(page.locator('.pet-sprite')).toHaveCount(0)

  // 隐藏后出现「召唤大肥鱼」且头像同步更换
  await page.locator('.pet-more').click()
  await menu.getByRole('button', { name: '设置' }).click()
  await menu.getByRole('button', { name: /隐藏大肥鱼/ }).click()
  const restore = page.locator('.pet-restore')
  await expect(restore).toBeVisible()
  await expect(restore).toContainText('召唤大肥鱼')
  await expect(restore.locator('img')).toHaveAttribute('src', /\/pet\/fish\/avatar\.png$/)
  await restore.click()
  await expect(page.locator('video.pet-video')).toHaveAttribute('src', /\/pet\/fish\/anim\/idle\.webm$/)

  // 刷新页面后仍保留大肥鱼形象
  await page.reload()
  await expect(page.locator('video.pet-video')).toHaveAttribute('src', /\/pet\/fish\/anim\/idle\.webm$/)
  await expect(page.locator('.pet-sprite')).toHaveCount(0)

  // 大肥鱼设置 → 切换为小格，恢复 Claude 立绘与动作
  await page.locator('.pet-more').click()
  await menu.getByRole('button', { name: '设置' }).click()
  await menu.getByRole('button', { name: /切换为小格/ }).click()
  await expect(page.locator('.pet-sprite')).toBeVisible()
  await expect(page.locator('video.pet-video')).toHaveCount(0)
  await page.locator('.pet-more').click()
  await menu.getByRole('button', { name: /AI 问答/ }).click()
  await expect(page.locator('.pc-head img')).toHaveAttribute('src', /\/pet\/avatar\.png$/)

  expect(pageErrors, `页面出现运行时错误: ${pageErrors.join(' | ')}`).toEqual([])
})
