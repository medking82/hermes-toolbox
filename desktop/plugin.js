import * as sdk from '@hermes/plugin-sdk'
const { host, COMPOSER_AREAS, ToggleRow, useValue, useI18n, Button, Popover, PopoverTrigger, PopoverContent }=sdk
const overlay=!!sdk.CHAT_OVERLAY_AREA && typeof sdk.useChatOverlay==='function'
import { createElement as h, useEffect, useState, useRef } from 'react'

const id='hermes-toolbox'
const release={version:'3.4.2'}
const {version}=release
const locales=['en','zh','zh-hant','ja','ko']
const names=['English','简体中文','繁體中文','日本語','한국어']
const labels={
  depthTitle:['Review depth','思考深度','思考深度','検証の深さ','검토 깊이'],
  depth_normal:['Normal','普通','普通','通常','일반'],depth_deep:['Deep','深入','深入','深く','심층'],
  depth_rigorous:['Rigorous','严谨','嚴謹','厳密','엄밀'],depth_auto:['Auto','自动','自動','自動','자동'],
  why_normal:['Answer directly with no extra review prompts.','直接处理，不额外提示复核。','直接處理，不額外提示複核。','追加の検証指示なしで回答します。','추가 검토 지시 없이 답합니다.'],
  why_deep:['Trace the cause and check the original outcome.','追查根因，检验关键假设，核对原始目标。','追查根因，檢驗關鍵假設，核對原始目標。','原因と前提を調べ、元の目的に照らして確認します。','원인과 가정을 점검하고 원래 목표에 맞는지 확인합니다.'],
  why_rigorous:['Challenge the explanation with a counterexample. Revise and retest if it fails.','用反例检验判断。证据冲突时，修正结论再验证。','用反例檢驗判斷。證據衝突時，修正結論再驗證。','反例で検証し、矛盾があれば見直して再確認します。','반례로 판단을 검증하고 근거가 충돌하면 수정 후 재검증합니다.'],
  why_auto:['Keep simple tasks direct. Check edits and challenge assumptions after two failures.','简单问题直接答，修改后核对效果，连续失败两次就换个假设验证。','簡單問題直接答，修改後核對效果，連續失敗兩次就換個假設驗證。','簡単な質問は直接回答。変更後は確認し、連続で失敗したら別の仮説を検証します。','간단한 질문에는 바로 답하고 수정 후 결과를 확인합니다. 두 번 실패하면 다른 가설을 검증합니다.'],
  depthNote:['From the next turn. No change to models or permissions.','下轮生效，不改变模型或授权。','下輪生效，不改變模型或授權。','次のターンから。モデルや権限は変更しません。','다음 턴부터 적용됩니다. 모델과 권한은 유지됩니다.'],
  depthOptions:['Models and permissions','模型与授权','模型與授權','モデルと権限','모델 및 권한'],
  depthLast:['Last strategy','最近一轮策略','最近一輪策略','直近の方針','최근 전략'],
  depthEdit:['Edit check prompted','已提示验证修改','已提示驗證修改','変更確認を指示','변경 확인 요청'],
  depthRetry:['Alternative check prompted','已提示检验其他解释','已提示檢驗其他解釋','別の仮説の検証を指示','대안 검증 요청'],
  retest_failed:['Test command failed','测试命令失败','測試指令失敗','テストコマンド失敗','테스트 명령 실패'],
  retest_pending:['Edited since failure · rerun pending','修改后待重跑原测试','修改後待重跑原測試','変更後の再実行待ち','변경 후 재실행 대기'],
  retest_passed:['Same test command returned 0','原测试命令重跑返回 0','原測試指令重跑回傳 0','同じテストコマンドの終了コード 0','같은 테스트 명령 종료 코드 0'],
  depthCounter:['Boundary check prompted','已提示核对边界反例','已提示核對邊界反例','境界の反例確認を指示','경계 반례 확인 요청'],
  council:['MoA · second opinion','MoA · 顾问咨询','MoA · 顧問諮詢','MoA · 助言','MoA · 자문'],
  dispatch:['Delegation · workers','Delegation · 任务委派','Delegation · 任務委派','Delegation · 委任','Delegation · 위임'],
  routing:['Model routing','模型调度','模型調度','モデル選択','모델 선택'],
  directOff:['Off','关闭','關閉','オフ','끄기'],directSmart:['Smart','智能','智慧','自動','자동'],
  directAlways:['Always','始终','始終','常時','항상'],directMain:['Follow main','跟随主模型','跟隨主模型','メインと同じ','기본 모델'],
  directCustom:['Custom','自定义','自訂','カスタム','사용자 지정'],directMore:['Advanced & legacy presets','高级设置与旧版预设','進階設定與舊版預設','詳細設定','고급 설정'],
  directStock:['Requires the integration bundle.','需要集成包，普通插件不支持同账号调度。','需要整合包，普通外掛不支援同帳號調度。','統合版が必要です。','통합 버전이 필요합니다.'],
  directInfo:['This chat only. MoA shares the current message on risk or every eligible turn. Workers receive task briefs when authorized. Uses subscription quota. Changing models turns both off.','仅本会话，消耗订阅额度。MoA 在有风险时或每个合规回合发送本条消息；委派仅在获准时发送任务说明。更换调度或模型会关闭两项。','僅本對話，消耗訂閱額度。MoA 在有風險時或每個合規回合傳送本則訊息；委派僅在獲准時傳送任務說明。更換調度或模型會關閉兩項。','この会話のみ。MoA はリスク時または対象ターンごとに今回の発言を、委任は許可時に作業指示を送信します。契約枠を消費。変更で両方オフ。','이 대화만 적용됩니다. MoA는 위험 시 또는 매 허용 턴에 현재 메시지를, 위임은 승인 시 작업 설명을 전송합니다. 구독 한도를 사용하며 모델 변경 시 둘 다 꺼집니다.'],
  pick_advisor:['Advisor','顾问','顧問','助言','자문'],pick_research:['Research','检索','檢索','調査','검색'],
  pick_implement:['Implementation','执行','執行','実装','구현'],pick_analyze:['Analysis','分析','分析','分析','분석'],pick_review:['Review','复核','複核','検証','검토'],
  noHistory:["No completed compressions recorded yet", "暂无已完成的压缩记录", "暫無已完成的壓縮記錄", "圧縮の完了記録なし", "완료된 압축 기록 없음"],
  hitRate:["Prepared summary hit rate", "预压缩命中率", "預壓縮命中率", "事前要約の利用率", "사전 요약 적중률"],
  rateInfo:["Reuses / completed compressions in memory. Restart clears counts.", "复用次数 / 已完成的压缩次数。仅统计本次运行，重启后清零。", "重用次數 / 已完成的壓縮次數。僅統計本次執行，重啟後歸零。", "再利用数 / 完了した圧縮数。再起動でリセット。", "재사용 / 완료된 압축. 재시작 시 초기화됩니다."],
  actualModel:["Last summary model", "上次摘要模型", "上次摘要模型", "前回の要約モデル", "최근 요약 모델"],
  verifyAccount:["Same subscription", "同账号核验", "同帳號驗證", "同じ契約の確認", "동일 계정 확인"],
  verifiedRoute:["Verified request binding", "已核对请求绑定", "已核對請求綁定", "リクエストの紐付け確認済み", "요청 연결 확인됨"],
  verifiedReceipt:["Verified account receipt", "账号回执一致", "帳號回執一致", "アカウントの照合済み", "계정 증빙 일치"],
  manualRun:["Last manual compression", "上次压缩：手动", "上次壓縮：手動", "前回：手動", "최근 압축: 수동"],
  autoRun:["Last automatic compression", "上次压缩：自动", "上次壓縮：自動", "前回：自動", "최근 압축: 자동"],
  spliced:["Prepared summary reused", "已复用预压缩摘要", "已重用預壓縮摘要", "事前要約を再利用", "사전 요약 재사용"],
  notSpliced:["Not reused", "未复用", "未重用", "再利用なし", "재사용 안 됨"],
  whyNone:["No prepared summary", "当时没有准备好的摘要", "當時沒有準備好的摘要", "事前要約なし", "준비된 요약 없음"],
  whyWait:["Timed out waiting", "等待摘要超时", "等待摘要逾時", "待機時間超過", "대기 시간 초과"],
  whyFresh:["Fresh summary requested", "本次要求重新生成摘要", "本次要求重新產生摘要", "新規要約が必要", "새 요약 필요"],
  whyMemory:["Memory context changed", "需加入记忆提供的上下文", "需加入記憶提供的上下文", "記憶の反映が必要", "기억 반영 필요"],
  whyWindow:["Conversation no longer matches", "对话范围或内容已变", "對話範圍或內容已變", "会話の範囲や内容が変更", "대화 범위 또는 내용 변경"],
  whyBinding:["Cannot verify the original account binding", "无法核实旧摘要的账号绑定", "無法核實舊摘要的帳號綁定", "元の契約を確認できません", "기존 계정 연결 확인 불가"],
  whySize:["Summary would not save space", "复用后不能节省空间", "重用後無法節省空間", "容量削減なし", "절감 효과 없음"],
  whyFailed:["Preparation failed", "准备摘要失败", "準備摘要失敗", "準備失敗", "준비 실패"],
  whyDiscard:["Preparation interrupted", "准备过程被中断", "準備過程被中斷", "準備中断", "준비 중단"],
  whyDisabled:["Preparation not running", "预压缩未运行", "預壓縮未執行", "事前圧縮なし", "사전 압축 미실행"],
  noEvidence:["Not verified", "暂无核验记录", "暫無驗證記錄", "未確認", "미확인"],
  languageLabel:['Language','语言','語言','言語','언어'],
  modeLabel:["Work mode", "工作方式", "工作方式", "作業モード", "작업 방식"],
  normal:["Standard", "普通模式", "普通模式", "標準", "일반"],
  smart:["Smart · recommended", "智能协作（推荐）", "智慧協作（推薦）", "スマート（推奨）", "스마트 (추천)"],
  deep:["Deep review", "深度协作", "深度協作", "詳細レビュー", "심층 검토"],
  custom:["Custom", "自定义", "自訂", "カスタム", "사용자 지정"],
  normalHelp:["No Toolbox team prompts. Selecting this turns off advisors.", "由主模型处理。选此模式会关闭顾问和分工提示。", "由主模型處理。選此模式會關閉顧問和分工提示。", "顧問と分担の提案をオフにします。", "자문과 분담 안내를 끕니다."],
  smartHelp:["Suggest splitting complex tasks. Extra calls need permission.", "遇到复杂任务才提示分工。额外调用需另行授权。", "遇到複雜任務才提示分工。額外呼叫需另行授權。", "複雑な作業で分担を提案。追加呼び出しには許可が必要です。", "복잡한 작업만 분담을 제안합니다. 추가 호출은 허가가 필요합니다."],
  deepHelp:["Suggest splitting work and checking alternatives. Extra calls need permission.", "提示分工，并要求主模型复核重要决定。额外调用需另行授权。", "提示分工，並要求主模型複核重要決定。額外呼叫需另行授權。", "分担と重要な判断の再確認を提案。追加呼び出しは要許可。", "분담과 중요 결정 재검토를 안내합니다. 추가 호출은 허가가 필요합니다."],
  customHelp:["Choose your own rules under Collaboration.", "按自己的规则工作。可在多模型协作中调整。", "按自己的規則工作。可在多模型協作中調整。", "連携のルールを個別に設定します。", "협업 규칙을 직접 설정하세요."],
  more:["More settings", "更多设置", "更多設定", "その他の設定", "추가 설정"],
  common:["Everyday settings", "常用设置", "常用設定", "基本設定", "기본 설정"],
  partners:["Model collaboration", "多模型协作", "多模型協作", "モデル連携", "모델 협업"],
  memoryGroup:["Memory and compression", "记忆与压缩", "記憶與壓縮", "記憶と圧縮", "기억 및 압축"],
  suggestGroup:["Suggestion options", "下一句建议设置", "下一句建議設定", "入力候補の設定", "제안 설정"],
  usageGroup:["Usage and status", "用量与状态", "用量與狀態", "使用量と状態", "사용량 및 상태"],
  advanced:["Advanced settings", "高级设置", "進階設定", "詳細設定", "고급 설정"],
  noAuto:["Automatic consultation off", "自动咨询未授权，不会自动请顾问", "自動諮詢：未授權", "自動相談：未許可", "자동 자문: 미허용"],
  hasAuto:["Automatic advice authorized · may cost extra", "已授权自动咨询，可能计费", "已授權自動諮詢，可能計費", "自動相談許可済み・課金の可能性あり", "자동 자문 허용 · 요금 발생 가능"],
  localOnly:["Local suggestions", "本地建议", "本機建議", "ローカル候補", "로컬 제안"],
  aiOn:["AI suggestions · may cost extra", "AI 建议可能计费", "AI 建議可能計費", "AI 候補は課金の可能性あり", "AI 제안 요금 발생 가능"],
  noNeo:["Suggestions off", "建议已关闭", "建議已關閉", "候補オフ", "제안 꺼짐"],
  needNeo:["Turn on next prompt above first.", "请先在常用设置中开启下一句建议。", "請先在常用設定中開啟下一句建議。", "先に入力候補を有効にしてください。", "먼저 기본 설정에서 제안을 켜세요."],
  locked:["Account protection is on. See Advanced settings.", "同账号保护已开启，详见高级设置。", "同帳號保護已開啟，詳見進階設定。", "アカウント保護中。詳細設定を確認してください。", "계정 보호 중입니다. 고급 설정을 확인하세요."],
  firstMore:["Send your first message to access more settings.", "发送第一条消息后可打开更多设置。", "傳送第一則訊息後可開啟更多設定。", "最初の送信後に詳細設定が開けます。", "첫 메시지 후 추가 설정을 열 수 있습니다."],
  look:["Appearance · all chats", "界面外观 · 所有对话", "介面外觀 · 所有對話", "外観・全チャット", "모양 · 모든 대화"],
  runtime:['Session activity','会话运行状态','工作階段狀態','セッション状態','세션 상태'],
  needPatch:['Requires the 3.1 integration patch','需要 3.1 或更新版本的集成补丁','需要 3.1 整合修補程式','3.1 統合パッチが必要です','3.1 통합 패치 필요'],
  effort:['Session reasoning','本会话推理','本次推理','推論設定','세션 추론'],
  remaining:['Remaining','剩余时间','剩餘時間','残り時間','남은 시간'],
  workersLive:['Active workers','运行中的委派','執行中的委派','実行中の委任','실행 중인 작업'],
  prepareTime:['Preparation','预压缩','預壓縮','事前圧縮','사전 압축'],
  adopted:['Summaries reused this run','本次运行已复用摘要','本次執行已重用摘要','今回の要約再利用回数','이번 실행의 요약 재사용 횟수'],
  prepElapsed:['Last preparation attempt','上次准备耗时','上次準備耗時','前回の準備時間','최근 준비 시간'],
  manualPath:['To compress now, open Context Usage → Compact conversation in chat.','现在要压缩？回到对话，点「上下文用量」→「压缩对话」。','要立即壓縮，請回到對話，點「上下文用量」→「壓縮對話」。','チャットの「コンテキスト使用状況」→「会話を圧縮」から実行できます。','채팅의 컨텍스트 사용량 → 대화 압축에서 실행하세요.'],
  prepHelp:['Preparing a summary does not shorten the chat. Manual compression can reuse it if it still matches.','准备摘要不算压缩。手动压缩时可复用匹配的摘要。','準備摘要不會縮短對話。手動壓縮時，摘要仍相符才可重用。','準備だけでは会話は短くなりません。手動圧縮時に条件が合えば要約を再利用できます。','준비만으로 대화가 줄어들지 않습니다. 수동 압축 시 조건이 맞으면 요약을 재사용할 수 있습니다.'],
  stockPrep:['This build does not report preparation status. Hermes can still compress chats.','当前版本不提供预压缩状态，仍可使用 Hermes 原生压缩。','目前版本不提供預壓縮狀態，仍可使用 Hermes 原生壓縮。','準備状況は取得できませんが、Hermes の圧縮は利用できます。','준비 상태는 표시되지 않지만 Hermes 압축은 사용할 수 있습니다.'],
  noPrep:['No preparation status for this chat','本会话暂无预压缩状态','本次對話暫無預壓縮狀態','この会話の準備状況は不明です','이 대화의 준비 상태를 확인할 수 없습니다'],
  elapsed:['Last compression','上次压缩耗时','上次壓縮耗時','前回の圧縮時間','최근 압축 시간'],
  phaseIdle:['Idle','等待准备','等待準備','待機中','대기'],phaseReady:['Summary ready','摘要已准备','摘要已準備','要約の準備完了','요약 준비 완료'],
  phaseRunning:['Preparing summary','正在准备摘要','正在準備摘要','要約を準備中','요약 준비 중'],phaseCooldown:['Waiting to retry','稍后重试','稍後重試','再試行待ち','재시도 대기'],
  unavailable:['Unavailable','暂不可用','暫不可用','利用不可','사용 불가'],
  readingWidth:['Chat width','对话宽度','對話寬度','チャット幅','대화 너비'],
  wrapDiff:['Wrap compact diffs','差异自动换行','差異自動換行','差分の折り返し','변경 내용 줄바꿈'],
  manualCache:['Reuse identical manual requests','复用相同问题的答案','重用相同的手動諮詢','同じ手動相談を再利用','동일한 수동 자문 재사용'],
  manualHelp:['Keep the last complete answer in memory for five minutes in this chat.','只在内存中保留本对话上一次完整咨询结果，五分钟后失效。','只在記憶體保留此對話上一次完整諮詢結果，五分鐘後失效。','この会話の最後の完全な回答をメモリに5分間保持します。','이 대화의 마지막 전체 답변을 메모리에 5분간 보관합니다.'],
  strict:['Require verified same-account calls','仅允许已核实的同账号调用','僅允許已核實的同帳號呼叫','確認済み同一アカウントのみ','확인된 동일 계정만 허용'],
  strictInfo:['The SDK cannot attest the account. Turns off Toolbox AI and blocks worker starts, continuations and messages through this hook. Does not pin Hermes itself.','当前 SDK 无法证明账号一致。关闭工具箱 AI，阻止经本钩子新建、续跑子任务和追加消息，不锁定 Hermes 主请求。','目前 SDK 無法證明帳號一致。關閉工具箱 AI，阻止經此掛鉤建立、續跑子任務和追加訊息，不鎖定主請求。','確認不能のため AI と子タスク開始・再開・追加指示を無効化。主要求は固定されません。','확인이 불가능해 AI와 하위 작업 시작, 재개 및 추가 메시지를 차단합니다. 주 요청은 고정하지 않습니다.'],
  moa:['Automatic paired MoA','自动双顾问 MoA','自動雙顧問 MoA','自動二者 MoA','자동 이중 MoA'],
  moaInfo:['Replaces category-only advice on risk matches. Sends the current message to both presets, then gives both opinions to the main model for synthesis. Two possible charges, even on blocked turns. Avoid sensitive chats.','命中风险时改为将当前消息原文发送给两个预设，两个意见交主模型综合。即使本轮被拦截也可能计费两次。敏感会话请勿开启。','命中風險時改將當前訊息原文傳給兩個預設，兩份意見交主模型綜合。即使被攔截也可能計費兩次。敏感對話請勿開啟。','該当時、分類の代わりに現在のメッセージを両方に送り、主モデルが統合します。拒否時も2回課金の可能性。機密情報は不可。','위험 감지 시 현재 메시지 원문을 두 설정으로 보내고 주 모델이 종합합니다. 차단되어도 두 번 과금될 수 있습니다. 민감한 대화에서는 끄세요.'],
  paired:['Two opinions returned','已返回两份意见','已回傳兩份意見','回答 2 件','의견 2개'],
  partial:['One opinion returned','仅返回一份意见','僅回傳一份意見','回答 1 件','의견 1개'],
  quota:['Check session plan limits','查询本次会话额度','查詢本次對話額度','セッションの利用枠を確認','세션 한도 확인'],
  quotaInfo:['Hermes may contact providers. Route snapshot only, not proof of billing identity. Hidden after 60 seconds.','Hermes 可能联网查询服务商。只显示会话路由快照，不能证明扣费账号。60 秒后隐藏。','Hermes 可能連線查詢供應商。只顯示對話路由快照，無法證明扣費帳號。60 秒後隱藏。','提供元に照会する場合があります。経路の参考値で課金先の証明ではありません。60秒後に非表示。','제공사에 조회할 수 있습니다. 경로 참고값이며 결제 계정 증명이 아닙니다. 60초 후 숨깁니다.'],
  quotaMissing:['No verified usage window','暂无可显示的额度窗口','暫無可顯示的額度視窗','使用枠の情報なし','사용 한도 정보 없음'],
  quotaLimited:['Rate limited. Try later.','额度查询受限，请稍后重试。','額度查詢受限，請稍後重試。','利用制限中です。後でお試しください。','요청이 제한되었습니다. 나중에 다시 시도하세요.'],
  stageLog:['Returned roles','已返回的角色','已回傳的角色','完了した役割','반환된 역할'],
  research:['Research','检索','檢索','調査','조사'],
  implement:['Implementation','执行','執行','実装','구현'],
  analyze:['Analysis','分析','分析','分析','분석'],
  reviewRole:['Review','复核','複核','レビュー','검토'],
  adaptive:['Adaptive worker limit','自适应委派上限','自適應委派上限','動的な委任上限','적응형 위임 한도'],
  adaptiveHelp:['Start at 0. After an edit or two consecutive errors: up to 2, or 4 for high risk. Lower manual limits win. No automatic launches.','每轮从 0 开始。修改文件或连续两次出错后上限为 2，高风险为 4。手动上限更低时按手动值，不自动派发。','每輪從 0 開始。修改檔案或連續兩次出錯後上限為 2，高風險為 4。手動上限較低時採用手動值，不自動派發。','初期値 0。変更・連続エラー2回の後は最大2、高リスクは4。手動上限を超えず、自動起動しません。','0부터 시작합니다. 수정 또는 두 번 연속 오류 후 최대 2, 고위험은 4입니다. 수동 한도를 넘거나 자동 실행하지 않습니다.'],
  scopes:['Check parallel write scopes','检查并行写入范围','檢查並行寫入範圍','並列書き込み範囲の確認','병렬 쓰기 범위 확인'],
  scopeHelp:['Block batches with missing or overlapping [writes:…] declarations. Not a sandbox.','缺少 [writes:…] 声明或路径重叠时阻止整批任务。不是文件沙箱。','缺少 [writes:…] 宣告或路徑重疊時阻止整批任務。不是檔案沙箱。','[writes:…] が未指定または重複なら拒否。サンドボックスではありません。','[writes:…] 누락이나 중복 시 일괄 차단합니다. 샌드박스는 아닙니다.'],
  incident:['Check consecutive failures','连续错误检查','連續錯誤檢查','連続エラーの確認','연속 오류 확인'],
  incidentHelp:['After two errors, send only a fixed failure category to the advisor. Shares the one-check limit. Charges may apply.','连续两次出错时，只向顾问发送固定的失败类别。与自动咨询共用每轮一次的上限，可能计费。','連續兩次出錯時，只向顧問傳送固定的失敗類別。與自動諮詢共用每輪一次的上限，可能計費。','2回連続で失敗した場合は固定の分類のみ送信。自動相談と合わせて1ターン1回。課金の可能性あり。','연속 두 번 실패하면 고정된 실패 유형만 전송합니다. 자동 자문 포함 턴당 한 번, 비용 발생 가능.'],
  checkCache:['Reuse checklist choice','复用检查项','重用檢查項','チェック項目を再利用','확인 항목 재사용'],
  cacheHelp:['Reuse the last check for this chat, preset and category for five minutes. No chat text stored.','同一对话、预设和类别下，五分钟内复用上次检查项，不缓存对话原文。','同一對話、預設和類別下，五分鐘內重用上次檢查項，不快取對話原文。','同じ会話・設定・分類なら5分間再利用。会話文は保存しません。','같은 대화와 프리셋, 유형에서 5분간 재사용합니다. 원문은 저장하지 않습니다.'],
  errors:['Repeated errors','连续出错','連續出錯','連続エラー','연속 오류'],
  edit:['File changed','文件已修改','檔案已修改','ファイル変更','파일 수정'],
  restricted:['Local only','仅本地','僅本機','ローカルのみ','로컬 전용'],
  simple:['Initial limit: 0','初始上限：0','初始上限：0','初期上限：0','초기 한도: 0'],
  brief:['Local handoff notes','生成本地交接摘要','本機交接摘要','ローカル引き継ぎ','로컬 인수인계'],
  briefInfo:['Keep filtered question and reply excerpts in memory for 5 minutes, up to four new turns. Review before copying. Not sent or used for model compression.','在内存保留开启后最多四轮问答摘录，每轮五分钟。复制前请核对，不自动发送或替换模型上下文。','在記憶體保留開啟後最多四輪問答摘錄，每輪五分鐘。複製前請核對，不自動傳送或取代模型上下文。','新しい最大4件の問答を各5分間メモリに保持。コピー前に確認してください。送信や履歴の置換はしません。','새 문답 최대 4개를 각각 5분간 메모리에 보관합니다. 복사 전 확인하세요. 전송하거나 기록을 대체하지 않습니다.'],
  showBrief:['View notes','查看摘要','查看摘要','表示','보기'],
  chars:['Characters','字符数','字元數','文字数','문자 수'],
  ghost:['Ghost preview field','灰字预览框','灰字預覽框','ゴースト表示欄','회색 미리보기'],
  presetUpdate:['Overwrite','覆盖保存','覆寫儲存','上書き','덮어쓰기'],
  roles:['Pair roles: A investigates, B reviews','双顾问分工：A 调查，B 复核','雙顧問分工：A 調查，B 複核','A が調査、B がレビュー','A 조사 · B 검토'],
  workerLimit:['Worker slots per turn','每轮委派名额','每輪委派名額','ターンごとの委任枠','턴당 위임 한도'],
  unrestricted:['Auto · host limit','自动 · 沿用 Hermes 上限','自動 · 沿用 Hermes 上限','自動 · Hermes の上限','자동 · Hermes 한도'],
  reserved:['Reserved','已预留','已預留','予約済み','예약됨'],
  slotsHelp:['Counts delegate_task starts and continuations, including failed attempts. Zero blocks both.','按 delegate_task 新建和续跑的任务数计，失败也占名额。0 禁止两者。','按 delegate_task 新建與續跑的任務數計，失敗也佔名額。0 禁止兩者。','開始と再開を失敗分も含めて計上。0 で両方を禁止。','시작과 재개는 실패해도 차감됩니다. 0은 둘 다 차단합니다.'],
  platform:['Which checks are still missing on the other platform?','另一个平台还缺哪些验证？','另一個平台還缺哪些驗證？','別の環境で未確認の項目は？','다른 플랫폼에서 아직 확인하지 않은 항목은 무엇인가요?'],
  prStatus:['Check the PR review status','查一下 PR 审核进度','查一下 PR 審核進度','PR のレビュー状況を確認して','PR 검토 상태를 확인해 주세요'],
  regress:['Run the regression tests','跑一下回归测试','跑一下回歸測試','回帰テストを実行して','회귀 테스트를 실행해 주세요'],
  dispatched:['Background work dispatched; final result unknown','已派发后台任务，最终结果未知','已派發背景工作，最終結果未知','バックグラウンドで開始、結果未確認','백그라운드 작업 시작, 결과 미확인'],
  complete:['Batch returned in full; verify the findings','批次已完整返回，结论待核实','批次已完整回傳，結論待核實','全件返却、内容は要確認','전체 결과 수신, 내용 검증 필요'],
  doctor:['System check','系统检查','系統檢查','システム診断','시스템 점검'],
  retry:['Check again','重新检查','重新檢查','再確認','다시 확인'],
  match:['Desktop and backend match','前后端版本一致','前後端版本一致','前後のバージョンが一致','프런트엔드와 백엔드 버전 일치'],
  mismatch:['Version mismatch. Update both components and restart.','版本不一致，请更新两端并重启。','版本不一致，請更新兩端並重新啟動。','バージョンが異なります。両方を更新して再起動してください。','버전 불일치. 양쪽 모두 업데이트하고 다시 시작하세요.'],
  activity:['Input activity API available','输入活动接口可用','輸入活動介面可用','入力イベント API 利用可','입력 이벤트 API 사용 가능'],
  fallback:['Basic mode: no input events','基础模式：无输入事件','基本模式：無輸入事件','基本モード：入力イベントなし','기본 모드: 입력 이벤트 없음'],
  legacy:['Legacy Neo enabled. Disable it in Manage plugins.','旧版 Neo 已启用，请在插件管理中关闭。','舊版 Neo 已啟用，請在外掛管理中關閉。','旧 Neo が有効です。プラグイン管理で無効にしてください。','이전 Neo가 켜져 있습니다. 플러그인 관리에서 꺼 주세요.'],
  unknown:['Not verified','未核实','未核實','未確認','미확인'],
  backend:['Backend','后端','後端','バックエンド','백엔드'],
  team:['Toolbox','工具箱','工具箱','ツールボックス','도구 상자'],
  quick:["Quick controls", "快捷控制", "快捷控制", "クイック操作", "빠른 설정"],
  layoutEdit:["Customize", "自定义首页", "自訂首頁", "表示を編集", "홈 편집"],
  layoutDone:["Done", "完成", "完成", "完了", "완료"],
  layoutReset:["Reset layout", "恢复默认布局", "恢復預設配置", "配置をリセット", "레이아웃 초기화"],
  layoutHelp:["Star to pin. Drag or use arrows to reorder.", "点星标收藏，拖动或用箭头排序。", "點星號收藏，拖曳或用箭頭排序。", "星で固定。ドラッグか矢印で並べ替え。", "별표로 고정하고 끌거나 화살표로 정렬하세요."],
  expandHome:["Expand shortcuts by default", "默认展开快捷项", "預設展開快捷項目", "ショートカットを展開", "기본으로 바로가기 펼치기"],
  myModes:["My presets", "个人预设", "個人預設", "マイプリセット", "내 프리셋"],
  presetHelp:["Saves local guidance, Neo display and layout only. Permissions, routes and limits stay with the chat.", "只保存本地协作提示、Neo 显示和布局。授权、顾问路线和并行上限不随预设复制。", "只儲存本機協作提示、Neo 顯示與配置。授權、顧問路線與並行上限不複製。", "ローカルのガイド、Neo 表示と配置のみ保存。権限・経路・上限は会話ごとです。", "로컬 안내, Neo 표시 및 배치만 저장합니다. 권한, 경로, 제한은 채팅별로 유지됩니다."],
  presetName:["Preset name", "预设名称", "預設名稱", "プリセット名", "프리셋 이름"],
  presetSave:["Save current", "保存当前设置", "儲存目前設定", "現在の設定を保存", "현재 설정 저장"],
  presetApply:["Apply", "应用", "套用", "適用", "적용"],
  presetCopy:["Duplicate", "复制", "複製", "複製", "복제"],
  presetDelete:["Delete", "删除", "刪除", "削除", "삭제"],
  secondaryRoute:["Second advisor", "第二顾问", "第二顧問", "第2の顧問", "두 번째 자문"],
  pairHelp:["Two distinct presets. Changing order turns off automatic consultation.", "两个顾问使用不同配置。更换顺序会关闭自动咨询。", "兩位顧問使用不同設定。更換順序會關閉自動諮詢。", "別々の設定を使用。順序の変更で自動相談はオフになります。", "서로 다른 설정을 사용합니다. 순서 변경 시 자동 자문이 꺼집니다."],
  moveUp:["Move up", "上移", "上移", "上へ", "위로"],
  moveDown:["Move down", "下移", "下移", "下へ", "아래로"],
  neoKeys:["Tab inserts, Esc dismisses. For the separate preview, focus it first.", "Tab 填入，Esc 忽略。使用独立预览框时先聚焦预览框。", "Tab 填入，Esc 忽略。使用獨立預覽框時先聚焦。", "Tab で挿入、Esc で閉じる。別のプレビューは先に選択します。", "Tab으로 삽입, Esc로 닫기. 별도 미리보기는 먼저 선택하세요."],
  first:['Applies on first send.','首条消息发送时生效。','首則訊息送出時生效。AI 預測保持關閉。','初回送信時に適用。AI 提案はオフのままです。','첫 전송 시 적용됩니다. AI 제안은 꺼져 있습니다.'],
  manual:['Ask manually in Toolbox settings. Charges may apply.','在工具箱设置中手动咨询，可能计费。','在工具箱設定中手動諮詢，可能計費。','設定から手動で相談します。課金の可能性があります。','설정에서 직접 요청합니다. 비용이 발생할 수 있습니다.'],
  typing:['Input diagnostics','输入性能诊断','輸入效能診斷','入力診断','입력 진단'],
  test:['Local typing test','本地输入测试','本機輸入測試','ローカル入力テスト','로컬 입력 테스트'],
  frame:['Input to next frame','输入到下一帧','輸入到下一幀','次のフレームまで','다음 프레임까지'],
  scope:['Only this test field is measured. Text is not stored or sent.','只测下方测试框，不保存或发送文字。','只測下方測試框，不儲存或傳送文字。','この欄だけを計測。文字の保存・送信はしません。','아래 테스트 필드만 측정합니다. 문자를 저장하거나 전송하지 않습니다.'],
  auto:['System','跟随系统','跟隨系統','システム','시스템'],
  session:['This conversation only','仅当前对话','僅目前對話','この会話のみ','현재 대화만'],
  connect:['Open a local chat first.','请先打开本机对话。','請先開啟本機對話。','ローカルの会話を開いてください。','로컬 대화를 먼저 여세요.'],
  neo:['Neo · Next prompt','下一句建议','Neo · 下一句建議','Neo · 次の質問','Neo · 다음 질문'],
  intro:['Local rules after the next reply. Click a suggestion to fill an empty draft. Nothing is sent.','下一次回复后使用本地规则。点击建议只填入空草稿，不会发送。','下一次回覆後使用本機規則。點擊建議只填入空草稿，不會送出。','次の返信からローカルで提案。クリックで空の下書きに挿入し、送信しません。','다음 답변부터 로컬 제안. 클릭하면 빈 초안에만 입력되며 전송되지 않습니다.'],
  ai:['AI suggestions','AI 预测','AI 預測','AI 提案','AI 제안'],
  recent:['Last four turns','最近四轮对话','最近四輪對話','直近4ターン','최근 4개 대화'],
  sharing:['Also send excerpts of your messages and replies to the auxiliary model, starting next turn (5 min). Filtering may miss sensitive details.','从下一轮起，也会向辅助模型发送你和助手的对话节选（5 分钟内）。过滤可能遗漏敏感信息。','從下一輪起，也會向輔助模型傳送你和助手的對話節錄（5 分鐘內）。過濾可能遺漏敏感資訊。','次のターンから5分以内のあなたの発言と返信の抜粋も補助モデルに送信します。機密情報が残る場合があります。','다음 턴부터 5분 이내의 사용자 메시지와 답변 일부도 보조 모델로 전송합니다. 민감한 정보가 남을 수 있습니다.'],
  quiet:['No suggestion this turn','本轮无建议','本輪無建議','今回は提案なし','이번에는 제안 없음'],
  muted:['Paused after two dismissals','已连续忽略两次，暂停同类建议','已連續略過兩次，暫停同類建議','2回閉じたため同種の提案を停止','두 번 닫아 유사 제안 중지'],
  diff:['Show the uncommitted changes','看看还有哪些改动没提交','看看還有哪些變更未提交','未コミットの変更を見せて','커밋하지 않은 변경사항을 보여 주세요'],
  consent:['Automatically sends a filtered reply excerpt to the Hermes auxiliary model. May incur charges. Never sends unsent drafts.','自动把过滤后的回复节选发给 Hermes 辅助模型，可能计费。不发送未提交的草稿。','自動將過濾後的回覆節錄傳給 Hermes 輔助模型，可能計費。不傳送未提交的草稿。','返信の抜粋を Hermes 補助モデルに自動送信します。課金の可能性あり。下書きは送りません。','필터링한 답변 일부를 Hermes 보조 모델에 자동 전송합니다. 비용이 발생할 수 있으며 초안은 전송하지 않습니다.'],
  budget:['Excerpt length','节选字符数','節錄字數','抜粋の文字数','발췌 길이'],
  reuse:['Reuse this turn’s AI suggestion for 5 min','本轮 AI 建议复用 5 分钟','本輪 AI 建議重用 5 分鐘','今回の AI 提案を5分間再利用','이번 AI 제안 5분간 재사용'],
  advisor:['Independent advisor','手动咨询其他 AI','獨立顧問','独立した助言','독립 자문'],
  advisorRoute:['Advisor model preset','顾问模型配置','顧問模型設定','アドバイザーのモデル設定','자문 모델 설정'],
  routeHelp:['Assign models in Hermes auxiliary settings. Switching presets turns off automatic advice.','在 Hermes 辅助模型设置中指定模型。切换配置会关闭自动咨询。','在 Hermes 輔助模型設定中指定模型。切換設定會關閉自動諮詢。','Hermes の補助モデル設定で指定します。切り替えると自動相談はオフになります。','Hermes 보조 모델 설정에서 지정하세요. 변경하면 자동 자문이 꺼집니다.'],
  consult:['Conditional auto-consult','遇到风险自动咨询','條件式自動諮詢','条件付き自動相談','조건부 자동 자문'],
  consultInfo:['On risk matches, send a category only to the selected advisor before the reply. One check per turn. May cost money, even if another plugin blocks the turn.','命中风险时，在回复前仅发送任务类别给所选顾问，每轮最多一次。即使其他插件拦截该轮，也可能计费。','符合風險條件時，在回覆前僅傳送任務類別給所選顧問，每輪最多一次。即使其他外掛攔截也可能計費。','リスク検出時に分類のみを回答前に送信します。各ターン最大1回。他のプラグインが遮断しても課金される場合があります。','위험 감지 시 응답 전에 작업 분류만 전송합니다. 턴당 1회이며 다른 플러그인이 차단해도 비용이 발생할 수 있습니다.'],
  received:['Check suggested','已提供检查建议','已提供檢查建議','確認案を取得','확인 제안 수신'],
  pending:['Consulting…','咨询中…','諮詢中…','相談中…','자문 중…'],
  invalid:['No valid check','无有效建议','無有效建議','有効な提案なし','유효한 제안 없음'],
  duplicate:['Already requested','本轮已请求','本輪已請求','依頼済み','이미 요청함'],
  cancelled:['Cancelled','已取消','已取消','キャンセル済み','취소됨'],
  rollback:['Recovery','回滚恢复','回滾復原','復旧','복구'],
  permissions:['Permissions','权限范围','權限範圍','権限','권한'],
  invariants:['Behavior preservation','行为一致性','行為一致性','動作の維持','동작 일관성'],
  concurrency:['Concurrency','并发安全','並行安全','並行処理','동시성'],
  verification:['Acceptance evidence','验收证据','驗收證據','検証の根拠','검증 근거'],
  caution:['Only the two fields below go to the auxiliary model on click. Charges may apply. Omit secrets.','点击咨询时仅提交下面两项给辅助模型，可能计费。请勿填写敏感信息。','點擊諮詢時僅提交下方兩項給輔助模型，可能計費。請勿填入機密。','下の2項目だけを補助モデルに送ります。課金の可能性あり。機密は入力しないでください。','클릭하면 아래 두 항목만 보조 모델에 전송됩니다. 비용이 발생할 수 있습니다. 기밀은 제외하세요.'],
  question:['Neutral question','中立问题','中立問題','中立的な質問','중립적인 질문'],
  evidence:['Observations, without conclusions','观察证据，不附结论','觀察證據，不附結論','結論を含めない観測結果','결론을 제외한 관찰 결과'],
  ask:['Ask advisor','咨询顾问','諮詢顧問','相談する','자문 요청'],
  askPair:['Ask A and B separately','分别咨询 A 和 B','分別諮詢 A 和 B','A と B に個別に相談','A와 B에 각각 요청'],
  pairInfo:['Both presets receive these fields separately. Two charges may apply, even for the same model.','两个配置将分别收到以上内容。即使模型相同，也可能计费两次。','兩個設定將分別收到以上內容。即使模型相同，也可能計費兩次。','両方に同じ入力を個別に送ります。同じモデルでも2回分の料金が発生する場合があります。','같은 입력을 두 설정에 따로 보냅니다. 모델이 같아도 두 번 과금될 수 있습니다.'],
  delegate:['Delegation guidance','提示 AI 分工处理','提示 AI 分工处理','委任ガイド','위임 지침'],
  autoRisk:['Auto · Risk guidance','识别复杂任务并提示分工','Auto · 風險提示','自動 · リスク案内','자동 · 위험 안내'],
  autoDesc:['Local keyword check, including short continuations. Guidance only; no automatic model call or tool dispatch.','本地关键词检查，包括简短续语。只提供指引，不自动调用模型或委派工具。','本機關鍵詞檢查，包括簡短續語。只提供指引，不自動呼叫模型或委派工具。','短い続きも含めローカルで検査。案内のみでモデルやツールを自動実行しません。','짧은 후속 메시지도 로컬 검사합니다. 안내만 하며 모델이나 도구를 자동 호출하지 않습니다.'],
  unobserved:['Delegation not observed','委派未观察到','未觀察到委派','委任は未観測','위임 관측 안 됨'],
  returned:['Delegation tool returned; outcome not verified','委派工具已返回；效果未核实','委派工具已返回；效果未核實','委任ツールが返却、結果は未確認','위임 도구 반환; 결과 미검증'],
  toolError:['Delegation tool blocked or errored','委派工具被阻止或出错','委派工具遭阻止或出錯','委任ツールがブロックまたはエラー','위임 도구 차단 또는 오류'],
  riskGuidance:['Risk guidance added to last turn','上一轮已加入风险指引','上一輪已加入風險指引','前のターンにリスク案内を追加','이전 턴에 위험 안내 추가'],
  manualGuidance:['Delegation guidance added to last turn','上一轮已加入提示 AI 分工处理','上一輪已加入提示 AI 分工处理','前のターンに委任案内を追加','이전 턴에 위임 안내 추가'],
  noGuidance:['No guidance added to last turn','上一轮未加入指引','上一輪未加入指引','前のターンに案内なし','이전 턴에 안내 없음'],
  guide:['Guide native delegation on independent tasks. Does not enable tools or override models.','提示主模型按任务独立性使用原生委派，不启用额外工具或覆盖模型。','提示主模型依任務獨立性使用原生委派，不啟用額外工具或覆寫模型。','独立した作業の標準委任を案内。ツールやモデルを変更しません。','독립 작업의 기본 위임을 안내합니다. 도구나 모델을 변경하지 않습니다.'],
  failure:['How can I reproduce the failure?','怎样复现这个问题？','怎樣重現這個問題？','どうすれば再現できますか？','어떻게 재현할 수 있나요?'],
  verify:['Which claim is still unverified?','还有哪一点没有验证？','還有哪一點沒有驗證？','未検証の点は何ですか？','검증하지 않은 부분은 무엇인가요?'],
  compare:['Which option best fits the original constraints?','哪个方案最符合原来的限制？','哪個方案最符合原來的限制？','元の条件に最も合う案はどれですか？','원래 조건에 가장 잘 맞는 방안은 무엇인가요?'],
  review:['Can you check the result against the original request?','请按原要求复核结果。','請按原要求複核結果。','元の要件どおりか確認してください。','원래 요구사항에 맞는지 확인해 주세요.'],
  error:['Unavailable. Check permissions and model settings.','暂不可用，请检查授权和模型设置。','暫不可用，請檢查授權和模型設定。','権限とモデル設定を確認してください。','권한과 모델 설정을 확인하세요.'],
  dismiss:['Dismiss','忽略','略過','閉じる','닫기'],
  sample:['Preview a local suggestion','预览本地建议','預覽本機建議','ローカル提案のプレビュー','로컬 제안 미리보기'],
  preview:['Preview','预览','預覽','プレビュー','미리보기'],
  draft:['Draft kept','已保留原草稿','已保留原草稿','下書きを保持','초안 유지'],
  waiting:['Waiting for a completed reply','等待完整回复','等待完整回覆','返信を待っています','답변 대기 중'],
  local:['Local','本地规则','本機規則','ローカル','로컬'],
  fallbackLocal:['Local fallback','本地回退','本機備援','ローカル代替','로컬 대체'],
  usage:['Suggestion activity','建议使用记录','建議使用記錄','提案の利用状況','제안 사용 기록'],
  inserted:['Inserted','填入草稿','填入草稿','挿入','삽입'],
  ignored:['Dismissed','已忽略','已略過','閉じた回数','닫음'],
  pausedCount:['Paused categories','暂停类别','暫停類別','停止中の種類','중지된 유형'],
  resetFeedback:['Reset feedback and resume','清除记录并恢复建议','清除記錄並恢復建議','履歴を消去して再開','기록 지우고 다시 시작'],
  usageNote:['This chat only. Previews are excluded. Inserting a draft does not send it.','只统计本对话，不含预览。填入草稿不代表已发送。','僅統計此對話，不含預覽。填入草稿不代表已送出。','この会話のみ。プレビューは除外。挿入しても送信されません。','이 대화만 집계합니다. 미리보기는 제외하며 삽입해도 전송되지 않습니다.'],
  filtered:['Filtered','已过滤','已過濾','除外済み','필터링됨'],
  cached:['Cached','已复用','已重用','再利用','재사용'],
  used:['Already requested','本轮已请求','本輪已請求','リクエスト済み','이미 요청함']
}
const stack={display:'grid',gap:10,minWidth:0,overflowWrap:'anywhere'}
const muted={color:'var(--ui-text-secondary)',fontSize:12,lineHeight:1.6}
const control={background:'var(--ui-bg-primary)',color:'inherit',border:'1px solid var(--ui-stroke-secondary)',borderRadius:8,padding:'7px 10px',minWidth:0}
const menu={...control,background:'var(--ui-bg-elevated)',color:'var(--ui-base)',colorScheme:'inherit'}
const call=(sid,method,params={})=>host.request(`plugin.${id}.${method}`,{session_id:sid,...params},method==='compare'?35000:20000)
const current=sid=>host.state.focusedSessionId.get()===sid && host.state.connectionId.get()==='local' && host.state.profile.get()==='default' && host.state.focusedSessionProfile.get()==='default'

