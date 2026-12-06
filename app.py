"""My Engineering Degree OS - single-file, CSV-driven Streamlit app."""
import os
import re
from datetime import date

import pandas as pd
import streamlit as st

st.set_page_config(page_title="My Engineering Degree OS", page_icon="🎓", layout="wide")

DATA_FOLDER = "data"
TODAY = pd.Timestamp(date.today())
STATUSES = ["Not Started", "In Progress", "Completed"]
PLAN_STATUSES = ["Not Started", "In Progress", "Done"]
FALLBACK = "I cannot verify that from the current Degree OS data."

# key -> (accepted file stems, expected columns)
TABLES = {
    "semesters": (["semesters"], ["semester", "status", "total_credits", "completed_credits"]),
    "courses": (["courses"], ["semester", "course_code", "course_name", "credits", "syllabus", "status"]),
    "calendar": (["academic_calendar"], ["academic_year", "semester", "date", "event_type", "title"]),
    "assessments": (["assessments"], ["semester", "course_code", "assessment_type", "date", "max_marks", "status"]),
    "scores": (["scores"], ["semester", "course_code", "assessment_type", "score", "max_marks", "grade"]),
    "checklist": (["plan_checklist", "checklist"], ["category", "item", "target_date", "status", "notes"]),
    "programme": (["programme"], ["field", "value"]),
}
NUMERIC_FILL0 = ["credits", "total_credits", "completed_credits"]
NUMERIC = ["score", "max_marks"]


# ---------------------------------------------------------------- data layer
def find_path(key):
    stems, _ = TABLES[key]
    for stem in stems:
        for ext in (".csv", ".csv.txt"):  # tolerates Windows hidden-extension mistakes
            p = os.path.join(DATA_FOLDER, stem + ext)
            if os.path.exists(p):
                return p
    return None


def norm_status(s):
    s = str(s).strip().lower()
    if s in ("completed", "complete", "done"):
        return "Completed"
    if s in ("in progress", "in-progress", "ongoing"):
        return "In Progress"
    return "Not Started"


def get(key, warn=True):
    stems, cols = TABLES[key]
    empty = pd.DataFrame(columns=cols)
    path = find_path(key)
    if path is None:
        if warn:
            st.warning(f"⚠️ `{stems[0]}.csv` was not found in the `{DATA_FOLDER}/` folder. "
                       "Add it, or create it in Data Admin.")
        return empty
    try:
        df = pd.read_csv(path)
    except Exception as e:  # noqa: BLE001
        if warn:
            st.warning(f"⚠️ Could not read `{os.path.basename(path)}`: {e}")
        return empty
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    for c in cols:
        if c not in df.columns:
            df[c] = None
    if "semester" in df.columns:
        nums = df["semester"].astype(str).str.extract(r"(\d+)")[0]
        df["semester"] = pd.to_numeric(nums, errors="coerce").astype("Int64")
    for c in NUMERIC_FILL0:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
    for c in NUMERIC:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    if key in ("semesters", "courses"):
        df["status"] = df["status"].apply(norm_status)
    if key == "checklist":
        df["status"] = df["status"].apply(
            lambda s: {"Completed": "Done", "In Progress": "In Progress"}.get(norm_status(s), "Not Started"))
    return df


def save(key, df):
    os.makedirs(DATA_FOLDER, exist_ok=True)
    path = find_path(key) or os.path.join(DATA_FOLDER, TABLES[key][0][0] + ".csv")
    df.to_csv(path, index=False)


def dt(series):
    return pd.to_datetime(series, errors="coerce")


def upcoming(df, col, mask=None):
    """Rows with date >= today (and optional mask), soonest first, with a _d column."""
    if df.empty:
        return df
    d = dt(df[col])
    keep = d >= TODAY
    if mask is not None:
        keep = keep & mask
    out = df[keep].copy()
    out["_d"] = d[keep]
    return out.sort_values("_d")


def is_holiday(cal):
    return cal["event_type"].astype(str).str.contains("holiday|leave", case=False, na=False)


def is_open_assessment(asm):
    return ~asm["status"].astype(str).str.strip().str.lower().isin(["done", "completed", "cancelled"])


def current_semester(sem):
    if sem.empty:
        return None
    ip = sem[sem["status"] == "In Progress"]["semester"].dropna()
    if len(ip):
        return int(ip.min())
    nc = sem[sem["status"] != "Completed"]["semester"].dropna()
    if len(nc):
        return int(nc.min())
    mx = sem["semester"].max()
    return None if pd.isna(mx) else int(mx)


