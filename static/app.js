/* ==================================================
   🏥 智慧病人互動系統 - 專業級臨床問診前端邏輯 (app.js)
   ================================================== */

document.addEventListener('DOMContentLoaded', () => {
    // 狀態管理
    let sessionId = null;
    let isWaitingResponse = false;
    let suggestionsHistory = new Set();
    let conversationHistory = []; // 用於累積對話上下文，送給後端生成導師建議
    
    // 已確定病狀狀態追蹤
    
    // 已確定病狀狀態追蹤
    let confirmedSymptoms = {
        pain_location: null,
        pain_score: null,
        fever: null,
        vomiting: null,
        appetite: null,
        dyspnea: null,
        red_flags: new Set()
    };

    // DOM 元素選取
    const btnStartSession = document.getElementById('btnStartSession');
    const btnEndSession = document.getElementById('btnEndSession');
    const connectionStatus = document.getElementById('connectionStatus');
    const chatContainer = document.getElementById('chatContainer');
    const chatWelcome = document.getElementById('chatWelcome');
    const userInput = document.getElementById('userInput');
    const btnSend = document.getElementById('btnSend');
    
    // 生理監測儀元件
    const painBar = document.getElementById('painBar');
    const painValue = document.getElementById('painValue');
    const painLevelText = document.getElementById('painLevelText');
    const painLocation = document.getElementById('painLocation');
    const badgeFever = document.getElementById('badgeFever');
    const badgeVomiting = document.getElementById('badgeVomiting');
    const badgeAppetite = document.getElementById('badgeAppetite');
    const redFlagsList = document.getElementById('redFlagsList');
    const suggestionsContainer = document.getElementById('suggestionsContainer');

    // 已確定病狀元件與 Toggle 控制
    const toggleConfirmedSymptoms = document.getElementById('toggleConfirmedSymptoms');
    const confirmedSymptomsSection = document.getElementById('confirmedSymptomsSection');
    const confirmedSymptomsContainer = document.getElementById('confirmedSymptomsContainer');

    // Modals
    const diagnoseModal = document.getElementById('diagnoseModal');
    const btnCloseDiagnoseModal = document.getElementById('btnCloseDiagnoseModal');
    const btnCancelDiagnose = document.getElementById('btnCancelDiagnose');
    const btnSubmitDiagnose = document.getElementById('btnSubmitDiagnose');
    const doctorDiagnose = document.getElementById('doctorDiagnose');
    const doctorPlan = document.getElementById('doctorPlan');
    
    const loadingModal = document.getElementById('loadingModal');
    
    const reportModal = document.getElementById('reportModal');
    const reportContent = document.getElementById('reportContent');
    const btnRestartSession = document.getElementById('btnRestartSession');

    // ==================================================
    // 1. 會話生命週期管理 (Session Lifecycle)
    // ==================================================
    
    // 開始問診
    btnStartSession.addEventListener('click', async () => {
        try {
            const res = await fetch('/api/session/start', { method: 'POST' });
            if (!res.ok) throw new Error('啟動問診失敗');
            
            const data = await res.json();
            sessionId = data.session_id;

            // 更新 UI 狀態
            connectionStatus.className = 'status-indicator connected';
            connectionStatus.querySelector('.status-text').innerText = '問診進行中';
            
            btnStartSession.classList.add('hidden');
            btnEndSession.classList.remove('hidden');
            
            userInput.removeAttribute('disabled');
            btnSend.removeAttribute('disabled');
            userInput.focus();
            
            // 重設問診畫面
            chatWelcome.classList.add('hidden');
            chatContainer.innerHTML = '';
            suggestionsContainer.innerHTML = '';
            suggestionsHistory.clear();
            resetPhysiology();

            // 系統提示
            appendSystemMessage('【系統提示】問診已開始。請像在急診室一樣向小明詢問症狀、病史或安排觸診。');
            
        } catch (err) {
            alert(`[系統錯誤] ${err.message}`);
        }
    });

    // 切換是否顯示「已確定病狀」
    toggleConfirmedSymptoms.addEventListener('change', () => {
        if (toggleConfirmedSymptoms.checked) {
            confirmedSymptomsSection.classList.remove('hidden');
        } else {
            confirmedSymptomsSection.classList.add('hidden');
        }
    });

    // 點擊結束問診，跳出診斷 Modal
    btnEndSession.addEventListener('click', () => {
        diagnoseModal.classList.remove('hidden');
        doctorDiagnose.value = '';
        doctorPlan.value = '';
        doctorDiagnose.focus();
    });

    // 關閉/取消診斷 Modal
    const hideDiagnoseModal = () => diagnoseModal.classList.add('hidden');
    btnCloseDiagnoseModal.addEventListener('click', hideDiagnoseModal);
    btnCancelDiagnose.addEventListener('click', hideDiagnoseModal);

    // 提交診斷並生成報告
    btnSubmitDiagnose.addEventListener('click', async () => {
        const diagnoseVal = doctorDiagnose.value.trim();
        const planVal = doctorPlan.value.trim();

        if (!diagnoseVal || !planVal) {
            alert('請完整填寫初步診斷與處置計畫！');
            return;
        }

        hideDiagnoseModal();
        loadingModal.classList.remove('hidden'); // 顯示 EKG Loading 動畫

        try {
            const res = await fetch('/api/session/end', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    session_id: sessionId,
                    diagnose: diagnoseVal,
                    plan: planVal
                })
            });

            if (!res.ok) throw new Error('評估模組執行失敗');
            const data = await res.json();

            // 渲染評核報告
            loadingModal.classList.add('hidden');
            renderEvaluationReport(data.report, diagnoseVal, planVal);
            reportModal.classList.remove('hidden');

            // 重設連線狀態
            sessionId = null;
            connectionStatus.className = 'status-indicator disconnected';
            connectionStatus.querySelector('.status-text').innerText = '問診已結束';
            btnEndSession.classList.add('hidden');
            btnStartSession.classList.remove('hidden');
            userInput.setAttribute('disabled', 'true');
            btnSend.setAttribute('disabled', 'true');

        } catch (err) {
            loadingModal.classList.add('hidden');
            alert(`[系統錯誤] ${err.message}`);
        }
    });

    // 開始新問診 (報告 Modal 中的按鈕)
    btnRestartSession.addEventListener('click', () => {
        reportModal.classList.add('hidden');
        btnStartSession.click(); // 自動觸發開始問診
    });

    // ==================================================
    // 2. 對話功能 (Chat Integration)
    // ==================================================

    // 送出訊息
    const sendMessage = async () => {
        const msg = userInput.value.trim();
        if (!msg || isWaitingResponse || !sessionId) return;

        userInput.value = '';
        appendMessage('doctor', '醫師', msg);

        // 插入 Loading 泡泡
        const loadingBubble = appendLoadingBubble();
        isWaitingResponse = true;
        userInput.setAttribute('disabled', 'true');
        btnSend.setAttribute('disabled', 'true');
        chatContainer.scrollTop = chatContainer.scrollHeight;

        try {
            // 先將使用者訊息加入對話歷史
            conversationHistory.push({ role: 'doctor', content: msg });
            // 若歷史過長，保留最近 20 筆
            if (conversationHistory.length > 20) conversationHistory = conversationHistory.slice(-20);

            const res = await fetch('/api/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ session_id: sessionId, message: msg, history: conversationHistory })
            });

            // 移除 Loading 泡泡
            loadingBubble.remove();

            if (!res.ok) throw new Error('無法取得病患回覆');
            const data = await res.json();

            // 把 AI 回覆加入對話歷史
            conversationHistory.push({ role: 'patient', content: data.reply });
            if (conversationHistory.length > 20) conversationHistory = conversationHistory.slice(-20);

            // 顯示病患回答
            appendMessage('patient', '患者 (小明)', data.reply);
            
            // 更新生理數據與導師建議
            updatePhysiology(data.analysis);
            updateTutorSuggestions(data.suggestions);
            updateConfirmedSymptoms(data.analysis);

        } catch (err) {
            appendSystemMessage(`[系統錯誤] ${err.message}`);
        } finally {
            isWaitingResponse = false;
            userInput.removeAttribute('disabled');
            btnSend.removeAttribute('disabled');
            userInput.focus();
            chatContainer.scrollTop = chatContainer.scrollHeight;
        }
    };

    // 按鍵事件綁定
    userInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') sendMessage();
    });
    btnSend.addEventListener('click', sendMessage);

    // ==================================================
    // 3. UI 渲染輔助函式 (UI Rendering Helpers)
    // ==================================================

    // 新增對話氣泡
    function appendMessage(senderType, senderName, content) {
        const msgDiv = document.createElement('div');
        msgDiv.className = `message message-${senderType}`;
        
        const senderSpan = document.createElement('span');
        senderSpan.className = 'msg-sender';
        senderSpan.innerText = senderName;

        const bubbleDiv = document.createElement('div');
        bubbleDiv.className = 'msg-bubble';
        bubbleDiv.innerText = content;

        msgDiv.appendChild(senderSpan);
        msgDiv.appendChild(bubbleDiv);
        chatContainer.appendChild(msgDiv);
        
        chatContainer.scrollTop = chatContainer.scrollHeight;
        return msgDiv;
    }

    // 新增系統提示氣泡
    function appendSystemMessage(content) {
        const sysDiv = document.createElement('div');
        sysDiv.className = 'symptom-analysis-pill';
        sysDiv.innerText = content;
        sysDiv.style.alignSelf = 'center';
        sysDiv.style.background = 'rgba(255, 255, 255, 0.05)';
        sysDiv.style.color = 'var(--text-muted)';
        chatContainer.appendChild(sysDiv);
        chatContainer.scrollTop = chatContainer.scrollHeight;
    }

    // 新增 Loading 氣泡
    function appendLoadingBubble() {
        const msgDiv = document.createElement('div');
        msgDiv.className = 'message message-patient';
        
        const senderSpan = document.createElement('span');
        senderSpan.className = 'msg-sender';
        senderSpan.innerText = '患者 (小明) 正在輸入';

        const loadingBubble = document.createElement('div');
        loadingBubble.className = 'message-loading';
        loadingBubble.innerHTML = `
            <div class="dot-pulse"></div>
            <div class="dot-pulse"></div>
            <div class="dot-pulse"></div>
        `;
        
        msgDiv.appendChild(senderSpan);
        msgDiv.appendChild(loadingBubble);
        chatContainer.appendChild(msgDiv);
        return msgDiv;
    }

    // 重設生理數據 UI
    function resetPhysiology() {
        painBar.style.width = '0%';
        painValue.innerText = '0 / 10';
        painLevelText.innerText = '無疼痛';
        painLevelText.style.color = 'var(--text-muted)';
        painLocation.innerText = '-';
        
        badgeFever.className = 'symptom-badge';
        badgeVomiting.className = 'symptom-badge';
        badgeAppetite.className = 'symptom-badge';
        
        redFlagsList.innerHTML = '<li class="empty-placeholder">目前無偵測到紅旗警訊</li>';

        // 重設已確定病狀
        confirmedSymptoms = {
            pain_location: null,
            pain_score: null,
            fever: null,
            vomiting: null,
            appetite: null,
            dyspnea: null,
            red_flags: new Set()
        };
        updateConfirmedSymptomsUI();
    }

    // 更新生理數值監測面板
    function updatePhysiology(analysis) {
        if (!analysis) return;

        // 1. 更新疼痛指數
        const score = analysis.pain_score;
        if (score !== null && score !== undefined) {
            painBar.style.width = `${score * 10}%`;
            painValue.innerText = `${score} / 10`;
            
            // 決定疼痛描述色調與文字
            if (score === 0) {
                painLevelText.innerText = '無疼痛';
                painLevelText.style.color = 'var(--text-muted)';
            } else if (score <= 3) {
                painLevelText.innerText = '輕微疼痛';
                painLevelText.style.color = 'var(--color-success)';
            } else if (score <= 6) {
                painLevelText.innerText = '中度疼痛';
                painLevelText.style.color = 'var(--color-warning)';
            } else if (score <= 9) {
                painLevelText.innerText = '重度跳痛';
                painLevelText.style.color = 'var(--color-danger)';
            } else {
                painLevelText.innerText = '極度劇痛！';
                painLevelText.style.color = '#ef4444';
            }
        }

        // 2. 更新疼痛部位
        if (analysis.pain_location) {
            painLocation.innerText = analysis.pain_location;
        }

        // 3. 更新症狀徽章
        // 發燒
        if (analysis.fever === true) {
            badgeFever.className = 'symptom-badge active';
        } else if (analysis.fever === false) {
            badgeFever.className = 'symptom-badge inactive';
        }
        
        // 嘔吐
        if (analysis.vomiting) {
            badgeVomiting.className = 'symptom-badge active';
        }
        
        // 食慾喪失
        if (analysis.appetite !== null && analysis.appetite !== undefined) {
            const appetiteStr = String(analysis.appetite).toLowerCase();
            if (appetiteStr.includes('完全沒有') || appetiteStr.includes('喪失') || appetiteStr.includes('差') || appetiteStr.includes('想吐') || appetiteStr.includes('不想吃')) {
                badgeAppetite.className = 'symptom-badge active';
            } else if (appetiteStr.includes('正常') || appetiteStr.includes('好')) {
                badgeAppetite.className = 'symptom-badge inactive';
            }
        }

        // 4. 更新紅旗警告 (Red flags)
        const flags = analysis.red_flags || [];
        if (flags.length > 0) {
            redFlagsList.innerHTML = '';
            flags.forEach(flag => {
                const li = document.createElement('li');
                li.innerText = flag;
                redFlagsList.appendChild(li);
            });
        }
    }

    // 更新導師即時建議 (針對當時回覆產生變化)
    function updateTutorSuggestions(suggestions) {
        suggestionsContainer.innerHTML = ''; // 每次清空舊建議，僅呈現當前建議

        if (!suggestions || suggestions.length === 0) {
            suggestionsContainer.innerHTML = `
                <div class="suggestion-placeholder">
                    <span class="material-icons-round">check_circle</span>
                    <p>目前病患回覆無特別需要追問之處，您可以繼續深入問診。</p>
                </div>
            `;
            return;
        }

        suggestions.forEach(sug => {
            const card = document.createElement('div');
            card.className = 'suggestion-card';
            card.innerHTML = `
                <span class="material-icons-round">assistant</span>
                <div class="suggestion-text">${sug.replace('[導師建議]', '').trim()}</div>
            `;
            suggestionsContainer.appendChild(card);
        });
        suggestionsContainer.scrollTop = suggestionsContainer.scrollHeight;
    }

    // 更新並累積已確認病狀
    function updateConfirmedSymptoms(analysis) {
        if (!analysis) return;

        // 1. 疼痛部位
        if (analysis.pain_location && analysis.pain_location !== '-') {
            confirmedSymptoms.pain_location = analysis.pain_location;
        }
        // 2. 疼痛強度
        if (analysis.pain_score !== null && analysis.pain_score !== undefined) {
            confirmedSymptoms.pain_score = analysis.pain_score;
        }
        // 3. 發燒
        if (analysis.fever === true) {
            confirmedSymptoms.fever = '有發燒';
        } else if (analysis.fever === false) {
            confirmedSymptoms.fever = '無發燒';
        }
        // 4. 嘔吐
        if (analysis.vomiting) {
            confirmedSymptoms.vomiting = `有嘔吐 (${analysis.vomiting})`;
        }
        // 5. 食慾
        if (analysis.appetite) {
            confirmedSymptoms.appetite = analysis.appetite;
        }
        // 6. 呼吸困難
        if (analysis.dyspnea === true) {
            confirmedSymptoms.dyspnea = '呼吸困難';
        } else if (analysis.dyspnea === false) {
            confirmedSymptoms.dyspnea = '呼吸正常';
        }
        // 7. 紅旗警訊
        const flags = analysis.red_flags || [];
        flags.forEach(flag => confirmedSymptoms.red_flags.add(flag));

        // 重新渲染已確認病狀的 UI
        updateConfirmedSymptomsUI();
    }

    // 渲染已確認病狀 UI 清單
    function updateConfirmedSymptomsUI() {
        confirmedSymptomsContainer.innerHTML = '';
        const items = [];

        if (confirmedSymptoms.pain_location || confirmedSymptoms.pain_score !== null) {
            const loc = confirmedSymptoms.pain_location || '部位未明';
            const score = confirmedSymptoms.pain_score !== null ? `${confirmedSymptoms.pain_score}/10` : '強度未明';
            items.push(`<strong>腹痛：</strong>${loc} (強度: ${score})`);
        }
        if (confirmedSymptoms.fever !== null) {
            items.push(`<strong>發燒：</strong>${confirmedSymptoms.fever}`);
        }
        if (confirmedSymptoms.vomiting !== null) {
            items.push(`<strong>嘔吐：</strong>${confirmedSymptoms.vomiting}`);
        }
        if (confirmedSymptoms.appetite !== null) {
            items.push(`<strong>食慾：</strong>${confirmedSymptoms.appetite}`);
        }
        if (confirmedSymptoms.dyspnea !== null) {
            items.push(`<strong>呼吸：</strong>${confirmedSymptoms.dyspnea}`);
        }
        if (confirmedSymptoms.red_flags.size > 0) {
            const flags = Array.from(confirmedSymptoms.red_flags).join('、');
            items.push(`<strong class="text-danger">紅旗：</strong>${flags}`);
        }

        if (items.length === 0) {
            confirmedSymptomsContainer.innerHTML = '<div class="empty-placeholder">尚無已確定的病狀</div>';
            return;
        }

        items.forEach(item => {
            const div = document.createElement('div');
            div.className = 'confirmed-item';
            div.innerHTML = `
                <span class="material-icons-round item-check">check_circle</span>
                <div class="item-text">${item}</div>
            `;
            confirmedSymptomsContainer.appendChild(div);
        });
    }

    // 格式化並渲染導師評審報告 (以 HTML 卡片形式呈現 Markdown 內容)
    function renderEvaluationReport(markdownReport, diagnose, plan) {
        // 解析總分與細項分數 (使用簡易正則匹配)
        const totalScoreMatch = markdownReport.match(/-\s+\*\*總分：(\d+)\/100 分\*\*/);
        const historyScoreMatch = markdownReport.match(/-\s+病史蒐集：(\d+)\/40 分/);
        const diagScoreMatch = markdownReport.match(/-\s+鑑別診斷：(\d+)\/30 分/);
        const empathyScoreMatch = markdownReport.match(/-\s+共情能力：(\d+)\/30 分/);

        const totalScore = totalScoreMatch ? totalScoreMatch[1] : '75';
        const historyScore = historyScoreMatch ? historyScoreMatch[1] : '30';
        const diagScore = diagScoreMatch ? diagScoreMatch[1] : '30';
        const empathyScore = empathyScoreMatch ? empathyScoreMatch[1] : '15';

        // 解析 Markdown 並轉為優質 HTML 段落
        let htmlDetails = markdownReport;
        
        // 清理標頭與分數區塊，避免重複呈現
        htmlDetails = htmlDetails.replace(/###\s+🏥\s+臨床問診評核報告/g, '');
        htmlDetails = htmlDetails.replace(/\*\*\[評分結果\]\*\*[\s\S]*?-\s+\*\*總分：\d+\/100 分\*\*/g, '');
        
        // 替換星號與字級
        htmlDetails = htmlDetails.replace(/\*\*\[詳細評語\]\*\*/g, '<h3>詳細評語評核</h3>');
        htmlDetails = htmlDetails.replace(/-\s+\*\*病史採集評估\*\*：/g, '<h3>病史採集評估</h3>');
        htmlDetails = htmlDetails.replace(/-\s+\*\*診斷推理評估\*\*：/g, '<h3>診斷推理評估</h3>');
        htmlDetails = htmlDetails.replace(/-\s+\*\*共情安撫評估\*\*：/g, '<h3>共情安撫評估</h3>');
        htmlDetails = htmlDetails.replace(/-\s+\*\*處置計畫評估\*\*：/g, '<h3>處置計畫評估</h3>');
        htmlDetails = htmlDetails.replace(/-\s+\*\*給實習醫師的改進建議\*\*：/g, '<h3>給實習醫師的改進建議</h3>');
        htmlDetails = htmlDetails.replace(/-\s+\*\*專案建議\*\*：/g, '<h3>專案建議</h3>');
        htmlDetails = htmlDetails.replace(/-\s+\*\*最終判斷\*\*：/g, '<h3>最終判斷</h3>');
        
        // 渲染 Markdown 中的條列清單
        htmlDetails = htmlDetails.replace(/^- (.*)/gm, '<li>$1</li>');
        htmlDetails = htmlDetails.replace(/<li>(.*)<\/li>/g, function(match, p1) {
            // 包裹 li 至 ul 中 (如果沒有 ul)
            return `<ul><li>${p1}</li></ul>`;
        });
        
        // 將連續的 <ul><li> 包裹
        htmlDetails = htmlDetails.replace(/<\/ul>\s*<ul>/g, '');
        
        // 清理可能重複的空行或多餘標籤
        htmlDetails = htmlDetails.replace(/\n/g, '<br>');
        htmlDetails = htmlDetails.replace(/(<br>){2,}/g, '<br>');

        // 組裝報告面板
        reportContent.innerHTML = `
            <div class="report-scores-grid">
                <div class="score-card">
                    <span class="score-title">病史採集 (40%)</span>
                    <span class="score-num">${historyScore} / 40</span>
                </div>
                <div class="score-card">
                    <span class="score-title">鑑別診斷 (30%)</span>
                    <span class="score-num">${diagScore} / 30</span>
                </div>
                <div class="score-card">
                    <span class="score-title">共情安撫 (30%)</span>
                    <span class="score-num">${empathyScore} / 30</span>
                </div>
                <div class="score-card score-total">
                    <span class="score-title">問診總得分</span>
                    <span class="score-num">${totalScore} / 100</span>
                </div>
            </div>
            
            <div class="monitor-card" style="margin-bottom: 20px;">
                <div class="monitor-label">您提交的診斷書</div>
                <div style="font-size: 0.95rem; margin-top: 6px;">
                    <strong>初步診斷：</strong>${diagnose}<br>
                    <strong>處置計畫：</strong>${plan}
                </div>
            </div>
            
            <div class="report-details">
                ${htmlDetails}
            </div>
        `;
    }
});
