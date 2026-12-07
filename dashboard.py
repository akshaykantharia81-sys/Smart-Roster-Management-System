import streamlit as st
import pandas as pd
from datetime import date
from database import (create_tables,get_connection,list_employees,list_assignments,list_rules,
    list_pods,list_brands,list_processes,set_availability,set_process_rule,add_public_holiday,
    list_public_holidays,add_assignment,remove_assignment)
from scheduler import generate_monthly_roster,WORK_START,WORK_END,BREAK_START,BREAK_END,BREAK_MINUTES
from roster_manager import save_roster,get_saved_rosters,get_roster_entries,get_roster_issues,approve_roster

st.set_page_config(page_title="Smart Roster Management",page_icon="📅",layout="wide")
create_tables()
st.title("Smart Roster Management System")
st.caption("Team-based, time-slot scheduling across brands and processes")

with st.sidebar:
    st.header("Roster period")
    year=st.number_input("Year",min_value=2024,max_value=2040,value=2026,step=1)
    month=st.selectbox("Month",range(1,13),index=11,format_func=lambda m:date(2000,m,1).strftime("%B"))
    st.divider()
    st.markdown("**Daily working window**")
    st.write(f"{WORK_START}–{WORK_END}")
    st.write(f"Lunch break: {BREAK_START}–{BREAK_END} (60 minutes)")
    st.caption("Four 2-hour assignment blocks per employee per day.")
    if st.button("Generate monthly roster",type="primary",use_container_width=True):
        roster,conflicts,gaps,issues=generate_monthly_roster(int(year),int(month))
        rid=save_roster(int(year),int(month),roster,issues)
        st.session_state["active_roster_id"]=rid
        st.session_state["generated_roster"]=roster
        st.session_state["generated_conflicts"]=conflicts
        st.session_state["generated_issues"]=issues
        st.success(f"Draft roster #{rid} generated with {len(roster)} employee-assignment rows.")

employees=list_employees()
assignments=list_assignments()
rules=list_rules()
brands=list_brands()
processes=list_processes()
pods=list_pods()

tabs=st.tabs(["Overview","Roster views","Team & assignments","Availability & holidays","Operating days","Saved rosters"])

