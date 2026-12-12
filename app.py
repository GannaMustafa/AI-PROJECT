import os
import sys
import time
import html
from pathlib import Path

import streamlit as st
import pandas as pd
import plotly.express as px


PROJECT_ROOT = Path(__file__).resolve().parent
MEMBER4_DIR = PROJECT_ROOT / "Member4_Final"
MEMBER5_DIR = PROJECT_ROOT / "ZEMAS_Final_Version" / "member5_v2"
RESULTS_DIR = MEMBER5_DIR / "results"

# Set module search priority:
# Member 5 first, then Member 4, then the project root.
for folder in (MEMBER5_DIR, MEMBER4_DIR, PROJECT_ROOT):
    folder_string = str(folder)
    if folder_string in sys.path:
        sys.path.remove(folder_string)

sys.path[:0] = [
    str(MEMBER5_DIR),
    str(MEMBER4_DIR),
    str(PROJECT_ROOT),
]

os.chdir(PROJECT_ROOT)


st.set_page_config(
    page_title="timetable Optimizer",
    layout="wide",
    initial_sidebar_state="expanded"
)

def render_html(content):
    """Render HTML directly and normalize indentation."""
    import textwrap
    st.html(textwrap.dedent(content).strip())

def load_css(file_name):
    css_path = PROJECT_ROOT / file_name

    if not css_path.exists():
        st.error(f"CSS file not found: {css_path}")
        return

    with open(css_path, "r", encoding="utf-8") as file:
        css = file.read()

    st.markdown(
        f"<style>\n{css}\n</style>",
        unsafe_allow_html=True
    )

load_css("styles.css")

@st.cache_resource(show_spinner=False)
def load_team_modules():
    import data_loader
    import timetable
    import fitness
    import ga
    import ma
    print("Loaded modules:")
    print("Data loader:", data_loader.__file__)
    print("Time table:", timetable.__file__)
    print("Fitness:", fitness.__file__)
    print("GA:", ga.__file__)
    print("MA:", ma.__file__)


    return data_loader, timetable, fitness, ga, ma


try:
    data_loader, time_table_module, fitness_module, ga_module, ma_module = load_team_modules()
    DATA_READY = True
    DATA_ERROR = None
except Exception as exc:
    DATA_READY = False
    DATA_ERROR = exc
    data_loader = time_table_module = fitness_module = ga_module = ma_module = None


if not DATA_READY:
    st.error(
        "The project modules could not be loaded. Make sure you run Streamlit "
        "from the AI-PROJECT root and that the Member4_Final, "
        "ZEMA'S_Final_Version/member5_v2, and data folders are present."
    )
    st.exception(DATA_ERROR)
    st.stop()


sessions = data_loader.sessions.reset_index(drop=True).copy()
rooms = data_loader.rooms.copy()
time_slots = data_loader.time_slots.copy()
teachers = data_loader.teachers.copy()
courses = data_loader.courses.copy()


def build_schedule(chromosome):
    """Translate [slot_index, room_index] chromosome to rows"""
    if len(chromosome) != len(sessions):
        raise ValueError(
            f"The algorithm returned {len(chromosome)} assignments for "
            f"{len(sessions)} sessions."
        )

    rows = []
    for session_index, gene in enumerate(chromosome):
        slot_index, room_index = int(gene[0]), int(gene[1])

        if not (0 <= slot_index < len(time_slots)):
            raise ValueError(f"Invalid time-slot index {slot_index} in solution.")
        if not (0 <= room_index < len(rooms)):
            raise ValueError(f"Invalid room index {room_index} in solution.")

        session = sessions.iloc[session_index].to_dict()
        slot = time_slots.iloc[slot_index]
        room = rooms.iloc[room_index]

        session.update({
            "assigned_slot_id": time_slots.index[slot_index],
            "assigned_room_id": rooms.index[room_index],
            "assigned_room": room["room_code"],
            "assigned_capacity": room["capacity"],
            "assigned_room_type": room["room_type"],
            "weekday": slot["weekday"],
            "period": int(slot["period_no"]),
            "start_time": str(slot["starts_at"]),
            "end_time": str(slot["ends_at"]),
        })
        rows.append(session)

    result = pd.DataFrame(rows)
    day_order = list(time_slots["weekday"].drop_duplicates())
    result["weekday"] = pd.Categorical(
        result["weekday"], categories=day_order, ordered=True
    )
    return result.sort_values(["weekday", "period", "start_time"]).reset_index(drop=True)


