/*
 * 版本設定（台南各校通用版）——預設完全乾淨、不含特定學校網址與真實人名。
 * 縣市專屬的網址與功能開關都集中在這裡，其他程式只讀這份設定。
 * 新安裝會自動打開「我的設定」與導覽教學；已存過設定的電腦會原封不動沿用自己的 chrome.storage.local 設定。
 * 內建去識別化的 chiefPreset，可在設定頁一鍵套用「資訊組長範例」快速切換。
 */
(function (root) {
  'use strict';
  const TEMPLATES = [
    { label: '網路公告周知', text: '網路公告周知', level: '第二層決行' },
    { label: '陳 鈞長 參酌', text: '陳 鈞長 參酌', level: '第一層決行' },
    { label: '擬存參', text: '擬存參', level: '第二層決行' },
    { label: '依說明辦理', text: '依說明辦理', level: '第二層決行' },
    { label: '網路公告周知，鼓勵學生報名比賽', text: '網路公告周知，鼓勵有興趣的學生踴躍報名參加比賽', level: '第二層決行' },
    { label: '已完成線上表單填報', text: '職已完成線上表單填報', level: '第二層決行' },
    {
      label: '出差研習（公差假出席）',
      text: '擬：\n1.職將報名參加「{活動}」，會議時間為{時間}，已完成線上報名登記，將於差勤系統以公(差)假出席會議\n2.敬會人事主任相關公(差)假登記事宜',
      level: '第一層決行',
      coUnit: '人事主任（請改姓名）', // 去識別化範例，實際使用前請改成貴校會辦對象姓名
      coUnitParent: '人事室',
    },
  ];
  root.GW_EDITION = {
    id: 'general',
    label: '台南各校通用版',
    // ---- 縣市設定 ----
    city: '台南市',
    schoolDomain: 'tn.edu.tw', // 校網網址只接受這個網域
    exampleSchoolUrl: 'https://www.staes.tn.edu.tw',
    docSystemUrl: 'https://odm.tn.edu.tw/SPEED30',
    editorUrlPrefix: 'https://odm.tn.edu.tw/SPEED30/SUPERDESK/SUPERDESK/EIC', // 公文製作頁
    shareUrl: 'https://github.com/mickey811teaching/tainan-gongwen', // 給同事的安裝來源（台南版沒有上架商店）
    // 公文清單列上的「送校網／存檔／轉寄」：台南 SPEED30 的電子檔下載連結還沒對接，先不顯示
    listFileActions: false,
    // 公文製作頁自動填便簽：edms-main.js 只認得桃園的編輯器。台南改成「複製擬辦文字＋對照卡」，
    // 由老師自己貼上；對接好台南編輯器後改成 true
    editorAutofill: false,
    // 擬辦文字含有這些字的範本，自動傳到下一關（可在「我的設定」修改；空白＝都不自動傳送）
    autoKeywords: '公告周知、公告週知、存參、存查、文存、存卷、存檔',
    fieldProbe: true, // 右下角「抓欄位結構」按鈕（probe.js），對接完成後改 false
    convertHost: 'tw.edu.smes.gw_convert', // Word／Excel 轉 PDF 本機元件名稱（未安裝時自動降級提示）
    defaultCreateUrl: '', // 通用公版不預設特定學校，由各校貼上自家首頁網址或自動記憶
    openOptionsOnInstall: true, // 第一次安裝自動打開「我的設定」與導覽教學
    suggested: TEMPLATES, // 設定頁「加入建議範本」用
    // 去識別化「資訊組長公版範例」，可在設定頁一鍵套用切換
    chiefPreset: {
      office: '教務處',
      title: '資訊組長',
      classes: [
        { cls: '019', name: '綜合業務', caseNo: '01' },
        { cls: '141', name: '資訊業務（重要公文）', caseNo: '01' },
      ],
      templates: TEMPLATES,
    },
    defaults: {
      configured: false, // 第一次安裝需先填自己的職稱與檔號
      office: '',
      title: '',
      createUrl: '',
      classes: [],
      templates: TEMPLATES,
    },
  };
})(typeof globalThis !== 'undefined' ? globalThis : this);
