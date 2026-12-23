
import streamlit as st
import pandas as pd
import plotly.express as px
import geopandas as gpd
import sqlite3
from datetime import datetime
from pathlib import Path
import uuid

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "Data Sets"


def resolve_data_path(filename: str) -> Path:
    """Resolve a project data file from Data Sets/ or fall back to APP_DIR."""
    data_path = DATA_DIR / filename
    if data_path.exists():
        return data_path
    return APP_DIR / filename

# --------------------------------------------------
# 1. PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Urban Road Monitoring",
    page_icon="🛣️",
    layout="wide"
)

st.title("Urban Road Repair Monitoring Dashboard")
st.caption("Pothole analysis, citizen complaints and GHMC geographical overview")


# --------------------------------------------------
# 2. LOAD DATASETS
# --------------------------------------------------

df = pd.read_csv(resolve_data_path("final_analysis_dataset.csv"))
roads = gpd.read_file(resolve_data_path("final_road_ward_dataset1.geojson"))


# --------------------------------------------------
# 3. DATABASE CONNECTION
# --------------------------------------------------

conn = sqlite3.connect(
    str(resolve_data_path("complaints.db")),
    check_same_thread=False
)

conn.execute("""
CREATE TABLE IF NOT EXISTS complaints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id TEXT UNIQUE,
    citizen_name TEXT NOT NULL,
    contact TEXT,
    location TEXT NOT NULL,
    road_name TEXT,
    problem_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    description TEXT NOT NULL,
    status TEXT DEFAULT 'Received',
    submitted_at TEXT NOT NULL
)
""")

conn.commit()


# --------------------------------------------------
# 4. SIDEBAR NAVIGATION
# --------------------------------------------------

st.sidebar.title("Navigation")

page = st.sidebar.radio(
    "Select Section",
    [
        "Analytics Dashboard",
        "Submit Complaint",
        "Admin Complaint Management"
    ]
)


# --------------------------------------------------
# 5. ANALYTICS DASHBOARD
# --------------------------------------------------

if page == "Analytics Dashboard":

    st.header("Pothole Analysis")

    st.sidebar.header("Dashboard Filters")

    levels = st.sidebar.multiselect(
        "Select Threat Levels",
        options=sorted(df["threat_level"].dropna().unique()),
        default=sorted(df["threat_level"].dropna().unique())
    )

    filtered = df[df["threat_level"].isin(levels)]

    complaints_df = pd.read_sql_query(
        "SELECT * FROM complaints",
        conn
    )

    # KPI CARDS

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Total Images", f"{len(filtered):,}")

    c2.metric(
        "Pothole Images",
        f"{(filtered['pothole'] == 1).sum():,}"
    )

    c3.metric(
        "Pothole Percentage",
        f"{filtered['pothole'].mean() * 100:.2f}%"
        if len(filtered) else "0%"
    )

    c4.metric("Road Segments", len(roads))

    st.divider()

    # COMPLAINT KPIs

    st.subheader("Citizen Complaint Overview")

    total_complaints = len(complaints_df)

    received = (
        (complaints_df["status"] == "Received").sum()
        if total_complaints else 0
    )

    under_review = (
        (complaints_df["status"] == "Under Review").sum()
        if total_complaints else 0
    )

    resolved = (
        (complaints_df["status"] == "Resolved").sum()
        if total_complaints else 0
    )

    a, b, c, d = st.columns(4)

    a.metric("Total Complaints", total_complaints)
    b.metric("Received", int(received))
    c.metric("Under Review", int(under_review))
    d.metric("Resolved", int(resolved))

    st.divider()

    # CHART 1: POTHOLE DISTRIBUTION

    left, right = st.columns(2)

    with left:

        st.subheader("Pothole Distribution")

        counts = filtered["pothole"].map({
            0: "No Pothole",
            1: "Pothole Present"
        }).value_counts().reset_index()

        counts.columns = ["Category", "Images"]

        fig = px.bar(
            counts,
            x="Category",
            y="Images",
            title="Pothole and Non-Pothole Images"
        )

        st.plotly_chart(fig, use_container_width=True)

    # CHART 2: THREAT LEVEL

    with right:

        st.subheader("Threat Level Distribution")

        threat = filtered["threat_level"].value_counts().reset_index()

        threat.columns = ["Threat Level", "Images"]

        fig = px.bar(
            threat,
            x="Threat Level",
            y="Images",
            title="Images by Threat Level"
        )

        st.plotly_chart(fig, use_container_width=True)

    # CHART 3: CATEGORY DISTRIBUTION

    left, right = st.columns(2)

    with left:

        st.subheader("Pothole Count Categories")

        category = filtered["pothole_category"].value_counts().reset_index()

        category.columns = ["Category", "Images"]

        fig = px.pie(
            category,
            names="Category",
            values="Images",
            title="Pothole Category Distribution"
        )

        st.plotly_chart(fig, use_container_width=True)

    # CHART 4: AVERAGE POTHOLE COUNT

    with right:

        st.subheader("Average Pothole Count")

        positive = filtered[filtered["pothole"] == 1]

        average = positive.groupby(
            "threat_level",
            observed=False
        )["pothole_count"].mean().reset_index()

        fig = px.bar(
            average,
            x="threat_level",
            y="pothole_count",
            title="Average Count by Threat Level"
        )

        st.plotly_chart(fig, use_container_width=True)

    # COMPLAINT STATUS CHART

    if total_complaints > 0:

        st.subheader("Complaint Status Distribution")

        status_counts = (
            complaints_df["status"]
            .value_counts()
            .reset_index()
        )

        status_counts.columns = ["Status", "Complaints"]

        fig = px.pie(
            status_counts,
            names="Status",
            values="Complaints",
            title="Citizen Complaint Status"
        )

        st.plotly_chart(fig, use_container_width=True)

    st.divider()

    # GHMC ROAD MAP

    st.header("GHMC Road Network")

    st.write(
        "Pilot geographical sample: 13 road segments "
        "in Anandi Enclave, 11-Nagole Ward."
    )

    road_map = roads.to_crs(epsg=4326).copy()

    road_map["latitude"] = road_map.geometry.apply(
        lambda geom: [point[1] for point in geom.coords]
    )

    road_map["longitude"] = road_map.geometry.apply(
        lambda geom: [point[0] for point in geom.coords]
    )

    fig = px.line_map(
        road_map,
        lat="latitude",
        lon="longitude",
        hover_name="name",
        hover_data=["ward_boundary", "ZONE"],
        zoom=16,
        height=550
    )

    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Road Segment Records")

    st.dataframe(
        roads[["name", "ward_boundary", "ZONE", "shape_leng"]],
        use_container_width=True
    )

    st.caption(
        "Note: Kaggle pothole image records are not geographically "
        "linked to these road segments. Citizen complaints are "
        "stored separately in the local database."
    )