def score_pct(sco):
    sc = sco.dropna(subset=["score", "max_marks"])
    total = sc["max_marks"].sum()
    return None if total == 0 else sc["score"].sum() / total * 100


def health(row):
    if str(row["status"]) == "Done":
        return "Done"
    d = pd.to_datetime(row["target_date"], errors="coerce")
    if pd.isna(d):
        return "No date"
    if d < TODAY:
        return "Overdue"
    if (d - TODAY).days <= 7:
        return "Due Soon"
    return "On Track"


def semester_options(sem, crs):
    nums = set(sem["semester"].dropna().astype(int)) | set(crs["semester"].dropna().astype(int))
    return sorted(nums) or list(range(1, 9))


# ---------------------------------------------------------------- pages
def page_dashboard():
    sem, asm, cal, sco = get("semesters"), get("assessments"), get("calendar"), get("scores")
    st.title("🎓 My Engineering Degree OS")
    st.caption("Your complete engineering journey in one place")
    total, done = sem["total_credits"].sum(), sem["completed_credits"].sum()
    pct = done / total if total else 0
    cur = current_semester(sem)
    sp = score_pct(sco)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Current semester", f"Semester {cur}" if cur else "—")
    c2.metric("Degree completion", f"{pct * 100:.0f}%")
    c3.metric("Credits completed", f"{int(done)} / {int(total)}")
    c4.metric("Score (prototype %)", f"{sp:.1f}%" if sp is not None else "—")
    st.progress(min(max(pct, 0.0), 1.0))

    a, b = st.columns(2)
    with a.container(border=True):
        st.subheader("📝 Next assessment")
        up = upcoming(asm, "date", is_open_assessment(asm)) if not asm.empty else asm
        if up.empty:
            st.write("No upcoming assessments.")
        else:
            r = up.iloc[0]
            st.write(f"**{r['assessment_type']}** · {r['course_code']}")
            st.write(f"{r['_d']:%a, %d %b %Y} · in {(r['_d'] - TODAY).days} days")
    with b.container(border=True):
        st.subheader("🏖️ Next holiday / leave")
        up = upcoming(cal, "date", is_holiday(cal)) if not cal.empty else cal
        if up.empty:
            st.write("No upcoming holidays.")
        else:
            r = up.iloc[0]
            st.write(f"**{r['title']}**")
            st.write(f"{r['_d']:%a, %d %b %Y} · in {(r['_d'] - TODAY).days} days")

    st.subheader("📊 Semester progress (% credits completed)")
    if sem.empty:
        st.info("No semester data available.")
    else:
        chart = sem.copy()
        chart["progress_%"] = chart.apply(
            lambda r: r["completed_credits"] / r["total_credits"] * 100 if r["total_credits"] else 0, axis=1)
        chart["semester"] = chart["semester"].astype(str)
        st.bar_chart(chart.set_index("semester")["progress_%"])


def page_semesters():
    st.header("📚 Semesters")
    sem, crs = get("semesters"), get("courses")
    if sem.empty:
        return
    nums = sorted(sem["semester"].dropna().astype(int).unique())
    for i in range(0, len(nums), 4):
        cols = st.columns(4)
        for col, n in zip(cols, nums[i:i + 4]):
            r = sem[sem["semester"] == n].iloc[0]
            tot, dn = r["total_credits"], r["completed_credits"]
            with col.container(border=True):
                st.subheader(f"Semester {n}")
                st.caption(r["status"])
                st.write(f"{int((crs['semester'] == n).sum())} courses · {int(dn)}/{int(tot)} credits")
                st.progress(min(max(dn / tot if tot else 0, 0.0), 1.0))
    st.divider()
    pick = st.selectbox("Semester details", nums, format_func=lambda n: f"Semester {n}")
    st.dataframe(crs[crs["semester"] == pick][["course_code", "course_name", "credits", "status"]],
                 hide_index=True)


def page_courses():
    st.header("📖 Courses & Syllabus")
    sem, crs = get("semesters"), get("courses")
    opts = semester_options(sem, crs)
    cur = current_semester(sem)
    pick = st.selectbox("Semester", opts, index=opts.index(cur) if cur in opts else 0,
                        format_func=lambda n: f"Semester {n}")
    view = crs[crs["semester"] == pick]
    if view.empty:
        st.info("No courses for this semester yet. Add some in Data Admin.")
        return
    st.dataframe(view[["course_code", "course_name", "credits", "syllabus", "status"]], hide_index=True)
    st.caption(f"{len(view)} courses · {int(view['credits'].sum())} credits")


