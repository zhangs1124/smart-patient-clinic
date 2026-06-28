import { test, expect } from '@playwright/test';

test.describe('臨床問診系統完整流程 E2E 測試', () => {
  test('模擬醫生啟動問診、對話、監測儀變化與結束問診', async ({ page }) => {
    // 1. 進入問診首頁
    await page.goto('/');
    await expect(page).toHaveTitle(/智慧病人互動系統/);

    // 確認初始狀態：未開始問診，輸入框被禁用
    const startBtn = page.locator('#btnStartSession');
    const endBtn = page.locator('#btnEndSession');
    const userInput = page.locator('#userInput');
    
    await expect(startBtn).toBeVisible();
    await expect(endBtn).toBeHidden();
    await expect(userInput).toBeDisabled();

    // 2. 點擊「開始問診」
    await startBtn.click();
    await expect(startBtn).toBeHidden();
    await expect(endBtn).toBeVisible();
    await expect(userInput).toBeEnabled();

    // 3. 發送第一句問診問題
    await userInput.fill('小明你哪裡不舒服？');
    await page.locator('#btnSend').click();

    // 等待小明回覆（聊天室中產生對話卡片，非系統提示）
    const patientBubble = page.locator('.message-patient, .message-patient .msg-bubble').first();
    await expect(patientBubble).toBeVisible({ timeout: 15000 });
    const replyText = await patientBubble.innerText();
    console.log('患者回答：', replyText);

    // 4. 驗證生理監測儀是否開始更新
    const painValue = page.locator('#painValue');
    await expect(painValue).not.toHaveText('0 / 10', { timeout: 10000 });
    
    // 5. 點擊「結束問診」以彈出初步診斷表單
    await endBtn.click();
    
    const diagnoseModal = page.locator('#diagnoseModal');
    await expect(diagnoseModal).toBeVisible();

    // 填寫診斷書與處置計畫
    await page.locator('#doctorDiagnose').fill('初步診斷為急性闌尾炎 (Acute Appendicitis)');
    await page.locator('#doctorPlan').fill('安排腹部超音波/電腦斷層、禁食、給予靜脈輸液與抗生素，並照會外科進行闌尾切除術。');
    
    // 提交診斷
    await page.locator('#btnSubmitDiagnose').click();

    // 6. 等待 AI 導師評估報告生成並呈現在 Modal 中
    const reportModal = page.locator('#reportModal');
    await expect(reportModal).toBeVisible({ timeout: 30000 });
    
    const reportContent = page.locator('#reportContent');
    await expect(reportContent).not.toBeEmpty();
    
    console.log('問診評估報告已生成！');
  });

  test('模擬醫生多輪深度問診與觸診', async ({ page }) => {
    await page.goto('/');
    
    // 1. 開始問診
    await page.locator('#btnStartSession').click();
    const userInput = page.locator('#userInput');
    const sendBtn = page.locator('#btnSend');

    // 輔助函數：發送問話並等待小明的回覆出現
    const askQuestion = async (text: string) => {
      await userInput.fill(text);
      await sendBtn.click();
      // 等待載入中泡泡消失，且最新的患者對話出現
      const lastPatientBubble = page.locator('.message-patient').last();
      await expect(lastPatientBubble).toBeVisible({ timeout: 15000 });
      return await lastPatientBubble.locator('.msg-bubble').innerText();
    };

    // 2. 第一輪：詢問時間線
    const reply1 = await askQuestion('小明，你肚子痛多久了？是哪裡在痛？');
    console.log('第一輪回答：', reply1);
    await expect(page.locator('#painValue')).not.toHaveText('0 / 10');

    // 3. 第二輪：詢問伴隨症狀（發燒與嘔吐）
    const reply2 = await askQuestion('你有發燒或嘔吐嗎？食慾好不好？');
    console.log('第二輪回答：', reply2);
    
    // 驗證生理監測儀對應症狀 Badge 是否點亮 (active)
    const badgeFever = page.locator('#badgeFever');
    const badgeVomiting = page.locator('#badgeVomiting');
    const badgeAppetite = page.locator('#badgeAppetite');
    
    await expect(badgeFever).toHaveClass(/active/);
    await expect(badgeVomiting).toHaveClass(/active/);
    await expect(badgeAppetite).toHaveClass(/active/);

    // 4. 第三輪：觸診測試（放開後的疼痛描述）
    const reply3 = await askQuestion('我現在手按在你的右下腹，我突然放開，會特別痛嗎？');
    console.log('第三輪觸診回答：', reply3);
    
    // 驗證紅旗警訊是否有包含反跳痛或 Rebound Tenderness 相關字詞
    const redFlagsList = page.locator('#redFlagsList');
    await expect(redFlagsList).not.toContainText('目前無偵測到紅旗警訊', { timeout: 10000 });

    // 5. 結束問診並提交詳細診斷
    await page.locator('#btnEndSession').click();
    
    const diagnoseModal = page.locator('#diagnoseModal');
    await expect(diagnoseModal).toBeVisible();

    await page.locator('#doctorDiagnose').fill('初步診斷為急性闌尾炎 (Acute Appendicitis)，有典型的痛點轉移與右下腹反跳痛。');
    await page.locator('#doctorPlan').fill('1. 禁食 (NPO) 2. 建立靜脈通道，給予輸液及抗生素 3. 照會外科準備緊急闌尾切除手術 (Appendectomy)');
    
    await page.locator('#btnSubmitDiagnose').click();

    // 6. 驗證詳細報告產生
    const reportModal = page.locator('#reportModal');
    await expect(reportModal).toBeVisible({ timeout: 35000 });
    
    const reportContent = await page.locator('#reportContent').innerText();
    console.log('詳細問診評核報告內容：\n', reportContent);
  });
});

