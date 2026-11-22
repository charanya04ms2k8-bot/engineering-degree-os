import streamlit as st
import pandas as pd
import os

# Page settings
st.set_page_config(
    page_title="My Engineering Degree OS",
    page_icon="🎓",
    layout="wide"
)

# Load data
DATA_FOLDER = "data"

def load_data(filename):
    path = os.path.join(DATA_FOLDER, filename)
    if os.path.exists(path):
        return pd.read_csv(path)
    return pd.DataFrame()

semesters = load_data("semesters.csv")
courses = load_data("courses.csv")
assessments = load_data("assessments.csv")
checklist = load_data("checklist.csv")

# Sidebar
st.sidebar.title("🎓 Engineering Degree OS")
page = st.sidebar.radio(
    "Navigation",
    [
        "Dashboard",
        "Semesters",
        "Courses & Syllabus",
        "University Syllabus",
        "Academic Calendar",
        "Internal Assessments",
        "Status Tracker",
        "Scorecard",
        "Plan & Checklist",
        "Ask Degree AI",
        "Data Admin"
    ]
)

# Dashboard
if page == "Dashboard":
    st.title("🎓 My Engineering Degree OS")
    st.subheader("Your complete engineering journey in one place")

    total_semesters = 8
    completed = 3
    progress = completed / total_semesters

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Semesters", "8")
    col2.metric("Current Semester", "Semester 4")
    col3.metric("Degree Progress", f"{progress:.0%}")

    st.progress(progress)

    st.markdown("---")
    st.subheader("📚 Course Overview")

    if not courses.empty:
        st.dataframe(courses, use_container_width=True)
    else:
        st.info("No course data available.")

    st.subheader("📝 Upcoming Assessments")

    if not assessments.empty:
        st.dataframe(assessments, use_container_width=True)
    else:
        st.info("No assessment data available.")

# Semesters
elif page == "Semesters":
    st.title("📚 Semester Overview")

    if not semesters.empty:
        st.dataframe(semesters, use_container_width=True)
    else:
        st.info("Semester data not found.")

# Courses
elif page == "Courses & Syllabus":
    st.title("📖 Courses & Syllabus")

    if not courses.empty:
        semester_list = courses["semester"].unique()
        selected = st.selectbox("Select Semester", semester_list)

        filtered = courses[courses["semester"] == selected]
        st.dataframe(filtered, use_container_width=True)
    else:
        st.info("No courses available.")

# University Syllabus
elif page == "University Syllabus":
    st.title("🏛️ University Syllabus")
    st.info("University syllabus and reference information will be added here.")

# Academic Calendar
elif page == "Academic Calendar":
    st.title("📅 Academic Calendar")
    st.info("Academic dates, holidays and leave information will be added here.")

# Assessments
elif page == "Internal Assessments":
    st.title("📝 Internal Assessments")

    if not assessments.empty:
        st.dataframe(assessments, use_container_width=True)
    else:
        st.info("No assessments available.")

# Status Tracker
elif page == "Status Tracker":
    st.title("📊 Course Status Tracker")

    if not courses.empty:
        st.dataframe(courses, use_container_width=True)
    else:
        st.info("No courses available.")

# Scorecard
elif page == "Scorecard":
    st.title("🏆 Scorecard")
    st.info("Your marks, grades and semester averages will appear here.")

# Checklist
elif page == "Plan & Checklist":
    st.title("✅ Plan & Checklist")

    if not checklist.empty:
        st.dataframe(checklist, use_container_width=True)
    else:
        st.info("No checklist tasks available.")

# AI Chat
elif page == "Ask Degree AI":
    st.title("🤖 Ask Degree AI")

    question = st.text_input("Ask a question about your degree")

    if st.button("Ask"):
        if question:
            st.write("Your question:", question)
            st.info(
                "AI assistant setup will be added in a later phase. "
                "For now, check the Courses, Semesters and Assessments sections."
            )

# Data Admin
elif page == "Data Admin":
    st.title("⚙️ Data Admin")
    st.write("Your app uses CSV files to store data.")
    st.write("You can manage your data files inside the data folder.")
    st.success("Data folder connected.")