def page_university_syllabus():
    st.header("🏛️ University Syllabus")
    sem, crs, prog = get("semesters"), get("courses"), get("programme", warn=False)
    vals = dict(zip(prog["field"].astype(str), prog["value"].astype(str))) if not prog.empty else {}
    st.write(f"**Total semesters:** {len(sem)}")
    st.write(f"**Expected credits (from semesters data):** {int(sem['total_credits'].sum())}")
    st.write(f"**Courses listed:** {len(crs)}")
    name = st.text_input("Programme name", vals.get("programme_name", "") if vals.get("programme_name") != "nan" else "")
    src = st.text_input("Syllabus source / reference (URL or document name)",
                        vals.get("source_reference", "") if vals.get("source_reference") != "nan" else "")
    if st.button("Save programme details"):
        save("programme", pd.DataFrame({"field": ["programme_name", "source_reference"], "value": [name, src]}))
        st.success("Saved.")
    st.caption("Only enter regulations you have verified from the official university document.")


def page_calendar():
    st.header("🗓️ Academic / Leave Calendar")
    cal = get("calendar")
    if cal.empty:
        return
    years = sorted(cal["academic_year"].dropna().astype(str).unique())
    c1, c2, c3 = st.columns(3)
    yr = c1.selectbox("Academic year", ["All"] + years)
    sems = sorted(cal["semester"].dropna().astype(int).unique())
    sm = c2.selectbox("Semester", ["All"] + sems)
    types = sorted(cal["event_type"].dropna().astype(str).unique())
    ty = c3.selectbox("Event type", ["All"] + types)
    view = cal.copy()
    if yr != "All":
        view = view[view["academic_year"].astype(str) == yr]
    if sm != "All":
        view = view[view["semester"] == sm]
    if ty != "All":
        view = view[view["event_type"].astype(str) == ty]
    view = view.assign(_d=dt(view["date"])).sort_values("_d").drop(columns="_d")
    st.dataframe(view, hide_index=True)


def page_assessments():
    st.header("📝 Internal Assessments")
    asm, sem, crs = get("assessments"), get("semesters"), get("courses")
    if asm.empty:
        return
    c1, c2 = st.columns(2)
    sm = c1.selectbox("Semester", ["All"] + semester_options(sem, crs))
    types = sorted(asm["assessment_type"].dropna().astype(str).unique())
    ty = c2.selectbox("Type", ["All"] + types)
    view = asm.copy()
    if sm != "All":
        view = view[view["semester"] == sm]
    if ty != "All":
        view = view[view["assessment_type"].astype(str) == ty]
    up = upcoming(view, "date", is_open_assessment(view)) if not view.empty else view
    if not up.empty:
        r = up.iloc[0]
        st.info(f"Next: **{r['assessment_type']}** ({r['course_code']}) on {r['_d']:%d %b %Y}")
    view = view.assign(_d=dt(view["date"])).sort_values("_d").drop(columns="_d")
    st.dataframe(view, hide_index=True)


def page_status():
    st.header("🚦 Status Tracker")
    sem, crs = get("semesters"), get("courses")
    opts = semester_options(sem, crs)
    cur = current_semester(sem)
    pick = st.selectbox("Semester", opts, index=opts.index(cur) if cur in opts else 0,
                        format_func=lambda n: f"Semester {n}")
    view = crs[crs["semester"] == pick]
    counts = view["status"].value_counts().reindex(STATUSES, fill_value=0)
    c1, c2, c3 = st.columns(3)
    for col, s in zip((c1, c2, c3), STATUSES):
        col.metric(s, int(counts[s]))
    n = len(view)
    st.progress(counts["Completed"] / n if n else 0.0)
    st.caption(f"{int(counts['Completed'])} of {n} courses completed")
    st.dataframe(view[["course_code", "course_name", "status"]], hide_index=True)
    st.caption("Change a course status in Data Admin → courses.")
    st.subheader("All semesters")
    if not crs.empty:
        pivot = crs.pivot_table(index="semester", columns="status", values="course_code",
                                aggfunc="count", fill_value=0).reindex(columns=STATUSES, fill_value=0)
        st.dataframe(pivot)


def page_scorecard():
    st.header("🏆 Scorecard")
    sco = get("scores")
    sc = sco.dropna(subset=["score", "max_marks"])
    if sc.empty:
        st.info("No scores yet. Add rows in Data Admin → scores.")
        return
    st.caption("Prototype score percentage = total score ÷ total max marks × 100. "
               "This is NOT an official university CGPA.")
    overall = score_pct(sc)
    st.metric("Overall prototype score %", f"{overall:.1f}%")
    per = sc.groupby("semester").agg(score=("score", "sum"), max_marks=("max_marks", "sum"))
    per["prototype_score_%"] = (per["score"] / per["max_marks"] * 100).round(1)
    per["cumulative_%"] = (per["score"].cumsum() / per["max_marks"].cumsum() * 100).round(1)
    st.dataframe(per)
    st.bar_chart(per["prototype_score_%"])
    pick = st.selectbox("Semester detail", sorted(sc["semester"].dropna().astype(int).unique()),
                        format_func=lambda n: f"Semester {n}")
    st.dataframe(sc[sc["semester"] == pick], hide_index=True)