def render_weekly_grid(schedule):
    """Render the generated schedule as a weekday-by-period timetable."""
    days = list(time_slots["weekday"].drop_duplicates())
    periods = (
        time_slots.sort_values("period_no")
        .drop_duplicates("period_no")[["period_no", "starts_at", "ends_at"]]
        .to_dict("records")
    )

    type_colors = {
        "lecture": ("#FADCFE", "#625276"),
        "lab": ("#C7F3F6", "#376C76"),
        "tutorial": ("#A4C6E9", "#385A7A"),
    }

    pieces = [
        '<div class="timetable-scroll"><table class="timetable-grid">',
        '<thead><tr><th class="time-head">Time / Day</th>'
    ]
    for day in days:
        pieces.append(f'<th>{html.escape(str(day))}</th>')
    pieces.append('</tr></thead><tbody>')

    for period in periods:
        period_no = int(period["period_no"])
        start = html.escape(str(period["starts_at"])[:5])
        end = html.escape(str(period["ends_at"])[:5])
        pieces.append(
            f'<tr><th class="period-head">Period {period_no}'
            f'<span>{start} – {end}</span></th>'
        )

        for day in days:
            cell_rows = schedule[
                (schedule["weekday"].astype(str) == str(day))
                & (schedule["period"] == period_no)
            ]
            pieces.append('<td>')

            if cell_rows.empty:
                pieces.append('<div class="empty-slot">—</div>')
            else:
                for _, item in cell_rows.iterrows():
                    session_type = str(item.get("session_type", "")).lower()
                    bg, fg = type_colors.get(session_type, ("#B8AEE3", "#514A75"))
                    course_code = html.escape(str(item.get("course_code", "Course")))
                    course_title = html.escape(str(item.get("course_title", "")))
                    teacher = html.escape(str(item.get("teacher_name", "—")))
                    room_code = html.escape(str(item.get("assigned_room", "—")))
                    label = html.escape(session_type.title())
                    pieces.append(
                        f'<div class="session-card" style="background:{bg};color:{fg};">'
                        f'<div class="session-course">{course_code}</div>'
                        f'<div class="session-title">{course_title}</div>'
                        f'<div class="session-meta">{teacher}</div>'
                        f'<div class="session-meta">Room {room_code} · {label}</div>'
                        f'</div>'
                    )
            pieces.append('</td>')
        pieces.append('</tr>')

    pieces.append('</tbody></table></div>')
    render_html("\n".join(pieces))


def run_selected_algorithm(algorithm_name):
    """Run the existing algorithm"""
    started = time.perf_counter()

    if algorithm_name == "Genetic Algorithm (GA)":
        best, history = ga_module.run_ga()
        elapsed = time.perf_counter() - started
        fitness_evals = len(history.get("best_cost", [])) * 60
        local_search_evals = 0
        generations_run = max(0, len(history.get("best_cost", [])) - 1)
    else:
        best, history = ma_module.run_ma()
        elapsed = time.perf_counter() - started
        fitness_evals = (
            history.get("fitness_evals", [0])[-1]
            if history.get("fitness_evals") else 0
        )
        local_search_evals = (
            history.get("ls_evals", [0])[-1]
            if history.get("ls_evals") else 0
        )
        generations_run = len(history.get("best_cost", []))

    evaluation = fitness_module.evaluate(best)
    schedule = build_schedule(best)

    return {
        "algorithm": algorithm_name,
        "best": best,
        "history": history,
        "evaluation": evaluation,
        "schedule": schedule,
        "elapsed": elapsed,
        "fitness_evals": int(fitness_evals),
        "local_search_evals": int(local_search_evals),
        "generations": int(generations_run),
    }


def load_experiment_results():
    """Load saved 20-seed GA/MA experiment results."""
    runs_file = RESULTS_DIR / "runs.csv"
    if not runs_file.exists():
        return None
    data = pd.read_csv(runs_file)
    required = {
        "algo",
        "seed",
        "hard",
        "soft",
        "cost",
        "evals",
        "ls_evals",
        "time_s",
    }
    if not required.issubset(data.columns):
        return None
    return data


