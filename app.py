import calendar
import os
from datetime import date, datetime, timedelta

import pandas as pd
import streamlit as st

import ai_helper
import db

st.set_page_config(page_title="明天再說？——目標挑戰與生活管理助手", layout="wide")
db.init_db()

st.sidebar.title("明天再說？")
st.sidebar.caption("不用今天做完，先開始一小步。")
page = st.sidebar.radio(
    "主要導覽",
    ["首頁", "挑戰", "待辦", "行事曆", "記帳", "問答"],
)

with st.sidebar.expander("AI 設定（選填）"):
    api_key = st.text_input(
        "OpenAI 相容 API Key",
        value=os.environ.get("OPENAI_API_KEY", ""),
        type="password",
        help="未填寫時，AI 任務拆解將自動切換為固定規劃範本。",
    )


def render_home():
    st.title("首頁摘要")
    today_str = date.today().isoformat()
    ym = today_str[:7]

    st.subheader("今天先做一件事")
    rec = db.get_recommended_first_task(today_str=today_str)
    if rec:
        st.info(
            f"優先推薦：**{rec['title']}**｜優先程度：{rec['priority']}｜"
            f"預計執行：{rec['scheduled_date'] or '未排定'}｜截止：{rec['due_date'] or '未設定'}"
        )
    else:
        st.success("目前沒有未完成的待辦事項，可以前往「挑戰」建立新目標！")

    col1, col2, col3 = st.columns(3)
    todos = db.list_todos()
    today_todos = [t for t in todos if t["scheduled_date"] == today_str and t["is_completed"] == 0]
    overdue_todos = [
        t for t in todos
        if t["is_completed"] == 0 and ((t["due_date"] and t["due_date"] < today_str) or (t["scheduled_date"] and t["scheduled_date"] < today_str))
    ]
    monthly = db.get_monthly_expense_summary(ym)

    col1.metric("今日待辦", len(today_todos))
    col2.metric("已逾期事項", len(overdue_todos))
    col3.metric(f"{ym} 累計支出", f"NT$ {monthly['total']:,.0f}")

    st.subheader("進行中的挑戰")
    active_challenges = db.list_challenges(status="active")
    if not active_challenges:
        st.write("尚未建立進行中的挑戰。")
    else:
        for ch in active_challenges:
            with st.container(border=True):
                c1, c2 = st.columns([3, 1])
                c1.markdown(f"**{ch['name']}**（{'任務型' if ch['challenge_type'] == 'task' else '預算型'}）")
                c1.caption(f"{ch['start_date']} ～ {ch['end_date']}｜{ch['description']}")
                if ch["challenge_type"] == "task":
                    prog = db.get_task_challenge_progress(ch["id"])
                    c2.write(prog["label"])
                    if prog["ratio"] is not None:
                        st.progress(prog["ratio"])
                else:
                    bstat = db.get_budget_challenge_status(ch["id"], today_str=today_str)
                    c2.write(bstat["result"])
                    st.caption(
                        f"已花費 NT$ {bstat['spent']:,.0f} / 預算 NT$ {bstat['budget']:,.0f}｜"
                        f"剩餘天數：{bstat['days_left']} 天"
                    )


def render_challenges():
    st.title("目標挑戰管理")
    with st.expander("新增目標挑戰", expanded=False):
        with st.form("create_challenge_form", clear_on_submit=True):
            name = st.text_input("挑戰名稱", placeholder="例如：七天完成期末提案")
            ctype = st.selectbox("挑戰類型", ["task", "budget"], format_func=lambda x: "任務型" if x == "task" else "預算型")
            desc = st.text_area("目標說明")
            c1, c2, c3 = st.columns(3)
            start_d = c1.date_input("開始日期", value=date.today())
            end_d = c2.date_input("截止日期", value=date.today() + timedelta(days=7))
            budget = c3.number_input("預算金額（新台幣）", min_value=0.0, step=50.0, value=0.0)
            submitted = st.form_submit_button("建立挑戰")
            if submitted:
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
            type_label = "任務型" if ch["challenge_type"] == "task" else "預算型"
            top1.markdown(f"### {ch['name']} `{type_label}` `{ch['status']}`")
            top1.caption(f"期間：{ch['start_date']} ～ {ch['end_date']}｜{ch['description']}")

            if ch["challenge_type"] == "task":
                prog = db.get_task_challenge_progress(ch["id"])
                top2.metric("任務進度", prog["label"])
            else:
                bstat = db.get_budget_challenge_status(ch["id"])
                top2.metric("累計花費 / 預算", f"{bstat['spent']:.0f} / {bstat['budget']:.0f}")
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

            if top3.button("刪除挑戰（保留待辦與支出）", key=f"del_ch_{ch['id']}"):
                db.delete_challenge(ch["id"])
                st.warning("已刪除挑戰，原有待辦與支出已解除關聯並保留。")
                st.rerun()


