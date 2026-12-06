import streamlit as st
import pandas as pd
from datetime import date
from database import (create_tables, get_connection, list_employees, list_assignments,
    list_rules, list_pods, list_brands, list_processes, set_availability,
    set_process_rule, add_public_holiday, list_public_holidays, change_assignment)
from scheduler import generate_monthly_roster
from roster_manager import (save_roster, get_saved_rosters, get_roster_entries,
    get_roster_issues, approve_roster, update_roster_entry)

st.set_page_config(page_title="Smart Roster Management",page_icon="📅",layout="wide")
create_tables()
st.title("Smart Roster Management System")
st.caption("Company-wide workforce planning, coverage validation and roster control")

with st.sidebar:
    st.header("Roster period")
    year=st.number_input("Year",min_value=2024,max_value=2040,value=2026)
    month=st.selectbox("Month",range(1,13),index=11,format_func=lambda m:date(2000,m,1).strftime("%B"))
    if st.button("Generate monthly roster",type="primary",use_container_width=True):
        roster,conflicts,gaps,issues=generate_monthly_roster(int(year),int(month))
        rid=save_roster(int(year),int(month),roster,issues)
        st.session_state["active_roster_id"]=rid
        st.session_state["generated_roster"]=roster
        st.session_state["generated_conflicts"]=conflicts
        st.session_state["generated_gaps"]=gaps
        st.session_state["generated_issues"]=issues
        st.success(f"Draft roster #{rid} generated and saved.")

employees=list_employees()
assignments=list_assignments()
rules=list_rules()
brands=list_brands()
processes=list_processes()
pods=list_pods()

tab1,tab2,tab3,tab4,tab5,tab6=st.tabs([
    "Overview","Roster views","Availability","Team & assignments",
    "Operating rules","Saved rosters"
])

with tab1:
    c1,c2,c3,c4=st.columns(4)
    c1.metric("Employees",len(employees))
    c2.metric("Pods",len(pods))
    c3.metric("Brands",len(brands))
    c4.metric("Assignments",len(assignments))
    st.subheader("Team distribution")
    if employees:
        df=pd.DataFrame(employees)
        st.bar_chart(df.groupby("pod_name").size())
    st.subheader("Configured brand/process rules")
    st.dataframe(pd.DataFrame(rules),use_container_width=True,hide_index=True)
    st.info("Sample data: 30 employees, 5 pods, 10 brands and 4 processes. Eight of ten brands use one dedicated employee; two have multi-person teams.")

with tab2:
    rid=st.session_state.get("active_roster_id")
    if rid:
        st.subheader(f"Generated roster #{rid}")
        entries=get_roster_entries(rid)
        view=st.radio("Roster view",["Company","Pod","Brand","Process","Employee"],horizontal=True)
        if not entries.empty:
            if view=="Company":
                shown=entries
            elif view=="Brand":
                choice=st.selectbox("Brand",sorted(entries["brand_name"].dropna().unique()))
                shown=entries[entries.brand_name==choice]
            elif view=="Process":
                choice=st.selectbox("Process",sorted(entries["process_name"].dropna().unique()))
                shown=entries[entries.process_name==choice]
            elif view=="Employee":
                choice=st.selectbox("Employee",sorted(entries["employee_name"].dropna().unique()))
                shown=entries[entries.employee_name==choice]
            else:
                emp_df=pd.DataFrame(employees)
                pod_choices=sorted(emp_df.pod_name.unique())
                choice=st.selectbox("Pod",pod_choices)
                names=emp_df.loc[emp_df.pod_name==choice,"employee_name"].tolist()
                shown=entries[entries.employee_name.isin(names)]
            st.dataframe(shown,use_container_width=True,hide_index=True)
        st.subheader("Availability conflicts")
        st.dataframe(pd.DataFrame(st.session_state.get("generated_conflicts",[])),use_container_width=True,hide_index=True)
        st.subheader("Coverage gaps and validation issues")
        st.dataframe(pd.DataFrame(st.session_state.get("generated_issues",[])),use_container_width=True,hide_index=True)
    else:
        st.info("Generate a monthly roster from the sidebar to see all five roster views.")