def make_plot_layout(fig, height=330):
    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color="#555A76"),
        margin=dict(l=15, r=15, t=45, b=15),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig.update_xaxes(showgrid=False, linecolor="#EAE8F0")
    fig.update_yaxes(gridcolor="#ECEBF2", zeroline=False)
    return fig


with st.sidebar:
    render_html("""
        <div class="sidebar-brand">
            <div class="brand-icon">
                <span class="material-symbol">calendar_month</span>
            </div>
            <div class="brand-name">Timetable Optimizer</div>
        </div>
        <div class="brand-subtitle">AI-Based Scheduling System</div>
        <div class="sidebar-label">MAIN MENU</div>
    """)

    navigation = [
        ("dashboard", "Overview", "#overview"),
        ("calendar_month", "Timetable", "#timetable"),
        ("monitoring", "Performance", "#performance"),
        ("compare_arrows", "GA vs MA", "#comparison"),
        ("verified_user", "Constraints", "#constraints")
    ]

    for icon, label, anchor in navigation:
        render_html(f"""
            <a class="nav-link" href="{anchor}">
                <span class="material-symbol">{icon}</span>
                <span>{label}</span>
            </a>
        """)

    render_html("""
        <div class="sidebar-label">PROJECT INFORMATION</div>
        <div class="sidebar-info">
            <b>Optimization Methods</b><br>
            Genetic Algorithm<br>
            Memetic Algorithm<br><br>
            <b>Dataset</b><br>
            Faculty Scheduling
        </div>
    """)

has_result = "optimization_result" in st.session_state
status_text = "Optimization Completed" if has_result else "Dataset Loaded"
status_icon = "task_alt" if has_result else "check_circle"

render_html(f"""
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:15px;">
        <div>
            <div class="page-title">Timetable Dashboard</div>
            <div class="page-subtitle">Design, generate and analyze optimized faculty timetables.</div>
        </div>
        <div class="status-pill">
            <span class="material-symbol">{status_icon}</span>
            {status_text}
        </div>
    </div>
""")
render_html("<br>")

render_html('<div id="overview" class="section-anchor"></div>')
render_html('<div class="section-heading">Overview</div>')
render_html('<div class="section-description">An overview of your faculty scheduling dataset and resources.</div>')

metrics = [
    ("Total Sessions", len(sessions), "event_note", "#FADCFE"),
    ("Available Rooms", len(rooms), "meeting_room", "#C7F3F6"),
    ("Time Slots", len(time_slots), "schedule", "#A4C6E9"),
    ("Faculty Members", len(teachers), "groups", "#B8AEE3")
]
cols = st.columns(4)
for col, (label, value, icon, color) in zip(cols, metrics):
    with col:
        render_html(f"""
            <div class="metric-card">
                <div class="metric-top">
                    <div class="metric-label">{label}</div>
                    <div class="metric-icon" style="background:{color}55;">
                        <span class="material-symbol" style="color:#62678F;">{icon}</span>
                    </div>
                </div>
                <div class="metric-value">{value}</div>
            </div>
        """)

if has_result:
    current = st.session_state["optimization_result"]
    result_eval = current["evaluation"]
    hard_floor_value = fitness_module.hard_floor()
    st.caption(
        f"Latest run: {current['algorithm']} · "
        f"Hard violations: {result_eval['hard']} · "
        f"Unavoidable hard floor: {hard_floor_value}"
    )


render_html('<div class="section-space"></div>')
render_html('<div id="timetable" class="section-anchor"></div>')
render_html('<div class="section-heading">Timetable Builder</div>')
render_html("<div class=\"section-description\">Generate an optimized faculty timetable using the team\'s Genetic or Memetic Algorithm.</div>")

with st.container(border=True):
    st.markdown("**Optimization Settings**")
    col1, col2 = st.columns([3, 1])
    with col1:
        algorithm = st.selectbox(
            "Optimization Algorithm",
            ["Genetic Algorithm (GA)", "Memetic Algorithm (MA)"],
            key="algorithm_choice"
        )
    with col2:
        st.markdown("<br>", unsafe_allow_html=True)
        run_button = st.button("Run Optimization", use_container_width=True, type="primary")