with tabs[0]:
    st.header("Manager guide: rules, workflow and limitations")
    a,b,c,d=st.columns(4)
    a.metric("Employees",len(employees)); b.metric("Pods",len(pods))
    c.metric("Brands",len(brands)); d.metric("Team assignments",len(assignments))

    st.success(
        "Use this page as the operating guide before generating a roster. "
        "The scheduler uses team assignments, availability and fixed time blocks; "
        "it does not impose a minimum employee headcount for each brand."
    )

    st.subheader("1. Standard working hours")
    st.dataframe(pd.DataFrame([
        {"Block":"Shift 1","Start":"09:00","End":"11:00","Duration":"2 hours"},
        {"Block":"Shift 2","Start":"11:00","End":"13:00","Duration":"2 hours"},
        {"Block":"Lunch break","Start":"13:00","End":"14:00","Duration":"60 minutes"},
        {"Block":"Shift 3","Start":"14:00","End":"16:00","Duration":"2 hours"},
        {"Block":"Shift 4","Start":"16:00","End":"18:00","Duration":"2 hours"}
    ]),use_container_width=True,hide_index=True)
    st.caption("The daily operating window is 09:00–18:00. The lunch break is fixed from 13:00 to 14:00.")

    st.subheader("2. Mandatory roster rules")
    rules_col1,rules_col2=st.columns(2)
    with rules_col1:
        st.markdown("""
        - **No fixed headcount floor:** do not set a minimum of 2 or 3 employees simply because a brand needs coverage. The current scheduler does not use the legacy minimum-staff field.
        - **Team stays together:** employees assigned to the same brand and process are allocated to the same time block on a given date.
        - **Cross-brand work is allowed:** an employee may serve multiple brands/processes on the same day, but only in different time blocks.
        - **No overlapping shifts:** one employee cannot be assigned to two jobs during the same block.
        - **Availability matters:** weekly offs, leave, holidays and comp-offs are checked before scheduling.
        """)
    with rules_col2:
        st.markdown("""
        - **Operating days matter:** configure whether each brand/process works Monday–Saturday, Sundays and public holidays in Operating days.
        - **Keep assignments current:** add or remove team members in Team & assignments before generating a new roster.
        - **Review warnings:** a partial-team warning means one or more team members are unavailable; the available members may still be rostered together.
        - **Resolve critical issues:** if the whole team is unavailable or no common time block is free, the roster reports a critical issue and approval is blocked.
        - **Regenerate after changes:** changes to assignments, availability or operating days do not rewrite an already-saved roster. Generate a new draft to apply them.
        """)

    st.subheader("3. Recommended manager workflow")
    st.markdown("""
    1. **Check the employee directory and pods** to confirm the active team structure.
    2. **Set team membership** in Team & assignments. Assign every employee to the brand/process work they are trained and authorized to perform.
    3. **Set weekly offs, planned leave and comp-offs** in Availability & holidays.
    4. **Enter public holidays** for the selected month.
    5. **Configure operating days** separately for every brand/process pair.
    6. **Generate the monthly roster** from the sidebar.
    7. **Review all five views** (Company, Pod, Brand, Process and Employee), then inspect warnings and critical issues.
    8. **Resolve issues** by updating availability, team membership or operating-day settings, then generate a fresh draft.
    9. **Approve only after manager review** of the roster and all remaining warnings.
    """)

    st.subheader("4. How the scheduler allocates work")
    st.markdown("""
    - Assignments are grouped by **brand + process** into teams.
    - Larger teams are considered before smaller teams.
    - The scheduler looks for one common free block for all available members of a team.
    - Every available member of that team receives that same block.
    - An employee's already-used block cannot be reused for another assignment that day.
    - If no common block is available, the scheduler records a capacity conflict instead of double-booking anyone.
    """)

    with st.expander("5. Limitations managers must understand",expanded=True):
        st.warning("This is a deterministic assessment prototype, not an automatic workforce optimizer. Manager review is required.")
        st.markdown("""
        - **Four fixed blocks only:** the system currently uses four two-hour work blocks and one fixed lunch break. It does not create custom start/end times or shorter/longer shifts.
        - **Greedy allocation:** larger teams are scheduled first. The system does not search every possible combination to guarantee the globally best roster.
        - **Finite daily capacity:** an employee can receive at most one assignment in each of the four blocks. Too many assignments or competing team combinations can produce a capacity conflict.
        - **Team availability:** unavailable employees are omitted. If some team members are available, the available members remain together and the absent members are reported as a warning. If nobody is available, a critical issue is recorded.
        - **No skill/role engine:** the scheduler relies on manager-maintained assignments. It does not independently verify skills, language, client permissions or process certification.
        - **No workload weighting:** it does not balance call volume, ticket volume, sales targets, workload intensity or employee preferences.
        - **No automatic backup discovery:** it will not invent a replacement employee who is not assigned to that brand/process.
        - **Operating hours vs coverage demand:** a two-hour block is a scheduling allocation, not proof that the brand's real-world service demand is covered for the full day. Managers must ensure the configured team and operating hours meet client SLAs.
        - **No live notifications or approvals:** leave approvals, employee notifications, role-based access and change alerts are not implemented.
        - **Saved roster snapshots:** changes made after generation require a new roster draft; old saved rosters remain historical snapshots.
        - **Database persistence:** the included SQLite database is suitable for local assessment. Streamlit hosting may not guarantee persistent local files across redeployments; use managed persistent storage for production.
        """)

    st.subheader("6. Pre-approval checklist")
    st.markdown("""
    - [ ] Every active employee is in the correct pod and has the correct weekly off.
    - [ ] Every employee is assigned only to brands/processes they are authorized to handle.
    - [ ] All brand/process operating-day rules are correct.
    - [ ] Public holidays and planned unavailability are entered.
    - [ ] No critical capacity or full-team availability issues remain.
    - [ ] Warnings have been reviewed and accepted by the manager.
    - [ ] The Company, Pod, Brand, Process and Employee views have been checked.
    """)
    if employees:
        st.subheader("Employees by pod")
        st.bar_chart(pd.DataFrame(employees).groupby("pod_name").size())

with tabs[1]:
    rid=st.session_state.get("active_roster_id")
    if rid:
        entries=get_roster_entries(rid)
        if not entries.empty:
            view=st.radio("View roster by",["Company","Pod","Brand","Process","Employee"],horizontal=True)
            shown=entries
            if view=="Pod":
                value=st.selectbox("Pod",sorted(entries.pod_name.dropna().unique()))
                shown=entries[entries.pod_name==value]
            elif view=="Brand":
                value=st.selectbox("Brand",sorted(entries.brand_name.dropna().unique()))
                shown=entries[entries.brand_name==value]
            elif view=="Process":
                value=st.selectbox("Process",sorted(entries.process_name.dropna().unique()))
                shown=entries[entries.process_name==value]
            elif view=="Employee":
                value=st.selectbox("Employee",sorted(entries.employee_name.dropna().unique()))
                shown=entries[entries.employee_name==value]
            st.dataframe(shown,use_container_width=True,hide_index=True)
        st.subheader("Generation conflicts")
        conflicts=st.session_state.get("generated_conflicts",[])
        st.dataframe(pd.DataFrame(conflicts),use_container_width=True,hide_index=True)
        st.subheader("Validation issues")
        st.dataframe(pd.DataFrame(st.session_state.get("generated_issues",[])),use_container_width=True,hide_index=True)
    else:
        st.info("Generate a monthly roster from the sidebar to view it here.")

