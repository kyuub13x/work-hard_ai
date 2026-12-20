import json
import urllib.request
import urllib.error
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple


GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-20b"

FIXED_FAQS = [
    {
        "question": "如何建立挑戰？",
        "answer": "前往「挑戰」頁面，選擇任務型或預算型，填寫挑戰名稱、說明與起迄日期（預算型再填寫預算金額），點擊新增即可。",
    },
    {
        "question": "如何把待辦加入行事曆？",
        "answer": "在「待辦」頁面新增或編輯任務時，填寫「預計執行日期」或「截止日期」，該任務便會自動出現在「行事曆」對應日期中。",
    },
    {
        "question": "如何記錄挑戰相關的支出？",
        "answer": "前往「記帳」頁面新增支出，並在「所屬挑戰」下拉選單中選擇目標挑戰即可；完成待辦後也可於提示區直接記帳。",
    },
    {
        "question": "如何將「完成一份報告」拆成數個步驟？",
        "answer": "建議拆為：1. 決定題目與大綱、2. 蒐集資料、3. 撰寫初稿、4. 製作圖表與排版、5. 檢查並繳交。也可直接使用本頁的「AI 任務拆解」自動排程。",
    },
]


def _distribute_dates(start_date: str, end_date: str, count: int) -> List[str]:
    start_dt = datetime.strptime(start_date, "%Y-%m-%d").date()
    end_dt = datetime.strptime(end_date, "%Y-%m-%d").date()
    total_days = max((end_dt - start_dt).days, 0)
    if count <= 1 or total_days == 0:
        return [start_dt.isoformat() for _ in range(count)]
    dates = []
    for i in range(count):
        offset = round(i * total_days / (count - 1))
        dates.append((start_dt + timedelta(days=offset)).isoformat())
    return dates


def fallback_task_breakdown(
    challenge_name: str, start_date: str, end_date: str
) -> List[Dict[str, str]]:
    name_lower = challenge_name.lower()
    if any(k in name_lower for k in ("提案", "報告", "專案", "論文")):
        titles = [
            "決定題目與核心目標",
            "確認功能範圍與大綱架構",
            "蒐集資料並繪製系統流程圖",
            "撰寫主要內容與技術規劃",
            "整合排版、檢查並繳交",
        ]
    elif any(k in name_lower for k in ("考試", "期中", "期末", "讀書")):
        titles = [
            "盤點考試範圍與章節清單",
            "整理重點筆記與公式",
            "完成歷屆試題或練習題",
            "針對錯題進行複習補強",
            "考前總複習與調整作息",
        ]
    elif any(k in name_lower for k in ("房間", "整理", "打掃", "收納")):
        titles = [
            "清理桌面與明顯雜物",
            "分類衣物並收納歸位",
            "整理書架與文件資料",
            "清潔地面與擦拭表面",
        ]
    else:
        titles = [
            f"釐清「{challenge_name}」的具體完成標準",
            "列出所需資源與第一步行動",
            "執行核心進度（前半段）",
            "執行核心進度（後半段）",
            "最後檢查與收尾確認",
        ]

    dates = _distribute_dates(start_date, end_date, len(titles))
    priorities = ["高"] + ["中"] * max(len(titles) - 2, 0) + (["高"] if len(titles) > 1 else [])
    return [
        {"title": t, "scheduled_date": d, "priority": p}
        for t, d, p in zip(titles, dates, priorities)
    ]


def generate_task_breakdown(
    challenge_name: str,
    description: str,
    start_date: str,
    end_date: str,
    daily_hours: float = 1.0,
    api_key: Optional[str] = None,
    api_base: str = GROQ_API_URL,
    model: str = DEFAULT_GROQ_MODEL,
) -> Tuple[List[Dict[str, str]], str]:
    if not api_key or not api_key.strip():
        return fallback_task_breakdown(challenge_name, start_date, end_date), "template"

    prompt = (
        f"你是一位生活管理與目標拆解助手。請將以下目標拆解為 3 到 6 個具體、可執行的待辦步驟。\n"
        f"目標名稱：{challenge_name}\n"
        f"目標說明：{description or '無'}\n"
        f"期間：{start_date} 至 {end_date}\n"
        f"每日可投入時間：約 {daily_hours} 小時\n\n"
        f"請只回傳合法的 JSON 陣列，不要包含其他說明文字，格式如下：\n"
        f'[{{"title": "步驟名稱", "scheduled_date": "YYYY-MM-DD", "priority": "高|中|低"}}]'
    )

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "你只輸出合法的 JSON 陣列，使用繁體中文，不要加任何前言或結語。"},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.4,
    }

    req = urllib.request.Request(
        api_base,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key.strip()}",
            "User-Agent": "TomorrowLaterApp/1.0",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        content = body["choices"][0]["message"]["content"].strip()
        if "```" in content:
            parts = content.split("```")
            for part in parts:
                part_s = part.strip()
                if part_s.startswith("json"):
                    part_s = part_s[4:].strip()
                if part_s.startswith("["):
                    content = part_s
                    break
        tasks = json.loads(content)
        cleaned = []
        for item in tasks:
            title = str(item.get("title", "")).strip()
            s_date = str(item.get("scheduled_date", start_date)).strip()
            prio = item.get("priority", "中")
            if prio not in ("高", "中", "低"):
                prio = "中"
            if title:
                cleaned.append({"title": title, "scheduled_date": s_date, "priority": prio})
        if cleaned:
            return cleaned, "ai"
    except Exception:
        pass

    return fallback_task_breakdown(challenge_name, start_date, end_date), "fallback"