if run_button:
    try:
        with st.spinner(f"Running {algorithm}. Please wait..."):
            result = run_selected_algorithm(algorithm)
        st.session_state["optimization_result"] = result
        st.session_state["run_message"] = (
            f"{algorithm} completed. "
            f"Hard violations: {result['evaluation']['hard']}, "
            f"soft penalty: {result['evaluation']['soft']}, "
            f"weighted objective: {result['evaluation']['cost']:,}."
        )
        st.rerun()
    except Exception as exc:
        st.error("The selected algorithm could not complete. See the error details below.")
        st.exception(exc)

if st.session_state.get("run_message"):
    st.success(st.session_state.pop("run_message"))

if "optimization_result" in st.session_state:
    current = st.session_state["optimization_result"]
    schedule = current["schedule"]

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Algorithm",
        "GA" if "GA" in current["algorithm"] else "MA"
    )

    col2.metric(
        "Hard Violations",
        current["evaluation"]["hard"]
    )

    col3.metric(
        "Soft Penalty",
        current["evaluation"]["soft"]
    )

    col4.metric(
        "Weighted Objective",
        f"{current['evaluation']['cost']:,}"
    )

    st.markdown("**Weekly Timetable**")
    render_weekly_grid(schedule)

    display_columns = {
        "course_code": "Course Code",
        "course_title": "Course",
        "teacher_name": "Teacher",
        "assigned_room": "Assigned Room",
        "weekday": "Day",
        "period": "Period",
        "start_time": "Start",
        "end_time": "End",
        "session_type": "Session Type",
    }
    detail_df = schedule[list(display_columns.keys())].rename(columns=display_columns)
    with st.expander("View all timetable assignments"):
        st.dataframe(detail_df, use_container_width=True, hide_index=True)

    csv_data = detail_df.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        "Download Timetable (CSV)",
        data=csv_data,
        file_name="generated_timetable.csv",
        mime="text/csv"
    )
else:
    with st.container(border=True):
        render_html("""
            <div style="text-align:center;padding:30px 10px;">
                <span class="material-symbol" style="font-size:42px;color:#838BCC;">calendar_month</span>
                <div style="font-weight:700;color:#30334D;margin-top:12px;">No Timetable Generated Yet</div>
                <div style="color:#777B94;font-size:12px;margin-top:7px;">
                    Select an algorithm and run optimization to display its generated timetable.
                </div>
            </div>
        """)

render_html('<div class="section-space"></div>')
render_html('<div id="performance" class="section-anchor"></div>')
render_html('<div class="section-heading">Performance Analytics</div>')
render_html('<div class="section-description">Analyze execution time, fitness evaluations and optimization progress for the latest run.</div>')

if has_result:
    current = st.session_state["optimization_result"]
    p1, p2, p3, p4 = st.columns(4)
    p1.metric("Execution Time", f"{current['elapsed']:.3f} s")
    p2.metric("Fitness Evaluations", f"{current['fitness_evals']:,}")
    p3.metric("Generations", current["generations"])
    p4.metric("Local Search Moves", f"{current['local_search_evals']:,}")


    history = current["history"]

    # The algorithms now optimize weighted hard + soft penalties.
    best_hard_values = history.get("best_hard", [])
    best_cost_values = history.get("best_cost", [])
    average_cost_values = history.get("avg_cost", [])

    # GA stores one additional final-population summary.
    if "GA" in current["algorithm"]:
        if len(best_hard_values) > 1:
            best_hard_values = best_hard_values[:-1]
        if len(best_cost_values) > 1:
            best_cost_values = best_cost_values[:-1]
        if len(average_cost_values) > 1:
            average_cost_values = average_cost_values[:-1]

    if best_hard_values and best_cost_values:
        chart_col1, chart_col2 = st.columns(2)

        # Chart 1: Hard constraint violations
        hard_df = pd.DataFrame({
            "Generation": range(1, len(best_hard_values) + 1),
            "Best Hard Violations": best_hard_values,
        })

        fig_hard = px.line(
            hard_df,
            x="Generation",
            y="Best Hard Violations",
            markers=True,
            color_discrete_sequence=["#838BCC"],
            title="Hard Constraint Optimization"
        )

        fig_hard.update_layout(
            yaxis_title="Number of Hard Violations",
            xaxis_title="Generation"
        )

        chart_col1.plotly_chart(
            make_plot_layout(fig_hard, 370),
            use_container_width=True
        )

        # Chart 2: Weighted hard + soft objective
        cost_df = pd.DataFrame({
            "Generation": range(1, len(best_cost_values) + 1),
            "Best Weighted Cost": best_cost_values,
        })

        if len(average_cost_values) == len(best_cost_values):
            cost_df["Average Population Cost"] = average_cost_values

        fig_cost = px.line(
            cost_df,
            x="Generation",
            y=[c for c in cost_df.columns if c != "Generation"],
            markers=True,
            color_discrete_sequence=["#838BCC", "#A4C6E9"],
            title="Weighted Fitness Convergence"
        )

        fig_cost.update_layout(
            yaxis_title="Weighted Hard + Soft Cost",
            xaxis_title="Generation"
        )

        chart_col2.plotly_chart(
            make_plot_layout(fig_cost, 370),
            use_container_width=True
        )

    else:
        st.info("This algorithm did not return complete optimization history.")