def page_plan():
    st.header("✅ Plan & Checklist")
    df = get("checklist")
    if df.empty:
        st.info("No checklist items yet. Add some in Data Admin → checklist.")
        return
    cols5 = TABLES["checklist"][1]
    df["health"] = df.apply(health, axis=1)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total items", len(df))
    m2.metric("Done", int((df["health"] == "Done").sum()))
    m3.metric("Due soon", int((df["health"] == "Due Soon").sum()))
    m4.metric("Overdue", int((df["health"] == "Overdue").sum()))

    t1, t2, t3, t4 = st.tabs(["This Week", "Semester Milestones", "Degree Milestones", "All items (edit)"])
    show = ["category", "item", "target_date", "status", "health", "notes"]
    with t1:
        wk = df[df["health"].isin(["Due Soon", "Overdue"])]
        st.dataframe(wk[show], hide_index=True) if len(wk) else st.success("Nothing due in the next 7 days 🎉")
    sem_cats = ["semester preparation", "assessments", "labs", "projects"]
    is_sem = df["category"].astype(str).str.lower().isin(sem_cats)
    with t2:
        st.dataframe(df[is_sem][show], hide_index=True)
    with t3:
        st.dataframe(df[~is_sem][show], hide_index=True)
    with t4:
        edited = st.data_editor(
            df[cols5], num_rows="dynamic", key="plan_editor",
            column_config={"status": st.column_config.SelectboxColumn("status", options=PLAN_STATUSES),
                           "target_date": st.column_config.TextColumn("target_date", help="YYYY-MM-DD")})
        if st.button("💾 Save checklist"):
            save("checklist", edited[cols5])
            st.success("Saved.")
            st.rerun()


# ---------------------------------------------------------------- chatbot
SYSTEM = ("You are Degree AI. Answer only from the supplied degree data. Do not invent university rules, dates, "
          "marks, formulas or syllabus content. If the requested information is missing, say: " + FALLBACK +
          " Keep answers concise and student-friendly.")


def secret(name):
    try:
        return st.secrets.get(name)
    except Exception:  # noqa: BLE001
        return None


def build_context(d):
    labels = [("semesters", "Semesters"), ("courses", "Courses"), ("calendar", "Calendar"),
              ("assessments", "Assessments"), ("scores", "Scores"), ("checklist", "Plan")]
    return "\n".join(f"## {lab}\n{d[k].to_csv(index=False)}" for k, lab in labels)


def ask_gemini(q, ctx):
    key = secret("GEMINI_API_KEY")
    if not key:
        return None
    try:
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=key)
        r = client.models.generate_content(
            model=secret("GEMINI_MODEL") or "gemini-2.5-flash",
            contents=f"DEGREE DATA:\n{ctx}\n\nQUESTION: {q}",
            config=types.GenerateContentConfig(system_instruction=SYSTEM))
        return r.text
    except Exception:  # noqa: BLE001
        return None