def render_todos():
    st.title("待辦事項管理")
    challenges = db.list_challenges()
    ch_options = {None: "不指定挑戰"}
    for ch in challenges:
        ch_options[ch["id"]] = ch["name"]

    with st.expander("新增待辦事項", expanded=False):
        with st.form("create_todo_form", clear_on_submit=True):
            title = st.text_input("任務名稱", placeholder="例如：畫出系統流程圖")
            c1, c2, c3, c4 = st.columns(4)
            ch_id = c1.selectbox("所屬挑戰", list(ch_options.keys()), format_func=lambda k: ch_options[k])
            use_sched = c2.checkbox("設定預計執行日期", value=True)
            sched_d = c2.date_input("預計執行日期", value=date.today()) if use_sched else None
            use_due = c3.checkbox("設定截止日期", value=False)
            due_d = c3.date_input("截止日期", value=date.today() + timedelta(days=3)) if use_due else None
            priority = c4.selectbox("優先程度", ["高", "中", "低"], index=1)
            notes = st.text_input("備註")
            if st.form_submit_button("新增待辦"):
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

    for t in todos:
        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([1, 4, 2, 1])
            done = c1.checkbox("完成", value=bool(t["is_completed"]), key=f"done_{t['id']}")
            if done != bool(t["is_completed"]):
                db.update_todo(t["id"], is_completed=1 if done else 0)
                st.rerun()
            ch_name = ch_options.get(t["challenge_id"], "獨立待辦")
            c2.markdown(f"**{t['title']}**｜`{t['priority']}`｜{ch_name}")
            c2.caption(f"執行：{t['scheduled_date'] or '未排定'}｜截止：{t['due_date'] or '未設定'}｜{t['notes']}")
            if c4.button("刪除", key=f"del_todo_{t['id']}"):
                db.delete_todo(t["id"])
                st.rerun()


def render_calendar():
    st.title("行事曆")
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
                    marker += " [截止]"
                row[day_num] = marker
        rows.append(row)

    st.table(pd.DataFrame(rows))

    selected_date = st.date_input("點選日期查看當日清單", value=today)
    sel_str = selected_date.isoformat()
    st.subheader(f"{sel_str} 任務與挑戰期限")
    day_todos = [t for t in todos if t["scheduled_date"] == sel_str or t["due_date"] == sel_str]
    day_chs = [c for c in challenges if c["end_date"] == sel_str]

    if not day_todos and not day_chs:
        st.info("該日期目前沒有安排任務或挑戰期限。")
    for c in day_chs:
        st.warning(f"挑戰截止：{c['name']}")
    for t in day_todos:
        status = "已完成" if t["is_completed"] else ("已逾期" if sel_str < today.isoformat() else "未完成")
        st.write(f"- [{status}] {t['title']}（優先：{t['priority']}）")