with tab3:
    st.subheader("Set employee availability")
    if employees:
        names={x["employee_name"]:x["employee_id"] for x in employees}
        with st.form("availability_form"):
            person=st.selectbox("Employee",list(names))
            day=st.date_input("Date",value=date(int(year),int(month),1))
            status=st.selectbox("Status",["Available","Weekly Off","Leave","Holiday","Comp-off"])
            note=st.text_input("Note (optional)")
            submitted=st.form_submit_button("Save availability")
        if submitted:
            set_availability(names[person],day.isoformat(),status,note)
            st.success(f"{person}: {status} saved for {day.isoformat()}. Generate again to recalculate.")
    st.subheader("Public holidays")
    with st.form("holiday_form"):
        hd=st.date_input("Holiday date",value=date(int(year),int(month),25),key="holiday_date")
        hn=st.text_input("Holiday name")
        hsave=st.form_submit_button("Add public holiday")
    if hsave and hn.strip():
        add_public_holiday(hd.isoformat(),hn.strip())
        st.success("Public holiday saved.")
    st.dataframe(pd.DataFrame(list_public_holidays(int(year),int(month))),use_container_width=True,hide_index=True)

with tab4:
    st.subheader("Employee directory")
    st.dataframe(pd.DataFrame(employees),use_container_width=True,hide_index=True)
    st.subheader("Assignments")
    if assignments and employees:
        empmap={x["employee_name"]:x["employee_id"] for x in employees}
        adf=pd.DataFrame(assignments)
        with st.form("assignment_form"):
            aid=st.selectbox("Assignment to change",adf.assignment_id.tolist(),
                format_func=lambda x: f"#{x}: "+str(adf.loc[adf.assignment_id==x,"brand_name"].iloc[0])+" / "+str(adf.loc[adf.assignment_id==x,"process_name"].iloc[0]))
            newemp=st.selectbox("New employee",list(empmap))
            save=st.form_submit_button("Update assignment")
        if save:
            change_assignment(aid,empmap[newemp])
            st.success("Assignment updated. Generate a new roster to see its impact.")
    st.dataframe(pd.DataFrame(assignments),use_container_width=True,hide_index=True)

with tab5:
    st.subheader("Brand/process operating rules")
    if brands and processes:
        bmap={x["brand_name"]:x["brand_id"] for x in brands}
        pmap={x["process_name"]:x["process_id"] for x in processes}
        with st.form("rule_form"):
            rb=st.selectbox("Brand",list(bmap))
            rp=st.selectbox("Process",list(pmap))
            sun=st.checkbox("Operates on Sundays")
            hol=st.checkbox("Operates on public holidays")
            weekdays=st.checkbox("Operates Monday–Saturday",value=True)
            minimum=st.number_input("Minimum employees required",min_value=1,max_value=10,value=1)
            rsave=st.form_submit_button("Save operating rule")
        if rsave:
            set_process_rule(bmap[rb],pmap[rp],sun,hol,weekdays,int(minimum))
            st.success("Operating rule updated.")
    st.dataframe(pd.DataFrame(list_rules()),use_container_width=True,hide_index=True)

with tab6:
    st.subheader("Saved roster history")
    history=get_saved_rosters()
    if not history.empty:
        st.dataframe(history,use_container_width=True,hide_index=True)
        selected=st.selectbox("Open roster ID",history.roster_id.tolist())
        st.dataframe(get_roster_entries(int(selected)),use_container_width=True,hide_index=True)
        issues=get_roster_issues(int(selected))
        st.subheader("Issues")
        st.dataframe(issues,use_container_width=True,hide_index=True)
        status=history.loc[history.roster_id==selected,"status"].iloc[0]
        if status!="Approved":
            if st.button("Approve selected roster"):
                try:
                    approve_roster(int(selected))
                    st.success("Roster approved.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
    else:
        st.info("No rosters have been generated yet.")
