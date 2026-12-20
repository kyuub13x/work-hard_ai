import calendar
import os
from datetime import date, timedelta

import pandas as pd
import streamlit as st

import ai_helper
import db

st.set_page_config(
    page_title="明天再說？｜目標挑戰與生活管理助手",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="expanded",
)
db.init_db()

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;500;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Noto Sans TC', -apple-system, BlinkMacSystemFont, sans-serif;
}

.stApp {
    background-color: #F7F6F2;
    color: #1F2937;
}

section[data-testid="stSidebar"] {
    background-color: #FFFFFF;
    border-right: 1px solid #EAE6DF;
}

.hero-banner {
    background: linear-gradient(135deg, #2563EB 0%, #4F46E5 55%, #7C3AED 100%);
    color: #FFFFFF;
    padding: 1.6rem 2rem;
    border-radius: 18px;
    margin-bottom: 1.4rem;
    box-shadow: 0 10px 25px rgba(79, 70, 229, 0.16);
}
.hero-banner h1 {
    margin: 0;
    font-size: 1.75rem;
    font-weight: 700;
    color: #FFFFFF;
}
.hero-banner p {
    margin: 0.4rem 0 0 0;
    font-size: 0.98rem;
    color: rgba(255, 255, 255, 0.88);
}

.first-task-card {
    background: linear-gradient(135deg, #FFFBEB 0%, #FEF3C7 100%);
    border: 1px solid #FDE68A;
    border-left: 6px solid #F59E0B;
    padding: 1.2rem 1.4rem;
    border-radius: 14px;
    margin-bottom: 1.2rem;
}
.first-task-label {
    font-size: 0.82rem;
    font-weight: 700;
    color: #B45309;
    letter-spacing: 0.04em;
    text-transform: uppercase;
}
.first-task-title {
    font-size: 1.25rem;
    font-weight: 700;
    color: #1F2937;
    margin: 0.25rem 0;
}

.block-container {
    padding-top: 2.2rem !important;
}
.kpi-card {
    background: #FFFFFF;
    border: 1px solid #EAE6DF;
    border-radius: 16px;
    padding: 1.1rem 1.2rem;
    min-height: 108px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
}
.kpi-label {
    font-size: 0.85rem;
    color: #6B7280;
    margin-bottom: 0.35rem;
    white-space: nowrap;
}
.kpi-value {
    font-size: 1.45rem;
    font-weight: 700;
    color: #111827;
    white-space: nowrap;
}

.pill {
    display: inline-block;
    padding: 0.18rem 0.65rem;
    border-radius: 999px;
    font-size: 0.76rem;
    font-weight: 600;
    margin-right: 0.35rem;
}
.pill-task { background: #DBEAFE; color: #1D4ED8; }
.pill-budget { background: #DCFCE7; color: #15803D; }
.pill-high { background: #FEE2E2; color: #B91C1C; }
.pill-mid { background: #FEF3C7; color: #B45309; }
.pill-low { background: #E5E7EB; color: #374151; }

div[data-testid="stVerticalBlockBorderWrapper"] {
    background-color: #FFFFFF;
    border-radius: 16px !important;
    border: 1px solid #EAE6DF !important;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03);
}

.stButton > button {
    border-radius: 10px;
    font-weight: 600;
}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def seed_demo_data():
    today = date.today()
    ch1 = db.create_challenge(
        "七天完成期末提案",
        "task",
        today.isoformat(),
        (today + timedelta(days=7)).isoformat(),
        "完成 AI 生活管理助手系統提案與展示",
        0,
    )
    db.create_todo("決定專案題目與核心功能", ch1, today.isoformat(), (today + timedelta(days=1)).isoformat(), "高")
    db.create_todo("畫出系統流程圖與資料表", ch1, (today + timedelta(days=2)).isoformat(), None, "中")
    db.create_todo("撰寫技術規劃與測試驗收", ch1, (today + timedelta(days=4)).isoformat(), None, "中")

    ch2 = db.create_challenge(
        "三十天控制飲料支出",
        "budget",
        today.isoformat(),
        (today + timedelta(days=30)).isoformat(),
        "30 天內手搖飲與咖啡花費不超過 600 元",
        600,
    )
    db.create_expense(today.isoformat(), 65, "飲料", ch2, None, "大杯無糖綠茶")
    db.create_expense(today.isoformat(), 120, "飲食", None, None, "午餐便當")


with st.sidebar:
    st.markdown(
        """
        <div style="padding: 0.2rem 0 0.4rem 0;">
            <div style="font-size: 1.35rem; font-weight: 700; color: #111827; margin-bottom: 0.35rem;">✨ 明天再說？</div>
            <div style="font-size: 0.86rem; color: #6B7280; line-height: 1.55;">
                把「改天要做」<br>變成「今天先做一點」
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.divider()

    page = st.radio(
        "功能選單",
        ["🏠 首頁總覽", "🎯 目標挑戰", "✅ 待辦清單", "📅 行事曆", "💰 記帳預算", "🤖 AI 拆解與問答"],
        label_visibility="collapsed",
    )

    st.divider()
    with st.expander("⚡ Groq AI 設定", expanded=False):
        default_key = os.environ.get("GROQ_API_KEY", "")
        if not default_key:
            try:
                default_key = st.secrets.get("GROQ_API_KEY", "")
            except Exception:
                default_key = ""
        groq_api_key = st.text_input(
            "Groq API Key",
            value=default_key,
            type="password",
            placeholder="gsk_...",
            help="前往 console.groq.com 免費申請；未填寫時自動切換為內建範本。",
        )
        groq_model = st.selectbox(
            "模型選擇",
            ["openai/gpt-oss-20b", "openai/gpt-oss-120b", "llama-3.3-70b-versatile"],
            index=0,
        )

    if st.button("🚀 一鍵載入展示範例資料", use_container_width=True):
        seed_demo_data()
        st.success("已載入範例挑戰、待辦與支出！")
        st.rerun()


def render_hero(title: str, subtitle: str):
    st.markdown(
        f'<div class="hero-banner"><h1>{title}</h1><p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )


def render_home():
    render_hero("今天先做一點，就離目標更近一步", "整合你的目標挑戰、每日待辦與生活支出。")
    today_str = date.today().isoformat()
    ym = today_str[:7]

    rec = db.get_recommended_first_task(today_str=today_str)
    if rec:
        st.markdown(
            f"""
            <div class="first-task-card">
                <div class="first-task-label">⭐ 今天先做一件事</div>
                <div class="first-task-title">{rec['title']}</div>
                <div style="color:#4B5563; font-size:0.9rem;">
                    優先程度：<b>{rec['priority']}</b> ｜ 預計執行：{rec['scheduled_date'] or '未排定'} ｜ 截止：{rec['due_date'] or '未設定'}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.info("目前沒有未完成的待辦事項，點選左側「一鍵載入展示範例資料」或前往「目標挑戰」開始吧！")

    todos = db.list_todos()
    today_todos = [t for t in todos if t["scheduled_date"] == today_str and t["is_completed"] == 0]
    overdue_todos = [
        t for t in todos
        if t["is_completed"] == 0 and ((t["due_date"] and t["due_date"] < today_str) or (t["scheduled_date"] and t["scheduled_date"] < today_str))
    ]
    monthly = db.get_monthly_expense_summary(ym)
    active_challenges = db.list_challenges(status="active")

    k1, k2, k3, k4 = st.columns(4)
    for col, label, val in [
        (k1, "進行中挑戰", f"{len(active_challenges)} 個"),
        (k2, "今日待辦", f"{len(today_todos)} 項"),
        (k3, "已逾期事項", f"{len(overdue_todos)} 項"),
        (k4, "本月累計支出", f"NT$ {monthly['total']:,.0f}"),
    ]:
        col.markdown(
            f'<div class="kpi-card"><div class="kpi-label">{label}</div><div class="kpi-value">{val}</div></div>',
            unsafe_allow_html=True,
        )

    st.markdown("#### 進行中的目標挑戰")
    if not active_challenges:
        st.caption("尚未建立進行中的挑戰。")
    else:
        cols = st.columns(2)
        for idx, ch in enumerate(active_challenges):
            with cols[idx % 2]:
                with st.container(border=True):
                    pill = (
                        '<span class="pill pill-task">任務型</span>'
                        if ch["challenge_type"] == "task"
                        else '<span class="pill pill-budget">預算型</span>'
                    )
                    st.markdown(f"{pill} **{ch['name']}**", unsafe_allow_html=True)
                    st.caption(f"期間：{ch['start_date']} ～ {ch['end_date']}｜{ch['description']}")
                    if ch["challenge_type"] == "task":
                        prog = db.get_task_challenge_progress(ch["id"])
                        st.write(f"進度：**{prog['label']}**")
                        if prog["ratio"] is not None:
                            st.progress(prog["ratio"])
                    else:
                        bstat = db.get_budget_challenge_status(ch["id"], today_str=today_str)
                        ratio = min(bstat["spent"] / bstat["budget"], 1.0) if bstat["budget"] > 0 else 0.0
                        st.write(f"狀態：**{bstat['result']}**（已花費 NT$ {bstat['spent']:,.0f} / NT$ {bstat['budget']:,.0f}）")
                        st.progress(ratio)


def render_challenges():
    render_hero("🎯 目標挑戰管理", "建立任務型或預算型挑戰，追蹤完成進度與花費上限。")
    with st.expander("➕ 新增目標挑戰", expanded=False):
        with st.form("create_challenge_form", clear_on_submit=True):
            name = st.text_input("挑戰名稱", placeholder="例如：七天完成期末提案")
            ctype = st.selectbox("挑戰類型", ["task", "budget"], format_func=lambda x: "任務型" if x == "task" else "預算型")
            desc = st.text_area("目標說明", placeholder="簡單寫下你想達成的成果")
            c1, c2, c3 = st.columns(3)
            start_d = c1.date_input("開始日期", value=date.today())
            end_d = c2.date_input("截止日期", value=date.today() + timedelta(days=7))
            budget = c3.number_input("預算金額（新台幣）", min_value=0.0, step=50.0, value=0.0)
            if st.form_submit_button("建立挑戰", type="primary"):
                try:
                    db.create_challenge(name, ctype, start_d.isoformat(), end_d.isoformat(), desc, budget)
                    st.success("已新增挑戰！")
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))

    challenges = db.list_challenges()
    if not challenges:
        st.info("目前尚無任何挑戰，請先新增一項目標挑戰。")
        return

    for ch in challenges:
        with st.container(border=True):
            top1, top2, top3 = st.columns([4, 2, 2])
            pill = (
                '<span class="pill pill-task">任務型</span>'
                if ch["challenge_type"] == "task"
                else '<span class="pill pill-budget">預算型</span>'
            )
            top1.markdown(f"{pill} **<span style='font-size:1.15rem;'>{ch['name']}</span>**", unsafe_allow_html=True)
            top1.caption(f"期間：{ch['start_date']} ～ {ch['end_date']}｜{ch['description']}")

            if ch["challenge_type"] == "task":
                prog = db.get_task_challenge_progress(ch["id"])
                top2.metric("任務進度", prog["label"])
            else:
                bstat = db.get_budget_challenge_status(ch["id"])
                top2.metric("花費 / 預算", f"{bstat['spent']:.0f} / {bstat['budget']:.0f}")
                if bstat["is_over_budget"]:
                    top2.error(f"超支 NT$ {bstat['overspent']:.0f}")
                else:
                    top2.success(f"剩餘 NT$ {bstat['remaining']:.0f}")

            new_status = top3.selectbox(
                "狀態",
                ["active", "completed", "archived"],
                index=["active", "completed", "archived"].index(ch["status"]),
                key=f"status_{ch['id']}",
            )
            if new_status != ch["status"]:
                db.update_challenge_status(ch["id"], new_status)
                st.rerun()

            if top3.button("刪除（保留紀錄）", key=f"del_ch_{ch['id']}", use_container_width=True):
                db.delete_challenge(ch["id"])
                st.rerun()


def render_todos():
    render_hero("✅ 待辦事項管理", "將目標拆解為具體行動，勾選完成即同步更新挑戰進度。")
    challenges = db.list_challenges()
    ch_options = {None: "不指定挑戰"} | {c["id"]: c["name"] for c in challenges}

    with st.expander("➕ 新增待辦事項", expanded=False):
        with st.form("create_todo_form", clear_on_submit=True):
            title = st.text_input("任務名稱", placeholder="例如：畫出系統流程圖")
            c1, c2, c3, c4 = st.columns(4)
            ch_id = c1.selectbox("所屬挑戰", list(ch_options.keys()), format_func=lambda k: ch_options[k])
            use_sched = c2.checkbox("設定預計執行日", value=True)
            sched_d = c2.date_input("預計執行日期", value=date.today()) if use_sched else None
            use_due = c3.checkbox("設定截止日", value=False)
            due_d = c3.date_input("截止日期", value=date.today() + timedelta(days=3)) if use_due else None
            priority = c4.selectbox("優先程度", ["高", "中", "低"], index=1)
            notes = st.text_input("備註")
            if st.form_submit_button("新增待辦", type="primary"):
                try:
                    db.create_todo(
                        title=title,
                        challenge_id=ch_id,
                        scheduled_date=sched_d.isoformat() if sched_d else None,
                        due_date=due_d.isoformat() if due_d else None,
                        priority=priority,
                        notes=notes,
                    )
                    st.success("已新增待辦！")
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))

    todos = db.list_todos()
    if not todos:
        st.info("目前沒有待辦事項。")
        return

    prio_pill = {
        "高": '<span class="pill pill-high">高優先</span>',
        "中": '<span class="pill pill-mid">中優先</span>',
        "低": '<span class="pill pill-low">低優先</span>',
    }
    for t in todos:
        with st.container(border=True):
            c1, c2, c3 = st.columns([1, 6, 1])
            done = c1.checkbox("完成", value=bool(t["is_completed"]), key=f"done_{t['id']}")
            if done != bool(t["is_completed"]):
                db.update_todo(t["id"], is_completed=1 if done else 0)
                st.rerun()
            ch_name = ch_options.get(t["challenge_id"], "獨立待辦")
            title_html = f"<s>{t['title']}</s>" if t["is_completed"] else f"<b>{t['title']}</b>"
            c2.markdown(f"{prio_pill.get(t['priority'], '')} {title_html}　<span style='color:#6B7280;font-size:0.85rem;'>📁 {ch_name}</span>", unsafe_allow_html=True)
            c2.caption(f"執行：{t['scheduled_date'] or '未排定'}｜截止：{t['due_date'] or '未設定'}｜{t['notes']}")
            if c3.button("刪除", key=f"del_todo_{t['id']}"):
                db.delete_todo(t["id"])
                st.rerun()


def render_calendar():
    render_hero("📅 行事曆", "一眼掌握每日任務排程與各個挑戰的截止期限。")
    col1, col2 = st.columns(2)
    today = date.today()
    year = col1.number_input("年份", min_value=2020, max_value=2035, value=today.year)
    month = col2.selectbox("月份", list(range(1, 13)), index=today.month - 1)

    todos = db.list_todos()
    challenges = db.list_challenges()
    cal = calendar.monthcalendar(int(year), int(month))

    rows = []
    for week in cal:
        row = {}
        for idx, day_num in enumerate(["一", "二", "三", "四", "五", "六", "日"]):
            d = week[idx]
            if d == 0:
                row[day_num] = ""
            else:
                d_str = f"{int(year):04d}-{int(month):02d}-{d:02d}"
                day_tasks = [t for t in todos if t["scheduled_date"] == d_str or t["due_date"] == d_str]
                day_deadlines = [c for c in challenges if c["end_date"] == d_str]
                marker = f"{d}"
                if day_tasks:
                    marker += f" ({len(day_tasks)}項)"
                if day_deadlines:
                    marker += " 🚩"
                row[day_num] = marker
        rows.append(row)

    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    selected_date = st.date_input("點選日期查看當日清單", value=today)
    sel_str = selected_date.isoformat()
    st.subheader(f"{sel_str} 任務與挑戰期限")
    day_todos = [t for t in todos if t["scheduled_date"] == sel_str or t["due_date"] == sel_str]
    day_chs = [c for c in challenges if c["end_date"] == sel_str]

    if not day_todos and not day_chs:
        st.info("該日期目前沒有安排任務或挑戰期限。")
    for c in day_chs:
        st.warning(f"🚩 挑戰截止：{c['name']}")
    for t in day_todos:
        status = "✅ 已完成" if t["is_completed"] else ("⚠️ 已逾期" if sel_str < today.isoformat() else "⬜ 未完成")
        st.write(f"- {status} **{t['title']}**（優先：{t['priority']}）")


def render_expenses():
    render_hero("💰 記帳與預算追蹤", "記錄日常與目標相關花費，即時監控預算剩餘金額。")
    challenges = db.list_challenges()
    todos = db.list_todos()
    ch_options = {None: "不指定挑戰"} | {c["id"]: c["name"] for c in challenges}
    todo_options = {None: "不關聯待辦"} | {t["id"]: t["title"] for t in todos}

    with st.expander("➕ 新增支出紀錄", expanded=False):
        with st.form("create_expense_form", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            exp_date = c1.date_input("消費日期", value=date.today())
            amount = c2.number_input("金額（新台幣）", min_value=1.0, step=10.0, value=50.0)
            category = c3.selectbox("消費類別", ["飲食", "飲料", "交通", "學習材料", "生活用品", "娛樂", "其他"])
            c4, c5 = st.columns(2)
            ch_id = c4.selectbox("所屬挑戰", list(ch_options.keys()), format_func=lambda k: ch_options[k])
            todo_id = c5.selectbox("關聯待辦", list(todo_options.keys()), format_func=lambda k: todo_options[k])
            notes = st.text_input("備註")
            if st.form_submit_button("新增支出", type="primary"):
                try:
                    db.create_expense(exp_date.isoformat(), amount, category, ch_id, todo_id, notes)
                    st.success("已記錄支出！")
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))

    ym = date.today().isoformat()[:7]
    summary = db.get_monthly_expense_summary(ym)
    st.markdown(
        f'<div class="kpi-card" style="margin-bottom:1rem;"><div class="kpi-label">{ym} 當月總支出</div>'
        f'<div class="kpi-value">NT$ {summary["total"]:,.0f}</div></div>',
        unsafe_allow_html=True,
    )

    if summary["by_category"]:
        st.subheader("各消費類別支出")
        cat_df = pd.DataFrame([{"類別": k, "金額": v} for k, v in summary["by_category"].items()])
        st.bar_chart(cat_df.set_index("類別"))

    expenses = db.list_expenses()
    st.subheader("支出明細")
    if not expenses:
        st.info("目前尚無支出紀錄。")
    else:
        for e in expenses:
            with st.container(border=True):
                c1, c2, c3 = st.columns([4, 2, 1])
                c1.write(f"{e['expense_date']}｜**{e['category']}**｜NT$ {e['amount']:,.0f}｜{e['notes']}")
                c2.caption(f"挑戰：{ch_options.get(e['challenge_id'], '無')}")
                if c3.button("刪除", key=f"del_exp_{e['id']}"):
                    db.delete_expense(e["id"])
                    st.rerun()


def render_qa():
    render_hero("🤖 Groq AI 任務拆解助手", "由 Groq 高速推論即時拆解目標步驟，經你確認後一鍵匯入待辦。")

    task_challenges = [c for c in db.list_challenges() if c["challenge_type"] == "task"]
    if not task_challenges:
        st.info("請先至「🎯 目標挑戰」建立一個任務型挑戰（或點選左側「一鍵載入展示範例資料」），即可體驗 AI 任務拆解。")
    else:
        with st.container(border=True):
            ch_map = {c["id"]: c for c in task_challenges}
            c1, c2 = st.columns([3, 1])
            sel_ch_id = c1.selectbox("選擇要拆解的任務型挑戰", list(ch_map.keys()), format_func=lambda k: ch_map[k]["name"])
            daily_hours = c2.number_input("每日投入時數", min_value=0.5, max_value=12.0, value=1.0, step=0.5)
            sel_ch = ch_map[sel_ch_id]

            st.caption(f"隱私保護：僅傳送此挑戰名稱、說明與期間（{sel_ch['start_date']}～{sel_ch['end_date']}）給 Groq API，不傳送任何記帳明細。")
            if st.button("✨ 呼叫 Groq AI 產生拆解建議", type="primary"):
                with st.spinner("Groq AI 正在為你規劃步驟..."):
                    tasks, source = ai_helper.generate_task_breakdown(
                        challenge_name=sel_ch["name"],
                        description=sel_ch["description"],
                        start_date=sel_ch["start_date"],
                        end_date=sel_ch["end_date"],
                        daily_hours=daily_hours,
                        api_key=groq_api_key,
                        model=groq_model,
                    )
                st.session_state["ai_draft_tasks"] = tasks
                st.session_state["ai_draft_ch_id"] = sel_ch_id
                st.session_state["ai_draft_source"] = source

        if "ai_draft_tasks" in st.session_state and st.session_state.get("ai_draft_ch_id") == sel_ch_id:
            src = st.session_state["ai_draft_source"]
            if src == "ai":
                st.success(f"已透過 Groq（{groq_model}）產生拆解建議！你可以直接在下方表格微調後匯入：")
            elif src == "fallback":
                st.warning("Groq API 連線失敗或金鑰無效，已自動切換為固定規劃範本：")
            else:
                st.info("未填寫 Groq API Key，目前以固定規劃範本示範（填入左側金鑰即可啟用即時 AI）：")

            edited_df = st.data_editor(
                pd.DataFrame(st.session_state["ai_draft_tasks"]),
                num_rows="dynamic",
                use_container_width=True,
                key="ai_editor",
            )
            if st.button("✅ 確認並批次加入待辦清單", type="primary"):
                count = 0
                for _, row in edited_df.iterrows():
                    title = str(row.get("title", "")).strip()
                    if title:
                        db.create_todo(
                            title=title,
                            challenge_id=sel_ch_id,
                            scheduled_date=str(row.get("scheduled_date", "")) or None,
                            priority=row.get("priority", "中") if row.get("priority") in ("高", "中", "低") else "中",
                        )
                        count += 1
                del st.session_state["ai_draft_tasks"]
                st.success(f"已成功將 {count} 項建議加入待辦清單！")
                st.rerun()

    st.markdown("#### 常見操作問答")
    for faq in ai_helper.FIXED_FAQS:
        with st.expander(faq["question"]):
            st.write(faq["answer"])


if page == "🏠 首頁總覽":
    render_home()
elif page == "🎯 目標挑戰":
    render_challenges()
elif page == "✅ 待辦清單":
    render_todos()
elif page == "📅 行事曆":
    render_calendar()
elif page == "💰 記帳預算":
    render_expenses()
elif page == "🤖 AI 拆解與問答":
    render_qa()