def local_answer(q, d):
    ql = q.lower()
    m = re.search(r"sem(?:ester)?\s*(\d+)", ql)
    sem_no = int(m.group(1)) if m else None
    crs, cal, asm, chk, sem = d["courses"], d["calendar"], d["assessments"], d["checklist"], d["semesters"]

    if re.search(r"holiday|leave|day off", ql):
        up = upcoming(cal, "date", is_holiday(cal)) if not cal.empty else cal
        if up.empty:
            return "No upcoming holiday or leave found in the calendar data.", "Calendar"
        r = up.iloc[0]
        return f"Next holiday/leave: **{r['title']}** on {r['_d']:%d %b %Y} ({(r['_d'] - TODAY).days} days away).", "Calendar"

    if re.search(r"checklist|to-?do|tasks?\b|plan\b", ql):
        pend = chk[chk["status"] != "Done"]
        if pend.empty:
            return "All checklist items are done. 🎉", "Plan"
        lines = [f"- {r['item']} — {r['status']} (target {r['target_date']})" for _, r in pend.head(8).iterrows()]
        return f"{len(pend)} checklist items pending:\n" + "\n".join(lines), "Plan"

    if re.search(r"incomplete|left|remaining|pending|not completed|yet to", ql) and re.search(r"course|subject|sem", ql):
        n = sem_no or current_semester(sem)
        rows = crs[(crs["semester"] == n) & (crs["status"] != "Completed")]
        if rows.empty:
            return f"No incomplete courses found for Semester {n}.", "Courses"
        lines = [f"- {r['course_code']} — {r['course_name']} ({r['status']})" for _, r in rows.iterrows()]
        return f"Incomplete courses in Semester {n}:\n" + "\n".join(lines), "Courses"

    if re.search(r"next|upcoming|when", ql) and re.search(
            r"\bia\s?\d?\b|assessment|internal|exam|assignment|test|review|lab", ql):
        view = asm if sem_no is None else asm[asm["semester"] == sem_no]
        up = upcoming(view, "date", is_open_assessment(view)) if not view.empty else view
        if up.empty:
            return "No upcoming assessments found in the data.", "Assessments"
        r = up.iloc[0]
        return (f"Next assessment: **{r['assessment_type']}** for {r['course_code']} on "
                f"{r['_d']:%d %b %Y} (max marks: {r['max_marks']})."), "Assessments"

    if re.search(r"topic|syllabus|cover|contain|unit", ql):
        for _, r in crs.iterrows():
            code, name = str(r["course_code"]).lower(), str(r["course_name"]).lower()
            if (code not in ("", "nan") and code in ql) or (name not in ("", "nan") and name in ql):
                syl = r["syllabus"]
                if pd.isna(syl) or not str(syl).strip():
                    return FALLBACK, "Courses"
                return f"**{r['course_name']}** topics: {syl}", "Courses"

    if re.search(r"status|progress|how far", ql) and sem_no:
        view = crs[crs["semester"] == sem_no]
        if not view.empty:
            c = view["status"].value_counts()
            return (f"Semester {sem_no}: {c.get('Completed', 0)} completed, {c.get('In Progress', 0)} in progress, "
                    f"{c.get('Not Started', 0)} not started."), "Courses"
    return None


def page_chat():
    st.header("🤖 Ask Degree AI")
    d = {k: get(k, warn=False) for k in TABLES}
    has_key = bool(secret("GEMINI_API_KEY"))
    st.caption("Gemini connected ✅" if has_key else "AI API not connected — answering from your data with local logic.")
    st.caption("Try: “What courses are still incomplete in Semester 3?” · “When is my next IA?” · "
               "“Show my next holiday” · “What topics are in Data Structures?”")
    if "chat" not in st.session_state:
        st.session_state.chat = []
    for msg in st.session_state.chat:
        with st.chat_message(msg["role"]):
            st.markdown(msg["text"])
            if msg.get("source"):
                st.caption(f"Data used: {msg['source']}")
    q = st.chat_input("Ask about your degree…")
    if q:
        st.session_state.chat.append({"role": "user", "text": q})
        res = local_answer(q, d)
        if res:
            ans, src = res
        else:
            g = ask_gemini(q, build_context(d))
            ans, src = (g, "Degree data (Gemini)") if g else (FALLBACK + ("" if has_key else "  \n*AI API not connected.*"), None)
        st.session_state.chat.append({"role": "assistant", "text": ans, "source": src})
        st.rerun()


def page_admin():
    st.header("🛠️ Data Admin")
    key = st.selectbox("Table", list(TABLES), format_func=lambda k: TABLES[k][0][0] + ".csv")
    df = get(key, warn=False)
    path = find_path(key)
    st.caption(f"File: `{path or os.path.join(DATA_FOLDER, TABLES[key][0][0] + '.csv')}`"
               + ("" if path else " (will be created on save)"))
    edited = st.data_editor(df, num_rows="dynamic", key=f"admin_{key}")
    if st.button("💾 Save changes"):
        save(key, edited)
        st.success("Saved. Other pages will show the update.")


# ---------------------------------------------------------------- navigation
PAGES = {
    "Dashboard": page_dashboard,
    "Semesters": page_semesters,
    "Courses & Syllabus": page_courses,
    "University Syllabus": page_university_syllabus,
    "Academic / Leave Calendar": page_calendar,
    "Internal Assessments": page_assessments,
    "Status Tracker": page_status,
    "Scorecard": page_scorecard,
    "Plan & Checklist": page_plan,
    "Ask Degree AI": page_chat,
    "Data Admin": page_admin,
}

st.sidebar.title("🎓 Engineering Degree OS")
choice = st.sidebar.radio("Navigation", list(PAGES))
PAGES[choice]()