export default {id,name:'Hermes Toolbox',version,register(ctx){
  const listeners=new Set()
  let state={},language=ctx.storage.get('language','auto'),seq=0,disposed=false
  const widths=['640','768','960']
  const saved=ctx.storage.get('readingWidth','default')
  let width=widths.includes(saved)?saved:'default',wrap=ctx.storage.get('wrapDiff',false)===true
  function Reading(){
    useBox()
    const size=widths.includes(width)?`:root{--portal-column-conversation:${width}px!important;--composer-width:${width}px!important}`:''
    // Never reflow virtualized review rows or file previews.
    const rules=wrap?`[data-slot="file-diff-panel"] > span.border-l-2.whitespace-pre,
      [data-slot="file-diff-panel"] > pre.shiki > code > .line.border-l-2.whitespace-pre {min-width:0;white-space:pre-wrap;overflow-wrap:anywhere}`:''
    return size||rules?h('style',null,size+rules):null
  }
  function update(patch){if(Object.hasOwn(patch,'proposal')&&patch.proposal!==state.proposal)patch.ready=null;state={...state,...patch};for(const fn of listeners)fn(state)}
  function useBox(){
    const [value,set]=useState(state)
    useEffect(()=>{listeners.add(set);set(state);return ()=>listeners.delete(set)},[])
    const {locale}=useI18n()
    const lang=language==='auto'?locale:language
    const idx=Math.max(0,locales.indexOf(lang))
    return [value,key=>labels[key]?.[idx] || key]
  }
  const dismissed=new Map()
  const kind=p=>p.hint?'ai:'+p.category:p.intent
  const paused=(sid,p)=>dismissed.get(sid)?.streak.get(kind(p))>=2
  function origin(p){
    if(p.sample)return 'preview'
    if(p.hint)return 'ai'
    if(!p.intent)return null
    return p.status==='local'?'local':'fallbackLocal'
  }
  function summary(sid){
    const row=dismissed.get(sid)
    return {inserted:row?.inserted||0,ignored:row?.ignored||0,
      paused:row?[...row.streak.values()].filter(n=>n>=2).length:0}
  }
  function reset(sid){dismissed.delete(sid)}
  function feedback(sid,p,accepted){
    if(p.sample || !current(sid) || p!==state.proposal)return
    if(!dismissed.has(sid)){
      if(dismissed.size>=64)dismissed.delete(dismissed.keys().next().value)
      dismissed.set(sid,{inserted:0,ignored:0,streak:new Map()})
    }
    const row=dismissed.get(sid),key=kind(p)
    row[accepted?'inserted':'ignored']++
    row.streak.set(key,accepted?0:(row.streak.get(key)||0)+1)
  }
  async function refresh(){
    const sid=host.state.focusedSessionId.get(), ticket=++seq
    update({sid,cfg:null,notice:null,proposal:null,error:false,saving:false})
    if (!sid || !current(sid) || host.state.gateway.get()!=='open')return
    try {
      const cfg=await call(sid,'settings')
      if(!disposed && ticket===seq && current(sid))update({cfg:cfg?.available?cfg:null,error:!cfg?.available})
    }catch{if(ticket===seq)update({error:true})}
  }
  async function save(name,value){
    const {sid}=state
    if(state.saving || !current(sid))return
    const ticket=++seq
    update({saving:true,error:false,proposal:null,notice:null})
    try{
      const cfg=await call(sid,'settings',['consult','incident','moa'].includes(name)&&value?{name,value,expectedRoute:state.cfg.advisorRoute}:{name,value})
      if((name==='neo'||name==='preset') && cfg?.neo===false)reset(sid)
      if(ticket===seq && current(sid)){
        const ok=cfg?.available&&(name==='preset'?Object.entries(value).every(([k,v])=>cfg[k]===v):cfg[name]===value)
        update({cfg:cfg?.available?cfg:state.cfg,saving:false,error:!ok})
        return ok
      }
    }catch{if(ticket===seq)update({saving:false,error:true})}
  }
  let draft,adopting=false,draftEpoch=0
  // A browser history entry can change even if both drafts have null IDs.
  // Observe only its opaque key, never URLs, history state or host markup.
  const entries=window.navigation
  function scope(){
    const s=host.state,owner=s.focusedSessionOwner.get()
    if(s.focusedSessionId.get() || s.focusedStoredSessionId.get() || s.connectionId.get()!=='local' ||
       s.profile.get()!=='default' || s.gateway.get()!=='open' ||
       (owner && (owner.connectionId!=='local'||owner.profile!=='default')))return null
    return JSON.stringify([s.cwd.get(),draftEpoch,entries?.currentEntry?.key])
  }
  async function prepare(input){
    const d=draft
    if(!d || d.key!==scope())return input
    // Session creation can publish the pre-hook defaults before the first turn seeds them.
    if(!d.values){adopting=true;return input}
    const original=input.userText??input.text,settings=d.values
    try{
      if(!input.text.startsWith(original))throw Error()
      const {ticket}=await host.request(`plugin.${id}.draft`,{settings},4000)
      if(disposed||d!==draft||settings!==d.values||d.key!==scope()||!/^[a-f0-9]{48}$/.test(ticket))throw Error()
      adopting=true
      return {...input,userText:original,text:input.text+'\n\n[toolbox:'+ticket+']'}
    }catch{host.notify({kind:'error',message:d.error});return null}
  }
  const recommended={mode:'smart',auto:true,delegate:false,advisor:false,neo:true,depth:'auto'}
  const button=(label,action,props={})=>h('button',{type:'button',style:control,onClick:action,...props},label)
  const modes=['normal','deep','rigorous','auto']
  function Depth({cfg,t,change,saving}){
    const active=cfg.depth||'normal'
    return h('div',{style:{...stack,gap:6}},h('strong',null,t('depthTitle')),
      h('div',{role:'group','aria-label':t('depthTitle'),style:{display:'grid',gridTemplateColumns:'repeat(4,minmax(0,1fr))',gap:5}},
        modes.map(k=>button(t('depth_'+k),()=>change('depth',k),{key:k,'data-depth':k,'aria-pressed':active===k,
          disabled:saving||!cfg.depth,style:{...control,padding:'8px 2px',fontWeight:k===active?650:400,
            background:k===active?'var(--ui-bg-secondary)':'transparent',borderColor:k===active?'currentColor':'var(--ui-stroke-secondary)'}}))),
      h('small',{'aria-live':'polite',style:muted},t('why_'+active)))
  }
  function Modes({cfg,t,change,saving}){
    const model=useValue(host.state.model)
    const mode=cfg?.mode||'normal'
    return h('div',{style:stack},
      h('label',{style:{...stack,gap:5}},t('modeLabel'),
        h('select',{'data-toolbox-mode':'',style:{...menu,width:'100%'},value:mode,disabled:saving,onChange:e=>change('mode',e.target.value)},
          ['normal','smart','deep','custom'].map(v=>h('option',{key:v,value:v,style:menu,disabled:cfg?.strict&&v!=='custom'},t(v))))),
      h('small',{style:muted},t(cfg?.strict?'locked':mode+'Help')),
      h('small',{'data-toolbox-status':'',role:'status',style:{...muted,overflowWrap:'anywhere'}},
        [model,t(cfg?.consult||directOn(cfg,'council')?'hasAuto':'noAuto')].filter(Boolean).join(' · ')))
  }
  function Group({name,t,children,lazy}){
    const [expanded,setExpanded]=useState(false)
    return h('details',{'data-toolbox-group':name,onToggle:lazy?e=>setExpanded(e.currentTarget.open):undefined,style:{borderTop:'1px solid var(--ui-stroke-secondary)',paddingTop:6,minWidth:0}},
      h('summary',{style:{cursor:'pointer',fontWeight:600,padding:'8px 0'}},t(name)),
      h('div',{style:{...stack,padding:'6px 0 12px'}},expanded&&lazy,children))
  }
  const shortcuts=['neo','delegate','workerLimit','advisor','advisorRoute','secondaryRoute','consult','moa','incident','checkCache','manualCache','auto','adaptive','scopes','ghost','ai','recent','reuse','brief']
  const localKeys=['neo','ghost','auto','delegate']
  const defaults={order:shortcuts,pins:['neo','delegate','workerLimit'],expanded:true}
  function layout(raw){
    const list=v=>Array.isArray(v)?[...new Set(v.filter(k=>shortcuts.includes(k)))]:[]
    return {order:[...new Set([...list(raw?.order),...shortcuts])],
      pins:Array.isArray(raw?.pins)?list(raw.pins):defaults.pins,expanded:raw?.expanded!==false}
  }
  const enabledDot=(k,working)=>h('span',{'data-enabled-dot':k,'data-toolbox-working':working?'yes':'no','aria-hidden':true,style:{display:'inline-block',width:7,height:7,flexShrink:0,borderRadius:'50%',backgroundColor:'#16a34a',marginInlineStart:5,verticalAlign:'middle'}})
  const pulseCss=`@keyframes toolboxBreathe34{0%,100%{opacity:1}50%{opacity:.42}}
    @media (prefers-reduced-motion:no-preference){[data-toolbox-working="yes"]{animation:toolboxBreathe34 2.2s ease-in-out infinite}}`
  const directOn=(cfg,k)=>cfg?.directReady&&!cfg.strict&&['smart','always'].includes(cfg[k])
  function Tools({sid,cfg,t,change,saving,error,activity}){
    const anchor=useRef(null)
    const [page,tab]=useState('quick'),[edit,editing]=useState(false),[name,rename]=useState('')
    const [home,setHome]=useState(()=>layout(ctx.storage.get('home34',defaults)))
    const [presets,setPresets]=useState(()=>{
      const saved=ctx.storage.get('presets34',[])
      return Array.isArray(saved)?saved.filter(p=>typeof p?.name==='string'&&localKeys.every(k=>typeof p.values?.[k]==='boolean')).slice(0,16):[]
    })
    useEffect(()=>{anchor.current?.scrollIntoView({block:'nearest'})},[page,edit])
    const busy=useValue(host.state.busy),model=useValue(host.state.model)
    const [last,setLast]=useState(null)
    useEffect(()=>{
      if(page!=='partners')return
      let live=true
      call(sid,'collaboration').then(r=>{if(live&&current(sid))setLast(r)}).catch(()=>{if(live)setLast(null)})
      return ()=>{live=false}
    },[sid,page,busy])
    const title=k=>t(k==='auto'?'autoRisk':k)
    function persist(next){const clean=layout(next);ctx.storage.set('home34',clean);setHome(clean)}
    function store(next){ctx.storage.set('presets34',next);setPresets(next)}
    function move(key,to){
      const order=home.order.slice(),from=order.indexOf(key)
      if(from<0||to<0||to>=order.length)return
      order.splice(to,0,...order.splice(from,1));persist({...home,order})
    }
    const line={display:'flex',gap:6,alignItems:'center',flexWrap:'wrap'}
    const disabled=saving||cfg.strict
    const capture=name=>({name,values:Object.fromEntries(localKeys.map(k=>[k,!!cfg[k]])),home})
    const savePreset=()=>{
      const key=name.trim()
      if(!key||presets.length>=16||presets.some(p=>p.name===key))return
      store([...presets,capture(key)]);rename('')
    }
    function copy(p){
      let i=2,key
      do{key=p.name.slice(0,24)+' ('+(i++)+')'}while(presets.some(item=>item.name===key))
      store([...presets,{...p,name:key}])
    }
    const profiles=h('details',{'data-presets':'',style:control},
      h('summary',{style:{cursor:'pointer'}},t('myModes')+' · '+presets.length),
      h('div',{style:{...stack,paddingTop:8}},h('small',{style:muted},t('presetHelp')),
        presets.map(p=>h('div',{key:p.name,style:line},h('span',{style:{flex:1,minWidth:60}},p.name),
          button(t('presetApply'),async()=>{if(await change('preset',Object.fromEntries(localKeys.map(k=>[k,p.values[k]]))))persist(p.home)},{'data-apply':'',disabled}),
          button(t('presetUpdate'),()=>store(presets.map(row=>row===p?capture(p.name):row)),{'data-update':'',disabled}),
          button(t('presetCopy'),()=>copy(p),{'data-copy':'',disabled:presets.length>=16}),
          button(t('presetDelete'),()=>store(presets.filter(row=>row!==p)),{'data-remove':''}))),
        h('div',{style:line},h('input',{'data-name':'',style:{...control,flex:1},placeholder:t('presetName'),'aria-label':t('presetName'),maxLength:32,value:name,onChange:e=>rename(e.target.value)}),
          button(t('presetSave'),savePreset,{'data-save':'',disabled:disabled||!name.trim()||presets.length>=16||presets.some(p=>p.name===name.trim())}))))
    const editor=()=>h('div',{style:stack},h('small',{style:muted},t('layoutHelp')),
      h(ToggleRow,{wide:true,label:t('expandHome'),checked:home.expanded,onChange:expanded=>persist({...home,expanded})}),
      home.order.map((k,i)=>{
        const pinned=home.pins.includes(k)
        return h('div',{key:k,style:line,draggable:true,onDragStart:e=>e.dataTransfer.setData('application/x-toolbox',k),
          onDragOver:e=>e.preventDefault(),onDrop:e=>{e.preventDefault();move(e.dataTransfer.getData('application/x-toolbox'),i)}},
          button(pinned?'★':'☆',()=>persist({...home,pins:pinned?home.pins.filter(v=>v!==k):home.pins.concat(k)}),
            {'data-pin':k,'aria-label':title(k),'aria-pressed':pinned}),
          h('span',{style:{flex:1,cursor:'grab'}},title(k)),
          button('↑',()=>move(k,i-1),{'aria-label':t('moveUp')+' '+title(k),disabled:!i}),
          button('↓',()=>move(k,i+1),{'aria-label':t('moveDown')+' '+title(k),disabled:i===home.order.length-1}))
      }),button(t('layoutReset'),()=>persist(defaults)))
    function depthPicker(){
      const summary=modes.includes(last?.depth)&&[t('depthLast')+' · '+t('depth_'+last.depth),
        last.recheck?t('retest_'+last.recheck):last.depthChecks?.includes('edit')&&t('depthEdit'),
        last.depthChecks?.includes('counterexample')?t('depthCounter'):last.depthChecks?.includes('retry')&&t('depthRetry')].filter(Boolean).join(' · ')
      return h('div',{style:stack},h(Depth,{cfg,t,change,saving}),
        h('small',{style:muted},t('depthNote')),
        summary&&h('small',{style:muted},summary))
    }
    function directChoice(k){
      const opts=k==='routing'?['smart','main','custom']:['off','smart','always']
      return h('label',{key:k,style:{...line,justifyContent:'space-between'}},h('span',null,t(k),k!=='routing'&&directOn(cfg,k)&&enabledDot(k,activity[k])),
        h('select',{'data-direct':k,style:menu,value:cfg[k],disabled:disabled||!cfg.directReady,onChange:e=>change(k,e.target.value)},
          opts.map(v=>h('option',{key:v,value:v},t('direct'+v[0].toUpperCase()+v.slice(1))))))
    }
    const hints={auto:'autoDesc',delegate:'guide',adaptive:'adaptiveHelp',scopes:'scopeHelp',consult:cfg.moa?'moaInfo':'consultInfo',moa:'moaInfo',incident:'incidentHelp',checkCache:'cacheHelp',manualCache:'manualHelp',ai:'consent',recent:'sharing',ghost:'neo',brief:'briefInfo'}
    const requires={consult:'advisor',manualCache:'advisor',moa:'consult',incident:'consult',checkCache:'consult',ghost:'neo',ai:'neo',recent:'ai',reuse:'ai'}
    function setting(k){
      const wrap=(...children)=>h('div',{key:k,'data-setting':k,style:{...stack,gap:4}},...children)
      if(k==='workerLimit')return wrap(h('label',{style:{...line,justifyContent:'space-between'}},title(k),
        h('select',{style:menu,value:cfg[k],disabled,onChange:e=>change(k,Number(e.target.value))},
          [-1,0,1,2,4,8].map(n=>h('option',{value:n,key:n},n<0?t('unrestricted'):n)))))
      if(k==='advisorRoute'||k==='secondaryRoute'){
        const swap=v=>v==='default'?'alternate':'default',second=k==='secondaryRoute'
        return wrap(h('label',{style:{...line,justifyContent:'space-between'}},title(k),
          h('select',{style:menu,disabled,value:second?swap(cfg.advisorRoute):cfg.advisorRoute,
            onChange:e=>change('advisorRoute',second?swap(e.target.value):e.target.value)},
            h('option',{value:'default'},'Toolbox · Advisor'),h('option',{value:'alternate'},'Toolbox · Advisor B'))),
          h('small',{style:muted},t(second?'pairHelp':'routeHelp')))
      }
      const needs=requires[k]&&!cfg[requires[k]],locked=cfg.strict&&!['neo','ghost','brief','reuse'].includes(k)
      return wrap(h(ToggleRow,{wide:true,label:title(k),checked:!!cfg[k],disabled:saving||!!needs||locked,
        description:needs?'↳ '+title(requires[k]):hints[k]&&(page!=='quick'||['consult','moa','incident','recent','ai'].includes(k))?t(hints[k]):undefined,onChange:v=>change(k,v)}),
        k==='neo'&&cfg.neo&&h('small',{style:muted},t(cfg.ai?'aiOn':'localOnly')))
    }
    return h('div',{style:stack},
      h('div',{ref:anchor,style:{height:0}}),
      h('div',{style:{display:'grid',gridTemplateColumns:'repeat(3,minmax(0,1fr))',gap:4,position:'sticky',top:0,zIndex:1,background:'var(--ui-bg-elevated)',paddingBlock:5}},
        ['quick','partners','runtime'].map(k=>button(t(k),()=>{tab(k);editing(false)},
          {key:k,'data-page':k,'aria-pressed':page===k,style:{...control,padding:'8px 3px',fontWeight:page===k?650:400,
            background:page===k?'var(--ui-bg-secondary)':'transparent',borderColor:page===k?'currentColor':'transparent'}}))),
      error&&h('small',{role:'alert'},t('error')),
      page==='quick'?h('div',{style:stack},h(Depth,{cfg,t,change,saving}),h(Modes,{cfg,t,change,saving}),
        edit?editor():h('details',{key:String(home.expanded),open:home.expanded},h('summary',{style:{cursor:'pointer'}},t('common')),
          h('div',{style:{...stack,paddingTop:8}},home.order.filter(k=>home.pins.includes(k)).map(setting))),
        button(t(edit?'layoutDone':'layoutEdit'),()=>editing(!edit),{'data-edit':''}),profiles):
      page==='partners'?h('div',{style:stack},depthPicker(),cfg.strict&&h('small',null,t('locked')),
        h('details',{'data-depth-options':''},h('summary',{style:{cursor:'pointer',paddingBlock:6}},t('depthOptions')),
        h('div',{style:stack},
        h('small',{style:muted},t(cfg.directReady?'directInfo':'directStock')),
        ['council','dispatch','routing'].map(directChoice),
        cfg.routing==='custom'&&['pick_advisor','pick_research','pick_implement','pick_analyze','pick_review'].map(k=>
          h('label',{key:k+cfg[k],style:{...line,justifyContent:'space-between'}},t(k),h('input',{style:{...menu,minWidth:0,width:'62%'},disabled:disabled||!cfg.directReady,
            defaultValue:cfg[k],placeholder:'smart / main / model ID',maxLength:80,onKeyDown:e=>{if(e.key==='Enter'){e.preventDefault();e.currentTarget.blur()}},
            onBlur:e=>{const v=e.target.value.trim()||'smart';if(v!==cfg[k])change(k,v)}}))),
        setting('workerLimit'))),
        h('small',{style:muted},['council','dispatch'].map(k=>t(k)+' · '+t('direct'+(directOn(cfg,k)?cfg[k]==='always'?'Always':'Smart':'Off'))).join(' / ')),
        h('details',null,h('summary',{style:{cursor:'pointer'}},t('directMore')),
          h('div',{style:{...stack,paddingTop:8}},shortcuts.filter(k=>!['workerLimit','neo'].includes(k)).map(setting)))):
        h('div',{style:stack},h('strong',null,model),h(Runtime,{sid,t,busy,expanded:true})))
  }
  function Team(){
    const [box,t]=useBox(),sid=useValue(host.state.focusedSessionId)
    const busy=useValue(host.state.busy),gateway=useValue(host.state.gateway)
    const [live,setLive]=useState(null)
    const council=box.sid===sid&&directOn(box.cfg,'council'),dispatch=box.sid===sid&&directOn(box.cfg,'dispatch')
    useEffect(()=>{
      if(!sid||gateway!=='open'||(!council&&!dispatch)){setLive(null);return}
      let cancelled=false,timer
      async function check(){
        let status
        try{status=await host.request('session.toolbox_status',{session_id:sid},2500)}catch{}
        if(cancelled||!current(sid))return
        const valid=status?.protocol===1
        const a=valid&&status.advising===true,w=valid&&Array.isArray(status.workers)&&status.workers.some(x=>x.state==='running')
        setLive(prev=>prev?.sid===sid&&prev.a===a&&prev.w===w?prev:{sid,a,w})
        if(busy||w||a)timer=setTimeout(check,valid?950:2500)
      }
      check()
      return ()=>{cancelled=true;clearTimeout(timer)}
    },[sid,council,dispatch,busy,gateway])
    const activity={council:council&&live?.sid===sid&&live?.a,dispatch:dispatch&&live?.sid===sid&&live?.w}
    useValue(host.state.focusedStoredSessionId);useValue(host.state.model);useValue(host.state.cwd)
    const [opened,setOpened]=useState(false)
    const key=scope()
    useEffect(()=>{
      if(!key)return
      if(draft?.key!==key)draft={key,views:0}
      const d=draft;d.views++
      return ()=>{if(!--d.views && draft===d)draft=undefined}
    },[key])
    if(sid ? (!current(sid)||box.sid!==sid||!box.cfg) : !key)return null
    const cfg=sid?box.cfg:(draft?.key===key&&draft.values)||recommended
    function change(name,value){
      if(sid)return save(name,value)
      if(!draft||draft.key!==key||scope()!==key)return
      const settings=name==='mode'&&value!=='custom'?{auto:value!=='normal',delegate:value==='deep',advisor:false}:{}
      draft.values={...recommended,...draft.values,...settings,[name]:value};draft.error=t('error');update({})
    }
    const row=(name,desc)=>h(ToggleRow,{wide:true,label:t(name),description:desc?t(desc):undefined,
      checked:!!cfg?.[name],disabled:!!box.saving,onChange:v=>change(name,v)})
    return h(Popover,{modal:true,open:opened,onOpenChange:setOpened},h(PopoverTrigger,{asChild:true},h(Button,{
      size:'sm',variant:'ghost',type:'button','data-toolbox-trigger':'','aria-label':t('team'),title:t('team'),
      style:{position:'relative',width:32,height:32,flexShrink:0,padding:0,borderRadius:8,
        background:opened?'var(--ui-bg-secondary)':undefined}},
      h('svg',{'aria-hidden':true,viewBox:'0 0 24 24',fill:'none',stroke:'currentColor',strokeWidth:1.8,
        strokeLinecap:'round',strokeLinejoin:'round',style:{width:18,height:18}},
        h('rect',{x:2,y:7,width:20,height:14,rx:2.5}),
        h('path',{d:'M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M2 13h5m3 0h4m3 0h5M8.5 11.5v3m7-3v3'})),
      (council||dispatch)&&h('span',{style:{position:'absolute',top:1,right:1,lineHeight:0}},enabledDot('team',activity.council||activity.dispatch)))),
      h('style',null,pulseCss),
      h(PopoverContent,{'data-toolbox-controls':'',side:'top',style:{...stack,width:'min(420px,90vw)',padding:'0 12px 12px',maxHeight:'min(76vh,650px)',overflowY:'auto'}},
        !sid&&h(Depth,{cfg,t,change,saving:box.saving}),
        sid?h(Tools,{key:sid,sid,cfg,t,change,saving:box.saving,error:box.error,activity}):h(Modes,{cfg,t,change,saving:box.saving}),
        !sid&&row('neo'),
        !sid&&cfg?.mode==='custom'&&h('div',{style:stack},row('advisor','manual'),row('delegate','guide')),
        !sid?h('small',{style:muted},t('first')+' '+t('firstMore')):
          h(Button,{size:'sm',variant:'ghost',type:'button',onClick:()=>{setOpened(false);host.navigate(sdk.pluginSettingsHref(id,'settings'))}},t('more'))))
  }
  function Advisor({sid,t}){
    const [q,setQ]=useState(''),[facts,setFacts]=useState(''),[answer,setAnswer]=useState(''),[working,setWorking]=useState(false)
    const lock=useRef(false)
    async function ask(pair){
      if(lock.current || !current(sid) || !state.cfg?.advisor)return
      lock.current=true;setWorking(true);setAnswer('')
      try{
        const r=await call(sid,pair?'compare':'advise',{question:q,evidence:facts})
        const format=v=>v?.answer?[v.cached?t('cached'):null,v.model,v.answer].filter(Boolean).join('\n'):t('error')
        if(current(sid))setAnswer(pair&&Array.isArray(r?.opinions)?r.opinions.map((v,i)=>`${i?'B':'A'} · ${format(v)}`).join('\n\n'):format(r))
      }
      catch{setAnswer(t('error'))}finally{lock.current=false;setWorking(false)}
    }
    return h('div',{style:stack},h('small',{style:muted},t('caution')),
      ...[[q,setQ,'question'],[facts,setFacts,'evidence']].map(([value,set,key])=>h('textarea',{key,style:control,'aria-label':t(key),placeholder:t(key),maxLength:2048,disabled:working,value,onChange:e=>{set(e.target.value);setAnswer('')}})),
      h('button',{style:control,disabled:working||!q.trim()||!facts.trim(),onClick:()=>ask(false)},working?'…':t('ask')),
      h('small',{style:muted},t('pairInfo')),
      h('button',{style:control,disabled:working||!q.trim()||!facts.trim(),onClick:()=>ask(true)},t('askPair')),
      answer && h('div',{role:'status',style:{whiteSpace:'pre-wrap'}},answer))
  }
  function Typing({t}){
    const [samples,set]=useState([]), frames=useRef(new Set())
    useEffect(()=>()=>{for(const token of frames.current)cancelAnimationFrame(token);frames.current.clear()},[])
    function input(event){
      const start=event.timeStamp
      const token=requestAnimationFrame(()=>{
        frames.current.delete(token)
        const delta=Math.max(0,Math.round(performance.now()-start))
        set(prev=>[...prev.slice(-119),delta])
      })
      frames.current.add(token)
    }
    const sorted=[...samples].sort((a,b)=>a-b)
    const percentile=p=>sorted[Math.ceil(p*sorted.length)-1]
    return h('div',{style:stack},h('input',{style:control,'aria-label':t('test'),placeholder:t('test'),autoComplete:'off',spellCheck:false,onInput:input}),
      h('small',{style:muted},t('frame')+' · '+sorted.length+(sorted.length?` · P50 ${percentile(.5)} ms · P95 ${percentile(.95)} ms`:'')))
  }
  function Doctor({t,sid,cfg,saving}){
    const [agent,setAgent]=useState(null),[run,setRun]=useState(0)
    const [backend,setBackend]=useState(null),[opened,setOpened]=useState(false)
    const decisions=useValue(host.pluginDecisions)
    useEffect(()=>{
      let live=true
      setAgent(null);setBackend(null)
      if(!opened || !sid || !current(sid) || host.state.gateway.get()!=='open')return
      call(sid,'settings').then(result=>{
        if(live && current(sid) && result?.available)setBackend(result.toolbox_version)
      }).catch(()=>{})
      host.status().then(info=>{
        if(live && current(sid))setAgent(info?.version)
      }).catch(()=>{})
      return ()=>{live=false}
    },[sid,!!cfg,opened,run])
    return h('details',{'data-toolbox-doctor':'',style:control,onToggle:e=>setOpened(e.currentTarget.open)},
      h('summary',{style:{cursor:'pointer'}},t('doctor')),
      h('div',{style:{...stack,...muted,paddingTop:8}},
        h('div',null,`Hermes ${agent||t('unknown')} · Toolbox ${version} · ${t('backend')} ${backend||t('unknown')}`),
        h('div',{role:'status'},!backend?t('unknown'):backend===version?t('match'):t('mismatch')),
        h('div',null,'Neo · ',t(overlay?'activity':'fallback')),
        decisions['neo-next-prompt']===true && h('strong',null,t('legacy')),
        h('button',{style:control,disabled:saving,onClick:()=>setRun(n=>n+1)},t('retry'))))
  }
  function Brief({sid,t}){
    const [note,setNote]=useState(null),request=useRef(0)
    useEffect(()=>()=>{request.current++},[])
    useEffect(()=>{
      if(!note?.text)return
      const timer=setTimeout(()=>setNote(null),note.ttl*1000)
      return ()=>clearTimeout(timer)
    },[note])
    async function show(){
      if(!current(sid))return
      const ticket=++request.current
      try{
        const r=await call(sid,'brief')
        if(ticket===request.current&&current(sid)&&state.cfg?.brief)setNote(r?.ttl>0?r:{})
      }catch{if(ticket===request.current)setNote({})}
    }
    return h('div',{style:stack},h('button',{style:control,onClick:show},t('showBrief')),
      note&&(note.text?h('div',{style:stack},h('small',null,`${t('chars')} ${note.source} → ${Array.from(note.text).length}`),
        h('textarea',{style:control,readOnly:true,rows:6,value:note.text,'aria-label':t('brief')})):h('small',null,t('waiting'))))
  }
  function quotaLines(value){
    if(!Array.isArray(value?.lines)||quotaDelay(value))return []
    // Hermes also returns free-form details and per-model shares. Neither is a limit.
    const windows=new Map()
    for(const line of value.lines){
      if(typeof line!=='string'||line.length>240||/[\x00-\x1f]/.test(line))continue
      const [summary,detail='']=line.split(' • ',2)
      const match=/^(Session|Weekly|Current session|Current week|Opus week|Sonnet week|5h|7d): (?:(\d{1,3})% remaining \((\d{1,3})% used\)|(\d{1,3})% used)$/.exec(summary)
      if(!match)continue
      const [,label,left,spent,only]=match
      const valid=only!==undefined?Number(only)<=100:Number(left)+Number(spent)===100
      windows.set(label,valid&&!windows.has(label)&&!/^resets now\b/.test(detail)?summary:null)
    }
    return [...windows.values()].filter(Boolean)
  }
  function quotaDelay(value){
    if(!Array.isArray(value?.lines))return 0
    const notice=value.lines.find(line=>typeof line==='string'&&line.startsWith('Unavailable: Rate limited;'))
    if(!notice)return 0
    // Hermes rounds down to the last unit. Wait one extra unit; ignore the wall-clock stamp.
    const match=/^Unavailable: Rate limited; retry after in (?:(\d{1,3})d (\d{1,2})h|(?:(\d{1,2})h )?(\d{1,2})m) \(/.exec(notice)
    if(!match)return 120000
    const minutes=match[1]?(Number(match[1])*24+Number(match[2])+1)*60:Number(match[3]||0)*60+Number(match[4])+1
    return Math.min(minutes*60000,2147483647)
  }
  function Quota({sid,t}){
    const model=useValue(host.state.model),gateway=useValue(host.state.gateway)
    const until=useRef(0)
    const [snapshot,setSnapshot]=useState(null),seq=useRef(0)
    useEffect(()=>{until.current=0;setSnapshot(null);return ()=>{seq.current++}},[sid,model,gateway])
    useEffect(()=>{
      if(!snapshot?.expires)return
      const timer=setTimeout(()=>setSnapshot(null),Math.max(0,snapshot.expires-Date.now()))
      return ()=>clearTimeout(timer)
    },[snapshot])
    async function refreshLimits(){
      if(!current(sid)||gateway!=='open'||until.current>Date.now())return
      until.current=Infinity
      const ticket=++seq.current
      setSnapshot({loading:true,model})
      let lines=[],delay=0
      try{
        const value=await host.request('session.account_usage',{session_id:sid},25000)
        delay=quotaDelay(value)
        lines=quotaLines(value)
      }catch{}
      if(ticket!==seq.current)return
      until.current=Date.now()+(delay||60000)
      if(current(sid)&&host.state.model.get()===model)setSnapshot({model,lines,delay,expires:until.current})
      else {until.current=0;setSnapshot(null)}
    }
    return h('div',{style:stack},h('button',{style:control,disabled:gateway!=='open'||!!snapshot?.loading||snapshot?.expires>Date.now(),onClick:refreshLimits},t('quota')),
      h('small',{style:muted},t('quotaInfo')),
      snapshot?.model===model&&snapshot?.lines&&snapshot.expires>Date.now()&&h('small',{role:'status',style:{whiteSpace:'pre-wrap'}},snapshot.lines.join('\n')||t(snapshot.delay?'quotaLimited':'quotaMissing')))
  }
  function CompressionReport({data,t}){
    const {committed,hits,source,account,miss,summary_model}=data
    if(!Number.isSafeInteger(committed)||!Number.isSafeInteger(hits)||hits<0||hits>committed)return null
    const card={'data-compression-report':'',style:{...stack,gap:5}}
    if(!committed)return h('small',{...card,style:muted},t('noHistory'))
    const reasons={none:'whyNone',wait:'whyWait',fresh:'whyFresh',memory:'whyMemory',window:'whyWindow',
      binding:'whyBinding',size:'whySize',failed:'whyFailed',discard:'whyDiscard',disabled:'whyDisabled'}
    const proof=account==='bound'?'verifiedRoute':account==='receipt'?'verifiedReceipt':'noEvidence'
    const pct=Number((hits/committed*100).toFixed(1))
    return h('div',card,
      h('strong',null,t('hitRate')+': '+pct+'% ('+hits+' / '+committed+')'),
      h('small',{style:muted},t('rateInfo')),
      h('div',null,t(source==='manual'?'manualRun':'autoRun')+' · '+(miss==='hit'?t('spliced'):
        t('notSpliced')+': '+t(Object.hasOwn(reasons,miss)?reasons[miss]:'unknown'))),
      h('div',null,t('actualModel')+': '+(summary_model||t('unknown'))),
      h('div',null,t('verifyAccount')+': '+t(proof)))
  }
  function Runtime({sid,t,busy,expanded=false}){
    const model=useValue(host.state.model),gateway=useValue(host.state.gateway)
    const [opened,open]=useState(expanded),[view,set]=useState(null),[revision,reload]=useState(0)
    const integrated=typeof sdk.publishComposerGhost==='function'
    useEffect(()=>{
      set(null)
      if(!integrated||gateway!=='open'||!current(sid))return
      let active=true,timer
      async function refreshStatus(){
        let data
        try{data=await host.request('session.toolbox_status',{session_id:sid},4000)}catch{}
        if(!active||!current(sid)||host.state.model.get()!==model)return
        set({model,data:data?.protocol===1?data:null})
        if(data?.protocol===1)timer=setTimeout(refreshStatus,busy&&opened?1000:5000)
      }
      refreshStatus()
      return ()=>{active=false;clearTimeout(timer)}
    },[sid,model,gateway,busy,opened,revision])
    const data=view?.model===model&&current(sid)?view?.data:null
    async function choose(value){
      if(!data?.levels.includes(value)||!current(sid)||host.state.busy.get()||host.state.model.get()!==model)return
      open(false)
      try{
        await host.request('config.set',{session_id:sid,key:'reasoning',scope:'session',value},10000)
      }catch{host.notify({kind:'error',message:t('unavailable')})}
      if(current(sid)){reload(n=>n+1);open(true)}
    }
    const ms=n=>Number.isInteger(n)?n+' ms':'—'
    const phase={idle:'phaseIdle',ready:'phaseReady',running:'phaseRunning',cooldown:'phaseCooldown'}
    const source=!integrated?'stock':data?'overlay':'unknown'
    const known=data&&Object.hasOwn(phase,data.phase)
    return h('div',{style:stack},
      h('div',{'data-toolbox-compression':'','data-source':source,style:stack},
        h('strong',null,known?t('prepareTime')+' · '+t(phase[data.phase]):integrated&&!view&&gateway==='open'?t('prepareTime')+'…':t('noPrep')),
        data&&h(CompressionReport,{data,t}),
        known&&data.committed===undefined&&Number.isInteger(data.reuses)&&h('div',null,t('adopted')+': '+data.reuses),
        known&&Number.isInteger(data.pass_ms)&&h('small',{style:muted},t('prepElapsed')+': '+ms(data.pass_ms)),
        Number.isInteger(data?.compression_ms)&&h('small',{style:muted},t('elapsed')+': '+ms(data.compression_ms)),
        h('small',{style:muted},t(integrated?'prepHelp':'stockPrep')),
        h('small',null,t('manualPath'))),
      h('details',{'data-toolbox-runtime':'','data-source':source,open:opened,onToggle:e=>open(e.currentTarget.open)},
      h('summary',{style:{cursor:'pointer'}},t('runtime')),
      !integrated?t('needPatch'):!data?view?t('unavailable'):'…':h('div',{style:stack},
        h('label',null,t('effort')+' · ',data.levels.length?h('select',{style:menu,disabled:busy,value:data.levels.includes(data.effort)?data.effort:'',onChange:e=>choose(e.target.value)},
          h('option',{value:'',disabled:true},'—'),data.levels.map(v=>h('option',{key:v,value:v},v==='persistent'?'Persistent':v))):data.effort||'—'),
        busy&&Number.isInteger(data.remaining)&&h('div',null,t('remaining')+': '+data.remaining+' s'),
        h('div',null,t('workersLive')+': '+data.workers.length,...data.workers.map(w=>h('small',{key:w.id},' · '+w.id+' '+w.state))))))
  }
  function Panel(){
    const [diagnose,setDiagnose]=useState(false)
    const [box,t]=useBox(),{sid,cfg,saving,error,notice}=box
    const stats=summary(sid)
    const busy=useValue(host.state.busy),[collab,setCollab]=useState(null)
    useEffect(()=>{
      let active=true
      setCollab(null)
      if(sid && current(sid))call(sid,'collaboration').then(r=>{if(active && current(sid) && ['unobserved','returned','error','dispatched','complete'].includes(r?.delegation))setCollab({...r,sid})}).catch(()=>{})
      return ()=>{active=false}
    },[sid,busy,cfg?.auto,cfg?.delegate,cfg?.consult,cfg?.advisorRoute,cfg?.workerLimit,cfg?.adaptive,cfg?.strict,cfg?.moa,cfg?.incident,cfg?.checkCache])
    const toggle=(key,desc)=>h(ToggleRow,{wide:true,label:t(key),description:desc?t(desc):undefined,checked:cfg[key],disabled:saving,onChange:v=>save(key,v)})
    return h('div',{style:{...stack,gap:12}},h(Reading),
      h('div',{'data-toolbox-home':'',style:stack},h('strong',null,t('common')),
        !cfg?h('button',{onClick:refresh,style:control},error?t('error'):t('connect')):
          h('div',{style:stack},h('small',{style:muted},t('session')),
            h(Modes,{cfg,t,change:save,saving}),toggle('neo'),
            cfg.neo&&h('small',{style:muted},t(cfg.ai?'aiOn':'localOnly'))),
        h('small',{style:muted},t('look')),
      h('label',null,t('readingWidth'),' ',h('select',{'aria-label':t('readingWidth'),style:menu,value:width,onChange:e=>{
        width=e.target.value;ctx.storage.set('readingWidth',width);update({})
      }},h('option',{style:menu,value:'default'},t('auto')),widths.map(v=>h('option',{key:v,style:menu,value:v},v+' px')))),
      h(ToggleRow,{wide:true,label:t('wrapDiff'),checked:wrap,onChange:v=>{wrap=v;ctx.storage.set('wrapDiff',v);update({})}})),
      cfg&&h(Group,{name:'partners',t,key:'partners-'+sid},
        h(ToggleRow,{wide:true,label:t('autoRisk'),description:t('autoDesc'),checked:cfg.auto,disabled:saving,onChange:v=>save('auto',v)}),
        toggle('delegate','guide'),
        !cfg.strict&&toggle('advisor'),cfg.advisor && h('div',{style:stack},
          cfg.advisorRoute && h('label',{style:stack},t('advisorRoute'),
            h('select',{style:menu,disabled:saving,value:cfg.advisorRoute,onChange:e=>save('advisorRoute',e.target.value)},
              h('option',{style:menu,value:'default'},'Toolbox · Advisor'),h('option',{style:menu,value:'alternate'},'Toolbox · Advisor B'))),
          cfg.advisorRoute && h('small',{style:muted},t('routeHelp')),
          typeof cfg.consult==='boolean' && toggle('consult',cfg.moa?undefined:'consultInfo'),
          cfg.consult && typeof cfg.moa==='boolean' && toggle('moa','moaInfo'),
          cfg.consult && typeof cfg.incident==='boolean' && toggle('incident','incidentHelp'),
          cfg.consult && typeof cfg.checkCache==='boolean' && toggle('checkCache','cacheHelp'),
          cfg.consult && collab?.sid===sid && collab.consultation && h('small',{role:'status',style:muted},
            [t(collab.consultation==='failed'?'error':collab.consultation),collab.advisorModel,
              collab.check && t(collab.check==='evidence'?'verification':collab.check)].filter(Boolean).join(' · ')),
          typeof cfg.roles==='boolean' && toggle('roles'),
          typeof cfg.manualCache==='boolean' && toggle('manualCache','manualHelp'),
          h(Advisor,{sid,t,key:sid+':'+cfg.advisorRoute+':'+cfg.roles+':'+cfg.manualCache})),
        Number.isInteger(cfg.workerLimit) && h('div',{style:stack},
          h('label',null,t('workerLimit'),' ',h('select',{style:menu,value:cfg.workerLimit,disabled:saving,onChange:e=>save('workerLimit',Number(e.target.value))},
            [-1,0,1,2,4,8].map(v=>h('option',{style:menu,key:v,value:v},v<0?t('unrestricted'):v)))),
          h('small',{style:muted},t('slotsHelp')),
          typeof cfg.adaptive==='boolean' && toggle('adaptive','adaptiveHelp'),
          typeof cfg.scopes==='boolean' && toggle('scopes','scopeHelp'),
          cfg.adaptive&&collab?.sid===sid&&collab.trigger&&h('small',null,t(collab.trigger==='risk'?'riskGuidance':collab.trigger)),
          (cfg.adaptive||cfg.workerLimit>=0)&&collab?.sid===sid&&collab.workers&&h('small',null,t('reserved'),' ',collab.workers.join(' / '))),
        collab && collab.sid===sid && h('div',{style:stack},
          collab.stages?.length>0&&h('small',null,t('stageLog'),' · ',collab.stages.map(k=>t(k==='review'?'reviewRole':k)).join(' → ')),
          h('small',{style:muted},t(collab.guidance==='risk'?'riskGuidance':collab.guidance==='manual'?'manualGuidance':collab.guidance==='none'?'noGuidance':'unknown')),
          h('small',{role:'status',style:muted},[t(collab.delegation==='error'?'toolError':collab.delegation),
            collab.models?.join(', '),collab.ms!=null?collab.ms+' ms':null].filter(Boolean).join(' · ')))),
      cfg&&h(Group,{name:'memoryGroup',t,key:'memory-'+sid,lazy:h(Runtime,{sid,t,busy,key:'runtime-'+sid})},
        typeof cfg.brief==='boolean' && toggle('brief','briefInfo'),
        cfg.brief && h(Brief,{sid,t,key:sid})),
      cfg&&h(Group,{name:'suggestGroup',t,key:'neo-'+sid},
        !cfg.neo?t('needNeo'):h('div',{style:stack},h('small',{style:muted},t('intro')),
          typeof cfg.ghost==='boolean' && toggle('ghost','neoKeys'),
          !cfg.strict&&toggle('ai','consent'),cfg.ai && h('div',{style:stack},typeof cfg.recent==='boolean' && toggle('recent','sharing'),
            h('label',null,t('budget'),' ',h('select',{style:menu,disabled:saving,value:cfg.budget,onChange:e=>save('budget',Number(e.target.value))},[512,1024,2048].map(v=>h('option',{style:menu,key:v,value:v},v)))),toggle('reuse')),
          h('button',{style:control,onClick:()=>update({proposal:{intent:'failure',sample:true},notice:{status:'preview'}})},t('sample')),
          h('small',{role:'status',style:muted},['Neo',notice?.status==='ai'?'AI':t(notice?.status==='unavailable'?'error':notice?.status||'waiting'),notice?.model,notice?.cached?t('cached'):null,notice?.ms!=null?notice.ms+' ms':null].filter(Boolean).join(' · ')),
          h('details',{key:sid,style:control},h('summary',{style:{cursor:'pointer'}},t('usage')),
            h('div',{style:{...stack,...muted,paddingTop:8}},
              h('div',null,`${t('inserted')} ${stats.inserted} · ${t('ignored')} ${stats.ignored} · ${t('pausedCount')} ${stats.paused}`),
              h('div',null,t('usageNote')),
              h('button',{style:control,disabled:saving||!(stats.inserted||stats.ignored),onClick:()=>{
                if(!current(sid))return
                reset(sid);update(notice?.status==='muted'?{notice:null}:{})
              }},t('resetFeedback')))))),
      cfg&&h(Group,{name:'usageGroup',t,key:'usage-'+sid},h(Quota,{sid,t,key:sid})),
      h(Group,{name:'advanced',t,key:'advanced-'+sid},
        h(Doctor,{t,sid,cfg,saving}),
        cfg&&typeof cfg.strict==='boolean'&&toggle('strict','strictInfo'),
        h('label',null,t('languageLabel')+' · ',h('select',{'aria-label':'Language',style:menu,value:language,onChange:e=>{language=e.target.value;ctx.storage.set('language',language);update({})}},
      h('option',{style:menu,value:'auto'},t('auto')),locales.map((v,j)=>h('option',{style:menu,key:v,value:v},names[j])))),
        h(ToggleRow,{wide:true,label:t('typing'),description:t('scope'),checked:diagnose,onChange:setDiagnose}),
        diagnose && h(Typing,{t,key:sid})))
  }
  // Only a focused, docked chat may authorize its own strip. No draft is cached.
  // Observe the editor without resizing the transcript. Reserve the dock row for
  // the proposal lifetime, not for each asynchronous empty-draft check.
  const valid={current:null}
  function Activity(){
    const {sessionId,focused,busy,scrolledUp,onActivity}=sdk.useChatOverlay(0)
    const [{sid,proposal}]=useBox()
    useEffect(()=>{
      if(!proposal || sessionId!==sid || !focused || busy || scrolledUp || !current(sid))return
      let revision=0,delay,active=true
      const check=async()=>{
        const ticket=++revision
        try{
          const empty=await host.composer.getDraft(sid)===''
          if(active && ticket===revision && empty && current(sid) && state.proposal===proposal){
            valid.current=proposal;update({ready:proposal})
          }
        }catch{/* No editor, no suggestion. */}
      }
      const hide=()=>{
        revision++;clearTimeout(delay)
        if(valid.current===proposal){valid.current=null;update({ready:null})}
      }
      const off=onActivity(event=>{
        if(event.type!=='input')return
        hide();delay=setTimeout(check,100)
      })
      check()
      return ()=>{active=false;off();hide()}
    },[sessionId,sid,proposal,focused,busy,scrolledUp,onActivity])
    return null
  }
  function SuggestionDock(){
    const [{proposal,ready,cfg,sid}]=useBox()
    if(!proposal||!cfg?.neo||!current(sid))return null
    return h('div',{'data-neo-dock':'',style:{height:34,minWidth:0,width:'100%'}},
      (!overlay||ready===proposal)&&h(Strip,{valid}))
  }
  function NativeGhost({sid,text,accept,dismiss}){
    const actions=useRef({accept,dismiss})
    actions.current={accept,dismiss}
    useEffect(()=>sdk.publishComposerGhost({sessionId:sid,profile:'default',text,
      accept:()=>actions.current.accept(),dismiss:()=>actions.current.dismiss()}),[sid,text])
    return null
  }
  function Strip({valid}={}){
    const [box,t]=useBox(),{sid,proposal,cfg}=box
    const busy=useValue(host.state.busy),focused=useValue(host.state.focusedSessionId)
    const inserting=useRef(false)
    if(!cfg?.neo || !proposal || busy || focused!==sid || !current(sid))return null
    const eligible=()=>!disposed && current(sid) && !host.state.busy.get() && proposal===state.proposal && (!overlay || valid?.current===proposal)
    const text=proposal.hint || t(proposal.intent)
    async function accept(){
      if(inserting.current || !eligible())return
      inserting.current=true
      try{
        const draft=await host.composer.getDraft(sid)
        if(!eligible())return
        if(draft!==''){update({notice:{status:'draft'},proposal:null});return}
        const inserted=await host.composer.insertText(sid,text,{mode:'inline'})
        if(inserted && await host.composer.getDraft(sid)===text && !disposed && !host.state.busy.get())feedback(sid,proposal,true)
        if(proposal===state.proposal)update(inserted?{proposal:null}:{notice:{status:'error'},proposal:null})
      }catch{if(proposal===state.proposal)update({notice:{status:'error'},proposal:null})}
      finally{inserting.current=false}
    }
    function dismiss(){if(eligible()){feedback(sid,proposal,false);update({proposal:null})}}
    function keys(e){
      if(e.nativeEvent?.isComposing||e.keyCode===229||e.repeat||e.ctrlKey||e.metaKey||e.altKey||e.shiftKey)return
      if(e.key!=='Tab'&&e.key!=='Escape')return
      e.preventDefault();e.stopPropagation()
      if(e.key==='Tab')accept();else dismiss()
    }
    return h('div',{style:{display:'flex',alignItems:'center',gap:6,minWidth:0,...muted,...(overlay?{...control,padding:'3px 9px',pointerEvents:'auto'}:{})}},
      h('span',{style:{whiteSpace:'nowrap'}},proposal.sample?t('preview'):'Neo · '+(proposal.hint?'AI':t(origin(proposal)))),
      cfg.ghost&&(overlay&&typeof sdk.publishComposerGhost==='function'&&sid&&text.length<=500&&!/[\r\n]/.test(text)
        ?h(NativeGhost,{sid,text,accept,dismiss})
        :h('input',{readOnly:true,placeholder:text,'aria-label':'Neo · Tab / Esc',title:text,onKeyDown:keys,style:{minWidth:0,flex:1,background:'transparent',color:'inherit',textOverflow:'ellipsis'}})),
      h('button',{onClick:accept,title:text,'aria-label':text,style:{textAlign:'start',whiteSpace:'nowrap',overflow:'hidden',textOverflow:'ellipsis',flex:cfg.ghost?'none':1}},cfg.ghost?'Tab ↹':text),
      h('button',{'aria-label':t('dismiss'),onClick:dismiss,style:{padding:'2px 8px'}},'×'))
  }
  let timer,epoch=0
  async function turn(busy){
    const generation=++epoch
    clearTimeout(timer)
    if(busy){update({proposal:null,notice:null});return}
    if(adopting && state.sid){
      adopting=false
      if(!state.saving)await refresh()
      if(generation!==epoch||disposed)return
    }
    const {sid,cfg}=state,ticket=seq
    if(!sid || !cfg?.neo || !current(sid))return
    timer=setTimeout(async()=>{
      const live=()=>generation===epoch && ticket===seq && current(sid) && !host.state.busy.get() && !disposed
      try{
        if(!live() || await host.composer.getDraft(sid)!=='' || !live())return
        const r=await call(sid,'predict')
        if(!live() || await host.composer.getDraft(sid)!=='' || !live())return
        const {status,ms,cached,model}=r
        const muted=paused(sid,r)
        update({notice:{status:muted?'muted':status,ms,cached,model},proposal:!muted&&(r.hint||r.intent)?r:null})
      }catch{if(live())update({notice:{status:'error'}})}
    },350)
  }
  ctx.registerSettingsPage({id:'settings',title:'Hermes Toolbox',render:Panel})
  ctx.register({id:'team',area:COMPOSER_AREAS.actions,render:Team})
  ctx.register({id:'reading',area:COMPOSER_AREAS.underside,render:Reading})
  ctx.register({id:'first',area:COMPOSER_AREAS.middleware,data:{handler:prepare}})
  if(overlay)ctx.register({id:'activity',area:sdk.CHAT_OVERLAY_AREA,render:Activity})
  ctx.register({id:'next',area:COMPOSER_AREAS.underside,render:SuggestionDock})
  // New chat clears the selection before resolving the model. Resolution itself
  // must not discard the user's choices made while the model was loading.
  const navigated=()=>update({})
  entries?.addEventListener('currententrychange',navigated)
  const off=[host.state.focusedSessionId,host.state.gateway,host.state.connectionId,host.state.profile,host.state.focusedSessionProfile].map(a=>a.listen(refresh))
  off.push(host.state.model.listen(model=>{if(!model){draftEpoch++;update({})}}))
  off.push(host.state.busy.listen(turn))
  off.push(()=>entries?.removeEventListener('currententrychange',navigated))
  ctx.onDispose(()=>{disposed=true;seq++;clearTimeout(timer);off.forEach(f=>f());listeners.clear();state={}})
  refresh()
}}