# --------------------------------------------------
# 6. CITIZEN COMPLAINT SUBMISSION
# --------------------------------------------------

elif page == "Submit Complaint":

    st.header("Report a Road Problem")

    st.write(
        "Citizens can submit road-related complaints "
        "using the form below."
    )

    with st.form("complaint_form"):

        citizen_name = st.text_input("Your Name")

        contact = st.text_input("Contact Number (Optional)")

        location = st.text_input(
            "Location / Landmark",
            placeholder="Example: Anandi Enclave, near main road"
        )

        road_name = st.selectbox(
            "Select Road",
            sorted(roads["name"].dropna().unique())
        )

        problem_type = st.selectbox(
            "Problem Type",
            [
                "Pothole",
                "Damaged Road",
                "Road Cracks",
                "Waterlogging",
                "Other"
            ]
        )

        severity = st.selectbox(
            "Severity",
            ["Low", "Medium", "High"]
        )

        description = st.text_area(
            "Describe the Problem",
            placeholder="Explain the road problem and nearby landmark..."
        )

        submitted = st.form_submit_button(
            "Submit Complaint",
            use_container_width=True
        )

        if submitted:

            if not citizen_name.strip():
                st.error("Please enter your name.")

            elif not location.strip():
                st.error("Please enter the complaint location.")

            elif not description.strip():
                st.error("Please describe the problem.")

            else:

                complaint_id = "CMP-" + uuid.uuid4().hex[:8].upper()

                submitted_at = datetime.now().strftime(
                    "%Y-%m-%d %H:%M:%S"
                )

                conn.execute("""
                    INSERT INTO complaints (
                        complaint_id,
                        citizen_name,
                        contact,
                        location,
                        road_name,
                        problem_type,
                        severity,
                        description,
                        status,
                        submitted_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    complaint_id,
                    citizen_name.strip(),
                    contact.strip(),
                    location.strip(),
                    road_name,
                    problem_type,
                    severity,
                    description.strip(),
                    "Received",
                    submitted_at
                ))

                conn.commit()

                st.success("Complaint submitted successfully!")

                st.info(
                    f"Your Complaint ID is: {complaint_id}"
                )

                st.write(
                    "Please save this ID for future reference."
                )


# --------------------------------------------------
# 7. ADMIN COMPLAINT MANAGEMENT
# --------------------------------------------------

elif page == "Admin Complaint Management":

    st.header("Admin Complaint Management")

    complaints_df = pd.read_sql_query(
        "SELECT * FROM complaints ORDER BY id DESC",
        conn
    )

    if complaints_df.empty:

        st.info("No complaints have been submitted yet.")

    else:

        st.subheader("All Citizen Complaints")

        st.dataframe(
            complaints_df,
            use_container_width=True
        )

        st.divider()

        st.subheader("Update Complaint Status")

        selected_id = st.selectbox(
            "Select Complaint ID",
            complaints_df["complaint_id"].tolist()
        )

        current_status = complaints_df.loc[
            complaints_df["complaint_id"] == selected_id,
            "status"
        ].iloc[0]

        new_status = st.selectbox(
            "Update Status",
            ["Received", "Under Review", "In Progress", "Resolved", "Rejected"],
            index=[
                "Received",
                "Under Review",
                "In Progress",
                "Resolved",
                "Rejected"
            ].index(current_status)
        )

        if st.button("Update Complaint Status"):

            conn.execute(
                "UPDATE complaints SET status = ? WHERE complaint_id = ?",
                (new_status, selected_id)
            )

            conn.commit()

            st.success(
                f"Complaint {selected_id} updated to {new_status}."
            )

            st.rerun()

        st.divider()

        st.subheader("Complaint Summary")

        summary = (
            complaints_df["problem_type"]
            .value_counts()
            .reset_index()
        )

        summary.columns = ["Problem Type", "Total Complaints"]

        fig = px.bar(
            summary,
            x="Problem Type",
            y="Total Complaints",
            title="Complaints by Problem Type"
        )

        st.plotly_chart(fig, use_container_width=True)


# --------------------------------------------------
# 8. FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "Urban Road Repair Monitoring and Accountability "
    "Analytics System | Academic Prototype"
)