else:
    cols = st.columns(3)
    for col, label, icon in zip(
        cols,
        ["Execution Time", "Fitness Evaluations", "Generations"],
        ["timer", "functions", "trending_up"]
    ):
        with col:
            render_html(f"""
                <div class="metric-card">
                    <div class="metric-top">
                        <div class="metric-label">{label}</div>
                        <span class="material-symbol" style="color:#838BCC;">{icon}</span>
                    </div>
                    <div class="metric-value">—</div>
                    <div class="metric-label">Awaiting optimization results</div>
                </div>
            """)
    st.info("Run GA or MA to display its actual performance history.")

render_html('<div class="section-space"></div>')
render_html('<div id="comparison" class="section-anchor"></div>')
render_html('<div class="section-heading">GA vs MA Comparison</div>')
render_html("<div class=\"section-description\">Compare the algorithms using saved 20-run experiment results.</div>")

benchmark_runs = load_experiment_results()
if benchmark_runs is not None and not benchmark_runs.empty:
    summary = (
        benchmark_runs.groupby("algo")
        .agg(
            Runs=("seed", "count"),
            Mean_Hard_Violations=("hard", "mean"),
            Best_Hard_Violations=("hard", "min"),
            Mean_Soft_Penalty=("soft", "mean"),
            Mean_Fitness_Evaluations=("evals", "mean"),
            Mean_Local_Search_Moves=("ls_evals", "mean"),
            Mean_Runtime_Seconds=("time_s", "mean"),
        )
        .reset_index()
    )
    summary["Mean_Hard_Violations"] = summary["Mean_Hard_Violations"].round(2)
    summary["Mean_Soft_Penalty"] = summary["Mean_Soft_Penalty"].round(2)
    summary["Mean_Fitness_Evaluations"] = summary["Mean_Fitness_Evaluations"].round(0).astype(int)
    summary["Mean_Local_Search_Moves"] = summary["Mean_Local_Search_Moves"].round(0).astype(int)
    summary["Mean_Runtime_Seconds"] = summary["Mean_Runtime_Seconds"].round(3)

    floor_value = fitness_module.hard_floor()
    c1, c2 = st.columns(2)
    with c1:
        fig_hard = px.bar(
            summary, x="algo", y="Mean_Hard_Violations", color="algo",
            color_discrete_map={"GA": "#A4C6E9", "MA": "#838BCC"},
            title="Mean Hard-Constraint Violations", text_auto=".2f"
        )
        fig_hard.add_hline(y=floor_value, line_dash="dot", line_color="#777B94",
                           annotation_text=f"Unavoidable floor = {floor_value}")
        st.plotly_chart(make_plot_layout(fig_hard), use_container_width=True)
    with c2:
        fig_time = px.bar(
            summary, x="algo", y="Mean_Runtime_Seconds", color="algo",
            color_discrete_map={"GA": "#A4C6E9", "MA": "#838BCC"},
            title="Mean Runtime (seconds)", text_auto=".3f"
        )
        st.plotly_chart(make_plot_layout(fig_time), use_container_width=True)

    st.markdown("**Experimental Summary**")
    st.dataframe(summary, use_container_width=True, hide_index=True)
    st.caption(
        "The optimization objective combines hard and soft penalties using a weighted cost. "
        "One hard violation is always more expensive than the maximum possible soft penalty. "
        "Therefore, the algorithms prioritize minimizing hard violations, then minimize soft penalties."
    )

    member4_results_file = MEMBER4_DIR / "results_real.csv"
    if member4_results_file.exists():
        with st.expander("Local-search rate experiments"):
            member4_results = pd.read_csv(member4_results_file)
            st.dataframe(member4_results, use_container_width=True, hide_index=True)
            if {"setting", "mean_best"}.issubset(member4_results.columns):
                fig_ma_rates = px.bar(
                    member4_results,
                    x="setting",
                    y="mean_best",
                    color="setting",
                    title="Mean Weighted Objective Across Experiment Settings",
                    color_discrete_sequence=["#A4C6E9", "#838BCC", "#B8AEE3", "#C7F3F6", "#FADCFE"],
                    text_auto=".2f",
                )
                fig_ma_rates.update_layout(showlegend=False, xaxis_title="Experiment setting", yaxis_title="Weighted hard + soft cost")
                st.plotly_chart(make_plot_layout(fig_ma_rates, 340), use_container_width=True)

    member5_stats_file = RESULTS_DIR / "stats.txt"
    if member5_stats_file.exists():
        with st.expander("Statistical significance report"):
            st.code(member5_stats_file.read_text(encoding="utf-8"), language="text")