def render_expenses():
    st.title("記帳與預算追蹤")
    challenges = db.list_challenges()
    todos = db.list_todos()
    ch_options = {None: "不指定挑戰"} | {c["id"]: c["name"] for c in challenges}
    todo_options = {None: "不關聯待辦"} | {t["id"]: t["title"] for t in todos}

    with st.expander("新增支出紀錄", expanded=False):
        with st.form("create_expense_form", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            exp_date = c1.date_input("消費日期", value=date.today())
            amount = c2.number_input("金額（新台幣）", min_value=1.0, step=10.0, value=50.0)
            category = c3.selectbox("消費類別", ["飲食", "飲料", "交通", "學習材料", "生活用品", "娛樂", "其他"])
            c4, c5 = st.columns(2)
            ch_id = c4.selectbox("所屬挑戰", list(ch_options.keys()), format_func=lambda k: ch_options[k])
            todo_id = c5.selectbox("關聯待辦", list(todo_options.keys()), format_func=lambda k: todo_options[k])
            notes = st.text_input("備註")
            if st.form_submit_button("新增支出"):
                try:
                    db.create_expense(exp_date.isoformat(), amount, category, ch_id, todo_id, notes)
                    st.success("已記錄支出！")
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))

    ym = date.today().isoformat()[:7]
    summary = db.get_monthly_expense_summary(ym)
    st.metric(f"{ym} 當月總支出", f"NT$ {summary['total']:,.0f}")

    if summary["by_category"]:
        st.subheader("各消費類別支出")
        cat_df = pd.DataFrame(
            [{"類別": k, "金額": v} for k, v in summary["by_category"].items()]
        )
        st.bar_chart(cat_df.set_index("類別"))

    expenses = db.list_expenses()
    st.subheader("支出明細")
    if not expenses:
        st.info("目前尚無支出紀錄。")
    else:
        for e in expenses:
            c1, c2, c3 = st.columns([4, 2, 1])
            c1.write(f"{e['expense_date']}｜**{e['category']}**｜NT$ {e['amount']:,.0f}｜{e['notes']}")
            c2.caption(f"挑戰：{ch_options.get(e['challenge_id'], '無')}")
            if c3.button("刪除", key=f"del_exp_{e['id']}"):
                db.delete_expense(e["id"])
                st.rerun()


def render_qa():
    st.title("問答與 AI 任務拆解助手")
    st.subheader("AI 任務拆解（確認後才匯入待辦）")

    task_challenges = [c for c in db.list_challenges() if c["challenge_type"] == "task"]
    if not task_challenges:
        st.info("請先至「挑戰」頁面建立一個任務型挑戰，再使用 AI 任務拆解功能。")
    else:
        ch_map = {c["id"]: c for c in task_challenges}
        sel_ch_id = st.selectbox("選擇要拆解的任務型挑戰", list(ch_map.keys()), format_func=lambda k: ch_map[k]["name"])
        sel_ch = ch_map[sel_ch_id]
        daily_hours = st.number_input("每天大約可投入幾小時？", min_value=0.5, max_value=12.0, value=1.0, step=0.5)

        st.caption(f"將僅傳送此挑戰資訊（名稱、說明、期間 {sel_ch['start_date']}～{sel_ch['end_date']}），不傳送記帳明細。")
        if st.button("產生拆解建議"):
            tasks, source = ai_helper.generate_task_breakdown(
                challenge_name=sel_ch["name"],
                description=sel_ch["description"],
                start_date=sel_ch["start_date"],
                end_date=sel_ch["end_date"],
                daily_hours=daily_hours,
                api_key=api_key,
            )
            st.session_state["ai_draft_tasks"] = tasks
            st.session_state["ai_draft_ch_id"] = sel_ch_id
            st.session_state["ai_draft_source"] = source

        if "ai_draft_tasks" in st.session_state and st.session_state.get("ai_draft_ch_id") == sel_ch_id:
            src = st.session_state["ai_draft_source"]
            if src == "ai":
                st.success("已透過 LLM 產生任務拆解建議，請確認後匯入：")
            elif src == "fallback":
                st.warning("AI API 連線失敗或未回應，已自動切換為固定規劃範本：")
            else:
                st.info("未填寫 API Key，目前使用固定規劃範本產生建議：")

            edited_df = st.data_editor(
                pd.DataFrame(st.session_state["ai_draft_tasks"]),
                num_rows="dynamic",
                use_container_width=True,
                key="ai_editor",
            )
            if st.button("確認並批次加入待辦清單"):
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

    st.divider()
    st.subheader("常見操作問答")
    for faq in ai_helper.FIXED_FAQS:
        with st.expander(faq["question"]):
            st.write(faq["answer"])


if page == "首頁":
    render_home()
elif page == "挑戰":
    render_challenges()
elif page == "待辦":
    render_todos()
elif page == "行事曆":
    render_calendar()
elif page == "記帳":
    render_expenses()
elif page == "問答":
    render_qa()
