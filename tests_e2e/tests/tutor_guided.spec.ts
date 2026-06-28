import { test, expect } from '@playwright/test';

test.describe('臨床問診系統 - AI 導師建議動態問診測試', () => {
  test('模擬醫生與 AI 導師建議動態互動至 8 回合', async ({ page }) => {
    await page.goto('/');
    await expect(page).toHaveTitle(/智慧病人互動系統/);

    // 1. 開始問診
    const startBtn = page.locator('#btnStartSession');
    await startBtn.click();

    const userInput = page.locator('#userInput');
    const sendBtn = page.locator('#btnSend');

    // 發送第一句主訴問話以觸發第一次建議生成
    await userInput.fill('小明，你今天哪裡不舒服？是什麼時候開始的？');
    await sendBtn.click();

      // 等待第一個患者回覆出現
      const initPatientBubble = page.locator('.message-patient .msg-bubble').last();
      await expect(initPatientBubble).toBeVisible({ timeout: 15000 });
      const initPatientReply = await initPatientBubble.innerText();
      console.log(`小明回答: ${initPatientReply}`);
      // 等待所有網路請求完成，確保建議已載入
      await page.waitForLoadState('networkidle');


    // 2. 進行 8 回合循環
    const usedIndices = new Set<number>(); // 用於避免重複使用相同的導師建議
    for (let round = 1; round <= 8; round++) {
      console.log(`\n=== 執行第 ${round} 回合動態互動 ===`);

      // B. 等待右側「AI 導師即時建議」卡片載入（取得所有建議）
      const suggestionCards = page.locator('.suggestion-card');
      await expect(suggestionCards.first()).toBeVisible({ timeout: 60000 });

      // C. 隨機抓取未使用過的建議文字並過濾掉前綴，若已全部使用則重置集合
      const count = await suggestionCards.count();
      let suggestionText = '';
      let randomIdx = -1;
      // 建立未使用的索引清單
      let unusedIndices = [];
      for (let i = 0; i < count; i++) {
        if (!usedIndices.has(i)) {
          unusedIndices.push(i);
        }
      }
      if (unusedIndices.length === 0) {
        // 所有索引皆已使用，重置集合以允許再次使用
        usedIndices.clear();
        unusedIndices = [...Array(count).keys()];
      }
      // 從未使用的索引中隨機挑選一個
      randomIdx = unusedIndices[Math.floor(Math.random() * unusedIndices.length)];
      suggestionText = await suggestionCards.nth(randomIdx).locator('.suggestion-text').innerText();
      suggestionText = suggestionText.replace(/\[導師建議\]/i, '').trim();
      // 標記此索引已使用
      usedIndices.add(randomIdx);
      console.log(`隨機選取第 ${randomIdx + 1}/${count} 筆導師建議作為問題: "${suggestionText}"`);

      // D. 將建議作為醫師問題發送
      await userInput.fill(suggestionText);
      await sendBtn.click();

      // 等待最新的患者回覆出現
      const lastPatientBubble = page.locator('.message-patient .msg-bubble').last();
      await expect(lastPatientBubble).toBeVisible({ timeout: 30000 });
      const patientReplyText = await lastPatientBubble.innerText();
      console.log(`小明回答: ${patientReplyText}`);
    }

    // 3. 8 回合完成，結束問診並寫入診斷
    const endBtn = page.locator('#btnEndSession');
    await endBtn.click();

    const diagnoseModal = page.locator('#diagnoseModal');
    await expect(diagnoseModal).toBeVisible();

    await page.locator('#doctorDiagnose').fill('根據 AI 導師的 8 回合引導深入追問，高度懷疑為急性闌尾炎。');
    await page.locator('#doctorPlan').fill('禁食、建立點滴、給予抗生素，並照會外科安排闌尾切除手術。');
    await page.locator('#btnSubmitDiagnose').click();

    // 4. 驗證評核報告生成並記錄輸出
    const reportModal = page.locator('#reportModal');
    await expect(reportModal).toBeVisible({ timeout: 35000 });
    
    const reportContent = await page.locator('#reportContent').innerText();
    console.log('\n--- 8 回合問診導師評核報告 ---');
    console.log(reportContent);
  });
});