else:
    st.warning(
        "Member 5's results/runs.csv was not found or did not contain the expected columns. "
        "The live algorithm can still run, but the saved multi-run comparison is unavailable."
    )


render_html('<div class="section-space"></div>')
render_html('<div id="constraints" class="section-anchor"></div>')
render_html('<div class="section-heading">Constraint Analysis</div>')
render_html('<div class="section-description">Analyze hard and soft constraints that contribute to the optimization objective.</div>')

if has_result:
    current = st.session_state["optimization_result"]
    evaluation = current["evaluation"]
    hard_floor_value = fitness_module.hard_floor()

    h1, h2, h3 = st.columns(3)
    h1.metric("Hard Violations", evaluation["hard"])
    h2.metric("Unavoidable Hard Floor", hard_floor_value)
    h3.metric("Excess Above Floor", max(0, evaluation["hard"] - hard_floor_value))

    hard_detail = pd.DataFrame({
        "Constraint": [
            "Room clash", "Teacher clash", "Course clash", "Room capacity", "Room type"
        ],
        "Violations": [
            evaluation["hard_detail"]["room_clash"],
            evaluation["hard_detail"]["teacher_clash"],
            evaluation["hard_detail"]["course_clash"],
            evaluation["hard_detail"]["capacity"],
            evaluation["hard_detail"]["room_type"],
        ]
    })

    soft_detail = pd.DataFrame({
        "Soft Constraint": [
            "Department clash", "Same course on same day", "Teacher daily overload"
        ],
        "Reported Count": [
            evaluation["soft_detail"]["dept_clash"],
            evaluation["soft_detail"]["same_day"],
            evaluation["soft_detail"]["teacher_overload"],
        ]
    })

    c1, c2 = st.columns(2)
    with c1:
        fig_hard_detail = px.bar(
            hard_detail, x="Constraint", y="Violations",
            color="Constraint",
            color_discrete_sequence=["#FADCFE", "#C7F3F6", "#A4C6E9", "#838BCC", "#B8AEE3"],
            title="Hard Constraint Breakdown"
        )
        fig_hard_detail.update_layout(showlegend=False)
        st.plotly_chart(make_plot_layout(fig_hard_detail, 360), use_container_width=True)
    with c2:
        fig_soft = px.bar(
            soft_detail, x="Soft Constraint", y="Reported Count",
            color="Soft Constraint",
            color_discrete_sequence=["#FADCFE", "#A4C6E9", "#B8AEE3"],
            title="Soft Constraints (Reported Separately)"
        )
        fig_soft.update_layout(showlegend=False)
        st.plotly_chart(make_plot_layout(fig_soft, 360), use_container_width=True)

else:
    st.info("Run GA or MA to see the hard- and soft-constraint breakdown for its timetable.")

render_html('<div class="section-space"></div>')
st.divider()
render_html("""
    <div style="text-align:center;color:#999AAF;font-size:11px;padding:10px;">
        Timetable Optimizer | Faculty Scheduling using GA and MA
    </div>
""")