with tabs[2]:
    st.subheader("Current employee-to-brand/process teams")
    st.caption("Add more employees to a team or assign an employee to another brand. All members of the same brand/process team will receive the same shift.")
    if assignments:
        adf=pd.DataFrame(assignments)
        st.dataframe(adf[["assignment_id","employee_name","pod_name","brand_name","process_name"]]
                     if "pod_name" in adf.columns else adf,use_container_width=True,hide_index=True)
    if employees and brands and processes:
        empmap={f'{e["employee_name"]} — {e["pod_name"]} (ID {e["employee_id"]})':e["employee_id"] for e in employees}
        bmap={b["brand_name"]:b["brand_id"] for b in brands}
        pmap={p["process_name"]:p["process_id"] for p in processes}
        with st.form("add_team_member"):
            st.markdown("**Add employee to a brand/process team**")
            person=st.selectbox("Employee",list(empmap))
            brand=st.selectbox("Brand",list(bmap))
            process=st.selectbox("Process",list(pmap))
            add=st.form_submit_button("Add to team")
        if add:
            add_assignment(empmap[person],bmap[brand],pmap[process])
            st.success("Team membership saved. Generate a new roster to apply the change.")
            st.rerun()
        if assignments:
            idmap={f'#{a["assignment_id"]} — {a["employee_name"]} / {a["brand_name"]} / {a["process_name"]}':a["assignment_id"] for a in assignments}
            with st.form("remove_team_member"):
                selected=st.selectbox("Remove a team membership",list(idmap))
                remove=st.form_submit_button("Remove membership")
            if remove:
                remove_assignment(idmap[selected])
                st.success("Team membership removed.")
                st.rerun()

with tabs[3]:
    st.subheader("Employee availability")
    if employees:
        empmap={f'{e["employee_name"]} — {e["pod_name"]}':e["employee_id"] for e in employees}
        with st.form("availability_form"):
            person=st.selectbox("Employee",list(empmap))
            day=st.date_input("Date",value=date(int(year),int(month),1))
            status=st.selectbox("Status",["Available","Weekly Off","Leave","Holiday","Comp-off"])
            note=st.text_input("Note (optional)")
            save=st.form_submit_button("Save availability")
        if save:
            set_availability(empmap[person],day.isoformat(),status,note)
            st.success("Availability saved. Generate a new roster to recalculate.")
    st.subheader("Public holidays")
    with st.form("holiday_form"):
        hd=st.date_input("Holiday date",value=date(int(year),int(month),25),key="holiday_date")
        hn=st.text_input("Holiday name")
        hsave=st.form_submit_button("Add public holiday")
    if hsave and hn.strip():
        add_public_holiday(hd.isoformat(),hn.strip())
        st.success("Public holiday saved.")
    st.dataframe(pd.DataFrame(list_public_holidays(int(year),int(month))),use_container_width=True,hide_index=True)

with tabs[4]:
    st.subheader("Brand/process operating days")
    st.caption("These settings determine whether a team is rostered on weekdays, Sundays and public holidays. Employee headcount is not used as a minimum.")
    if brands and processes:
        bmap={b["brand_name"]:b["brand_id"] for b in brands}
        pmap={p["process_name"]:p["process_id"] for p in processes}
        with st.form("rule_form"):
            brand=st.selectbox("Brand",list(bmap))
            process=st.selectbox("Process",list(pmap))
            sun=st.checkbox("Operates on Sundays")
            hol=st.checkbox("Operates on public holidays")
            weekdays=st.checkbox("Operates Monday–Saturday",value=True)
            save=st.form_submit_button("Save operating days")
        if save:
            set_process_rule(bmap[brand],pmap[process],sun,hol,weekdays)
            st.success("Operating days saved.")
    if rules:
        r=pd.DataFrame(rules)
        st.dataframe(r.drop(columns=["min_staff"],errors="ignore"),use_container_width=True,hide_index=True)

with tabs[5]:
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
        if status!="Approved" and st.button("Approve selected roster"):
            try:
                approve_roster(int(selected))
                st.success("Roster approved.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    else:
        st.info("No saved rosters yet.")
