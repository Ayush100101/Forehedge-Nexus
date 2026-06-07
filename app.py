import streamlit as st
import pandas as pd
import sqlite3
from datetime import datetime, time, timedelta
import os
import altair as alt
import io
import time as time_module

from auth import (
    init_auth_db, register_user, login_user, get_all_users,
    approve_user, reject_user, promote_to_admin,
    create_ticket, get_tickets, get_ticket_by_id,
    add_ticket_reply, get_ticket_replies, update_ticket_status,
    get_ticket_stats, change_password
)
from emailer import (
    send_registration_pending, send_account_approved,
    send_ticket_raised_to_hr, send_ticket_confirmation_to_employee,
    send_ticket_reply_to_employee, send_ticket_reply_to_hr,
    send_ticket_status_update
)

st.set_page_config(page_title="Forehedge HR Portal", layout="wide", page_icon="🏢")

# ── Constants ─────────────────────────────────────────────────────────────────
DB_FILE = 'attendance_history.db'
HIDDEN_EMPLOYEES = ['IN00217']
HR_EMAIL = 'hr@forehedge.org'

# ── CSS ───────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;600;700;800&display=swap');
html, body, [class*="css"] { font-family: 'Plus Jakarta Sans', sans-serif !important; }
.stApp { background-color: #0b0f19; color: #e2e8f0; }
section[data-testid="stSidebar"] { background-color: #111827; border-right: 1px solid #1f2937; }
div[data-testid="stMetric"] {
    background: linear-gradient(145deg, #1f2937 0%, #111827 100%);
    padding: 20px; border-radius: 16px; border: 1px solid #374151;
    box-shadow: 0 4px 15px rgba(0,0,0,0.3); border-left: 4px solid #10b981;
    transition: all 0.3s ease;
}
div[data-testid="stMetric"]:hover { transform: translateY(-5px); box-shadow: 0 8px 25px rgba(16,185,129,0.15); }
div[data-testid="stMetricValue"] { color: #f8fafc; font-weight: 800; font-size: 2rem; }
div.stButton > button[kind="primary"] {
    background: linear-gradient(90deg, #10b981, #059669); color: white;
    border-radius: 10px; font-weight: 700; border: none;
    padding: 0.5rem 1rem; transition: all 0.3s ease;
    box-shadow: 0 4px 10px rgba(16,185,129,0.3);
}
div.stButton > button[kind="primary"]:hover {
    background: linear-gradient(90deg, #34d399, #10b981);
    transform: translateY(-2px); box-shadow: 0 6px 15px rgba(16,185,129,0.5);
}
div.stButton > button[kind="secondary"] {
    background: #1f2937; color: #e2e8f0; border: 1px solid #374151;
    border-radius: 10px; font-weight: 600; transition: all 0.3s ease;
}
div.stButton > button[kind="secondary"]:hover { background: #374151; color: white; }
h1, h2, h3 { color: #f8fafc !important; font-weight: 800 !important; letter-spacing: -0.5px; }
.gradient-header {
    background: linear-gradient(to right, #34d399, #3b82f6);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    font-weight: 800; font-size: 2.5rem; margin-bottom: 0.5rem; padding-top: 1rem;
}
.auth-card {
    background: linear-gradient(145deg, #1f2937, #111827);
    border: 1px solid #374151; border-radius: 20px; padding: 40px;
    max-width: 480px; margin: 0 auto; box-shadow: 0 20px 60px rgba(0,0,0,0.5);
}
.ticket-card {
    background: #111827; border: 1px solid #1f2937; border-radius: 12px;
    padding: 16px 20px; margin-bottom: 12px; transition: all 0.2s;
}
.ticket-card:hover { border-color: #374151; box-shadow: 0 4px 12px rgba(0,0,0,0.3); }
.status-open { background: #1e3a5f; color: #60a5fa; padding: 3px 10px; border-radius: 20px; font-size: 12px; font-weight: 700; }
.status-inprogress { background: #422006; color: #fb923c; padding: 3px 10px; border-radius: 20px; font-size: 12px; font-weight: 700; }
.status-resolved { background: #052e16; color: #4ade80; padding: 3px 10px; border-radius: 20px; font-size: 12px; font-weight: 700; }
.status-closed { background: #1f2937; color: #9ca3af; padding: 3px 10px; border-radius: 20px; font-size: 12px; font-weight: 700; }
.reply-bubble-hr { background: #1a2e22; border-left: 3px solid #10b981; padding: 12px 16px; border-radius: 0 12px 12px 12px; margin: 8px 0; }
.reply-bubble-emp { background: #1a1f35; border-left: 3px solid #3b82f6; padding: 12px 16px; border-radius: 12px 0 12px 12px; margin: 8px 0; }
div[data-testid="stTabs"] button[data-baseweb="tab"] { background-color: transparent; color: #9ca3af; font-weight: 600; padding: 10px 20px; font-size: 1rem; }
div[data-testid="stTabs"] button[data-baseweb="tab"][aria-selected="true"] { color: #10b981; }
div[data-testid="stExpander"] { background-color: #111827; border: 1px solid #374151; border-radius: 12px; overflow: hidden; }
div[data-testid="stExpander"] summary p { font-weight: 700; color: #34d399; }
</style>
""", unsafe_allow_html=True)

# ── DB Init ───────────────────────────────────────────────────────────────────
init_auth_db()

# ── Session State ─────────────────────────────────────────────────────────────
for key in ['user', 'auth_page', 'processed_df', 'last_raw_file', 'last_date',
            'viewing_ticket', 'admin_viewing_ticket']:
    if key not in st.session_state:
        st.session_state[key] = None
if 'auth_page' not in st.session_state or st.session_state['auth_page'] is None:
    st.session_state['auth_page'] = 'login'

# ═════════════════════════════════════════════════════════════════════════════
# ORIGINAL ATTENDANCE / PAYROLL HELPER FUNCTIONS (unchanged from original app)
# ═════════════════════════════════════════════════════════════════════════════

def get_hidden_employees():
    hidden = list(HIDDEN_EMPLOYEES)
    try:
        conn = sqlite3.connect(DB_FILE)
        df = pd.read_sql("SELECT person_id FROM inactive_employees", conn)
        conn.close()
        if not df.empty:
            hidden.extend(df['person_id'].tolist())
    except:
        pass
    return hidden

def set_salary(person_id, name, salary):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO employee_salary (person_id, name, monthly_salary) VALUES (?, ?, ?)", (person_id, name, salary))
    conn.commit(); conn.close()

def set_opening_balance(person_id, name, pl, sl, cl, comp=0.0):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO leave_opening (person_id, name, pl_open, sl_open, cl_open, comp_open) VALUES (?, ?, ?, ?, ?, ?)", (person_id, name, pl, sl, cl, comp))
    conn.commit(); conn.close()

def credit_monthly_leaves(month_str, employee_list):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT count(*) FROM leave_credits WHERE credit_month = ?", (month_str,))
    if c.fetchone()[0] > 0:
        conn.close()
        return False, "Already Credited for this month!"
    records = []
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    hidden_emps = get_hidden_employees()
    for pid in employee_list:
        if pid not in hidden_emps:
            records.append((month_str, pid, 1.0, 0.5, 0.5, 0.0, now))
    c.executemany("INSERT INTO leave_credits (credit_month, person_id, pl_credit, sl_credit, cl_credit, comp_credit, added_on) VALUES (?, ?, ?, ?, ?, ?, ?)", records)
    conn.commit(); conn.close()
    return True, f"Successfully credited leaves to {len(records)} employees."

def get_leave_balances():
    conn = sqlite3.connect(DB_FILE)
    df_open = pd.read_sql("SELECT * FROM leave_opening", conn)
    if 'comp_open' not in df_open.columns: df_open['comp_open'] = 0.0
    if df_open.empty: df_open = pd.DataFrame(columns=['person_id', 'name', 'pl_open', 'sl_open', 'cl_open', 'comp_open'])
    df_cred_raw = pd.read_sql("SELECT * FROM leave_credits", conn)
    if 'comp_credit' not in df_cred_raw.columns: df_cred_raw['comp_credit'] = 0.0
    if not df_cred_raw.empty:
        df_credits = df_cred_raw.groupby('person_id').agg(pl_added=('pl_credit','sum'), sl_added=('sl_credit','sum'), cl_added=('cl_credit','sum'), comp_added=('comp_credit','sum')).reset_index()
    else:
        df_credits = pd.DataFrame(columns=['person_id','pl_added','sl_added','cl_added','comp_added'])
    query_used = """SELECT person_id,
        SUM(CASE WHEN status='PL' THEN 1 WHEN status='Half PL' THEN 0.5 ELSE 0 END) as pl_used,
        SUM(CASE WHEN status='SL' THEN 1 WHEN status='Half SL' THEN 0.5 ELSE 0 END) as sl_used,
        SUM(CASE WHEN status='CL' THEN 1 WHEN status='Half CL' THEN 0.5 ELSE 0 END) as cl_used,
        SUM(CASE WHEN status IN ('CompOff','CO') THEN 1 WHEN status='Half CompOff' THEN 0.5 ELSE 0 END) as comp_used
        FROM attendance GROUP BY person_id"""
    df_used = pd.read_sql(query_used, conn)
    conn.close()
    all_emps = load_history()[['person_id','name']].drop_duplicates()
    merged = all_emps.merge(df_open, on=['person_id','name'], how='left').fillna(0)
    merged = merged.merge(df_credits, on='person_id', how='left').fillna(0)
    merged = merged.merge(df_used, on='person_id', how='left').fillna(0)
    merged['PL_Balance'] = (merged['pl_open'] + merged['pl_added']) - merged['pl_used']
    merged['SL_Balance'] = (merged['sl_open'] + merged['sl_added']) - merged['sl_used']
    merged['CL_Balance'] = (merged['cl_open'] + merged['cl_added']) - merged['cl_used']
    merged['CompOff_Balance'] = (merged['comp_open'] + merged['comp_added']) - merged['comp_used']
    return merged

def get_db_status():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    try:
        c.execute("SELECT MIN(date), MAX(date), COUNT(*) FROM attendance")
        res = c.fetchone(); conn.close(); return res
    except:
        conn.close(); return None, None, 0

def get_date_summaries():
    conn = sqlite3.connect(DB_FILE)
    try:
        df = pd.read_sql("SELECT date, COUNT(person_id) as total_punches FROM attendance GROUP BY date ORDER BY date DESC", conn)
    except:
        df = pd.DataFrame()
    conn.close()
    if not df.empty:
        df['date_obj'] = pd.to_datetime(df['date'])
        df['Day'] = df['date_obj'].dt.day_name()
        df['Date'] = df['date_obj'].dt.strftime('%b %d, %Y')
        df = df[['Date','Day','total_punches']].rename(columns={'total_punches':'Total Records Saved'})
    return df

def purge_cycle_data(start_d, end_d):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("DELETE FROM attendance WHERE date >= ? AND date <= ?", (start_d.strftime('%Y-%m-%d'), end_d.strftime('%Y-%m-%d')))
    deleted_count = c.rowcount
    conn.commit(); conn.close()
    return deleted_count

def enforce_leave_balances(df):
    balances = get_leave_balances()
    messages = []
    leave_map = {'PL':'PL','SL':'SL','CL':'CL','CompOff':'CompOff','CO':'CompOff'}
    for idx, row in df.iterrows():
        pid = str(row['Person ID']); status = row['Attendance Status']; name = row['Name']
        if status in leave_map:
            l_type = leave_map[status]
            emp_bal = balances[balances['person_id'] == pid]
            bal = emp_bal.iloc[0][f"{l_type}_Balance"] if not emp_bal.empty else 0.0
            if bal >= 1.0: pass
            elif bal > 0:
                df.at[idx,'Attendance Status'] = f"Half {l_type}"
                df.at[idx,'Remarks'] = str(df.at[idx,'Remarks']) + f" [Auto-Cap: 0.5 {l_type} remaining]"
                messages.append(f"⚠️ **{name}**: Only 0.5 {l_type} left. Applied as **Half {l_type} + Half LOP**.")
            else:
                df.at[idx,'Attendance Status'] = "LOP"
                df.at[idx,'Remarks'] = str(df.at[idx,'Remarks']) + f" [Auto-Cap: Zero {l_type} balance]"
                messages.append(f"❌ **{name}**: No {l_type} balance remaining. Converted to **Full LOP**.")
    return df, messages

def save_to_db(df, selected_date):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    date_str = selected_date.strftime('%Y-%m-%d')
    existing_data = {}
    try:
        c.execute("SELECT person_id, status, admin_note FROM attendance WHERE date = ?", (date_str,))
        for pid, stat, note in c.fetchall():
            if stat in ['PL','SL','CL','CompOff','LOP','Work From Home','Half Day','Half PL','Half SL','Half CL','Half CompOff']:
                existing_data[str(pid)] = {'status': stat, 'note': note}
            elif note: existing_data[str(pid)] = {'status': None, 'note': note}
    except: pass
    c.execute("DELETE FROM attendance WHERE date = ?", (date_str,))
    records = []
    df_clean = df.drop_duplicates(subset=['Person ID'])
    for _, row in df_clean.iterrows():
        pid = str(row['Person ID'])
        saved = existing_data.get(pid, {})
        final_status = saved.get('status', row['Attendance Status'])
        final_note = saved.get('note', row.get('admin_note'))
        remarks_txt = row['Remarks']
        records.append((date_str, pid, row['Name'], row.get('Department','N/A'), str(row['Shift Start']), str(row['Shift End']),
            str(row['Actual In']) if pd.notnull(row['Actual In']) else None,
            str(row['Actual Out']) if pd.notnull(row['Actual Out']) else None,
            final_status, 1 if 'Late' in remarks_txt else 0, 1 if 'Early' in remarks_txt else 0, remarks_txt, final_note))
    c.executemany('INSERT INTO attendance VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', records)
    conn.commit(); conn.close()
    return len(records)

def update_manual_record(person_id, date_str, new_status, note_text):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("UPDATE attendance SET status = ?, admin_note = ? WHERE person_id = ? AND date = ?", (new_status, note_text, person_id, date_str))
    conn.commit(); conn.close()

def bulk_update_records(date_str, person_ids, new_status, note_text, clear_penalties=False):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    query = "UPDATE attendance SET status = ?, admin_note = ?"
    if clear_penalties: query += ", is_late = 0, is_early = 0, remarks = 'Excused (On Time)'"
    query += " WHERE date = ? AND person_id = ?"
    for pid in person_ids: c.execute(query, (new_status, note_text, date_str, pid))
    conn.commit(); conn.close()

def format_12hr(t_str):
    if pd.isna(t_str) or t_str == 'None': return "-"
    try: return pd.to_datetime(t_str).strftime('%I:%M %p')
    except:
        try: return datetime.strptime(str(t_str), "%H:%M:%S").time().strftime("%I:%M %p")
        except: return str(t_str)

def load_history():
    conn = sqlite3.connect(DB_FILE)
    df = pd.read_sql("SELECT * FROM attendance", conn)
    conn.close()
    if not df.empty:
        df = df[~df['person_id'].isin(get_hidden_employees())]
        df['Day'] = pd.to_datetime(df['date']).dt.day_name()
        for col in ['shift_start','shift_end','actual_in','actual_out']:
            df[f"{col}_display"] = df[col].apply(format_12hr)
    return df

def load_history_for_employee(employee_id):
    conn = sqlite3.connect(DB_FILE)
    df = pd.read_sql("SELECT * FROM attendance WHERE person_id = ?", conn, params=(employee_id,))
    conn.close()
    if not df.empty:
        df['Day'] = pd.to_datetime(df['date']).dt.day_name()
        for col in ['shift_start','shift_end','actual_in','actual_out']:
            df[f"{col}_display"] = df[col].apply(format_12hr)
    return df

def get_payroll_dates(month_name, year):
    month_map = {'January':1,'February':2,'March':3,'April':4,'May':5,'June':6,'July':7,'August':8,'September':9,'October':10,'November':11,'December':12}
    m_num = month_map[month_name]
    end_date = datetime(year, m_num, 25).date()
    start_date = datetime(year-1, 12, 26).date() if m_num == 1 else datetime(year, m_num-1, 26).date()
    return start_date, end_date

def clean_ref_times(df, col_name):
    df[col_name] = pd.to_datetime(df[col_name], format='%I:%M %p', errors='coerce').fillna(
                   pd.to_datetime(df[col_name], format='%H:%M:%S', errors='coerce'))
    return df

def process_attendance(df_raw, df_ref, df_leaves, process_date, override_end_time=None):
    df_raw.columns = df_raw.columns.str.strip()
    if 'Time' not in df_raw.columns:
        st.error("Raw file missing 'Time' column"); return pd.DataFrame()
    if 'Person ID' in df_raw.columns:
        df_raw['Person ID'] = df_raw['Person ID'].astype(str).str.replace("'","",regex=False).str.strip()
    df_raw['Time'] = pd.to_datetime(df_raw['Time'].astype(str).str.replace('_',' ',regex=False).str.strip(), format='%I:%M:%S %p', errors='coerce')
    df_punch = df_raw.groupby(['Person ID']).agg(Actual_In=('Time','min'), Actual_Out=('Time','max'), Raw_Name=('Name','first'), Raw_Dept=('Department','first')).reset_index()
    rename_map = {'ID':'Person ID','Punch In':'Shift Start','Punch Out':'Shift End'}
    df_ref.rename(columns=rename_map, inplace=True)
    df_ref = df_ref.drop_duplicates(subset=['Person ID'])
    df_ref['Person ID'] = df_ref['Person ID'].astype(str).str.strip()
    if 'Shift Start' in df_ref.columns: df_ref = clean_ref_times(df_ref, 'Shift Start')
    if 'Shift End' in df_ref.columns: df_ref = clean_ref_times(df_ref, 'Shift End')
    if 'Group' not in df_ref.columns: df_ref['Group'] = 'General'
    else: df_ref['Group'] = df_ref['Group'].astype(str).str.strip()
    if override_end_time:
        new_time_dt = datetime.combine(datetime.today(), override_end_time)
        df_ref['Shift End'] = new_time_dt
    leave_lookup = {}
    if df_leaves is not None:
        df_leaves.columns = df_leaves.columns.str.strip()
        if 'Date' in df_leaves.columns and 'Person ID' in df_leaves.columns and 'Leave Type' in df_leaves.columns:
            df_leaves['Date'] = pd.to_datetime(df_leaves['Date'], errors='coerce').dt.date
            df_leaves['Person ID'] = df_leaves['Person ID'].astype(str).str.strip()
            current_date_leaves = df_leaves[df_leaves['Date'] == process_date]
            leave_lookup = dict(zip(current_date_leaves['Person ID'], current_date_leaves['Leave Type']))
    merged = pd.merge(df_ref, df_punch, on='Person ID', how='left')
    if 'Name' in merged.columns: merged['Name'] = merged['Name'].fillna(merged['Raw_Name'])
    else: merged['Name'] = merged['Raw_Name']
    day_of_week = pd.to_datetime(process_date).weekday()
    day_name = pd.to_datetime(process_date).day_name()
    def time_diff_minutes(t1, t2):
        dummy_date = datetime.today().date()
        return (datetime.combine(dummy_date, t1) - datetime.combine(dummy_date, t2)).total_seconds() / 60
    results = []
    for _, row in merged.iterrows():
        status = "Present"; remarks = []; pid = str(row['Person ID']); group = row.get('Group','General')
        if pd.isnull(row['Actual_In']):
            if pid in leave_lookup:
                status = leave_lookup[pid]; remarks.append(f"On Leave ({status})")
            else:
                is_holiday = False
                if 'Real estate' in group and day_of_week == 0: is_holiday = True
                elif 'Real estate' not in group and (day_of_week == 5 or day_of_week == 6): is_holiday = True
                if is_holiday: status = "Week Off"; remarks.append("Week Off")
                else: status = "Absent"; remarks.append("Absent")
        else:
            if 'Shift Start' in row and pd.notnull(row['Shift Start']):
                if row['Actual_In'].time() > row['Shift Start'].time():
                    diff = time_diff_minutes(row['Actual_In'].time(), row['Shift Start'].time())
                    if diff > 60: status = "Half Day"; remarks.append(f"Late {int(diff)}m (Half Day)")
                    else: remarks.append("Late Arrival")
            if 'Shift End' in row and pd.notnull(row['Actual_Out']) and pd.notnull(row['Shift End']):
                if row['Actual_Out'].time() < row['Shift End'].time():
                    remarks.append("Early Departure")
        results.append({'Date': process_date, 'Day': day_name, 'Person ID': pid, 'Name': row['Name'],
            'Department': row.get('Department', row.get('Raw_Dept','N/A')),
            'Shift Start': row['Shift Start'].time() if pd.notnull(row['Shift Start']) else None,
            'Shift End': row['Shift End'].time() if pd.notnull(row['Shift End']) else None,
            'Actual In': row['Actual_In'].time() if pd.notnull(row['Actual_In']) else None,
            'Actual Out': row['Actual_Out'].time() if pd.notnull(row['Actual_Out']) else None,
            'Attendance Status': status, 'Remarks': ", ".join(remarks) if remarks else "On Time"})
    final_df = pd.DataFrame(results)
    if not final_df.empty:
        final_df = final_df[~final_df['Person ID'].isin(get_hidden_employees())]
        for col in ['Shift Start','Shift End','Actual In','Actual Out']:
            final_df[col] = final_df[col].apply(lambda x: x.strftime('%I:%M %p') if x else "-")
    return final_df

def generate_master_excel(filtered_df, start_date, end_date, payroll_stats_df=None):
    delta = end_date - start_date
    date_list = [start_date + timedelta(days=i) for i in range(delta.days + 1)]
    emps = filtered_df.sort_values('date').drop_duplicates(subset=['person_id','name'], keep='last').sort_values('name')
    data = []; style_matrix = []
    def format_datetime_excel(d_obj, t_str):
        if pd.isna(t_str) or str(t_str) == 'None' or str(t_str).strip() == '': return ""
        try:
            t_obj = datetime.strptime(str(t_str), "%H:%M:%S").time()
            return datetime.combine(d_obj, t_obj).strftime("%d/%m/%y %I:%M %p")
        except: return str(t_str)
    for idx, emp in enumerate(emps.itertuples()):
        emp_id = emp.person_id; emp_data = filtered_df[filtered_df['person_id'] == emp_id]
        row = {'Sr.No': idx+1, 'Emp code': emp_id, 'Organization': emp.department, 'Person Name': emp.name}
        row_style = {'Sr.No':'','Emp code':'','Organization':'','Person Name':''}
        for d_obj in date_list:
            d_str = d_obj.strftime('%Y-%m-%d'); display_date = d_obj.strftime('%d-%b')
            col_in = f"IN_{d_str}"; col_out = f"OUT_{d_str}"
            day_rec = emp_data[emp_data['date'] == d_str]
            if not day_rec.empty:
                rec = day_rec.iloc[0]; raw_status = rec['status']; is_late = rec['is_late']
                act_in = rec['actual_in']; act_out = rec['actual_out']
                if raw_status == 'Present': stat_code = 'P'
                elif raw_status == 'Week Off': stat_code = 'WO'
                elif raw_status in ['Absent','LOP']: stat_code = 'LOP'
                elif raw_status == 'Half Day': stat_code = 'HD'
                elif raw_status == 'Work From Home': stat_code = 'WFH'
                elif raw_status in ['CompOff','CO']: stat_code = 'CO'
                elif raw_status in ['Half PL','Half SL','Half CL','Half CompOff']: stat_code = raw_status
                else: stat_code = raw_status
                in_val, out_val = "", ""
                if stat_code in ['P','WFH','HD']:
                    in_val = format_datetime_excel(d_obj, act_in); out_val = format_datetime_excel(d_obj, act_out)
                else:
                    if stat_code == 'LOP': in_val, out_val = 'LOP', 'LOP'
                    elif stat_code == 'WO': in_val, out_val = 'Week Off', ''
                    elif stat_code in ['HL','HOLIDAY']: in_val, out_val = 'HOLIDAY', ''
                    else: in_val, out_val = stat_code, ''
                row[display_date] = stat_code; row[col_in] = in_val; row[col_out] = out_val
                bg_color = ""; text_color = "black"
                if stat_code in ['WO','HL','HOLIDAY','Week Off']: bg_color = "#92D050"
                elif stat_code in ['LOP','Absent']: bg_color, text_color = "#FF0000", "white"
                elif stat_code in ['PL','SL','CL','CompOff','CO','HD','Half PL','Half SL','Half CL','Half CompOff']: bg_color = "#00B0F0"
                elif stat_code in ['P','WFH'] and is_late == 1: bg_color = "#FFFF00"
                base_style = f"background-color: {bg_color}; color: {text_color}; text-align: center; border: 1px solid black;" if bg_color else "text-align: center;"
                row_style[display_date] = base_style; row_style[col_in] = base_style; row_style[col_out] = base_style
            else:
                row[display_date] = row[col_in] = row[col_out] = ""
                row_style[display_date] = row_style[col_in] = row_style[col_out] = ""
        base_sal = amt_reduced = reason = lop_val = leaves_taken = in_hand = "-"
        if payroll_stats_df is not None and not payroll_stats_df.empty:
            emp_pay = payroll_stats_df[payroll_stats_df['person_id'] == emp_id]
            if not emp_pay.empty:
                pay_row = emp_pay.iloc[0]
                base_val = pay_row.get('monthly_salary', 0)
                base_sal = f"₹ {base_val:,.0f}" if base_val > 0 else "-"
                deduct_val = pay_row.get('Deducted_Amount', 0)
                amt_reduced = f"₹ {deduct_val:,.0f}" if deduct_val > 0 else "-"
                reason_raw = pay_row.get('Deduction_Breakdown', '-')
                reason = reason_raw if "Flawless" not in str(reason_raw) else "-"
                deduct_days = pay_row.get('Total_Deductions', 0)
                lop_val = f"{deduct_days:g}" if deduct_days > 0 else "-"
                leaves_taken = pay_row.get('Leaves_Taken_Text', '-')
                in_hand_val = pay_row.get('Final_Salary', 0)
                in_hand = f"₹ {in_hand_val:,.0f}" if in_hand_val > 0 else "-"
        row['Base Salary (No Deductions)'] = base_sal; row['Amount Reduced'] = amt_reduced
        row['Reason Of Deduction'] = reason; row['LOP'] = lop_val
        row['Leaves Taken'] = leaves_taken; row['Final In Hand Salary'] = in_hand
        row_style['Base Salary (No Deductions)'] = "text-align: center; border: 1px solid black; font-weight: bold; background-color: #E2EFDA; color: black;"
        row_style['Amount Reduced'] = "text-align: center; border: 1px solid black; font-weight: bold; background-color: #FCE4D6; color: black;"
        row_style['Reason Of Deduction'] = "text-align: center; border: 1px solid black; font-weight: bold; background-color: #FFF2CC; color: black;"
        row_style['LOP'] = "text-align: center; border: 1px solid black; font-weight: bold; background-color: #FFF2CC; color: black;"
        row_style['Leaves Taken'] = "text-align: center; border: 1px solid black; font-weight: bold; background-color: #FFF2CC; color: black;"
        row_style['Final In Hand Salary'] = "text-align: center; border: 1px solid black; font-weight: bold; background-color: #D9EAD3; color: #274E13;"
        data.append(row); style_matrix.append(row_style)
    df_export = pd.DataFrame(data); df_style = pd.DataFrame(style_matrix)
    clean_cols = []; in_c = 0; out_c = 0
    for c in df_export.columns:
        if str(c).startswith("IN_"): clean_cols.append(f"IN{' '*in_c}"); in_c += 1
        elif str(c).startswith("OUT_"): clean_cols.append(f"OUT{' '*out_c}"); out_c += 1
        else: clean_cols.append(c)
    df_export.columns = clean_cols; df_style.columns = clean_cols
    styled_df = df_export.style.apply(lambda x: df_style, axis=None)
    output = io.BytesIO()
    try:
        with pd.ExcelWriter(output, engine='xlsxwriter') as writer: styled_df.to_excel(writer, index=False, sheet_name="Master Report")
    except:
        with pd.ExcelWriter(output, engine='openpyxl') as writer: styled_df.to_excel(writer, index=False, sheet_name="Master Report")
    return output.getvalue()

def get_all_employees(ref_file_obj):
    emp_list = pd.DataFrame(columns=['person_id','name'])
    try:
        conn = sqlite3.connect(DB_FILE)
        db_emps = pd.read_sql("SELECT DISTINCT person_id, name FROM attendance", conn)
        conn.close()
        if not db_emps.empty: emp_list = pd.concat([emp_list, db_emps], ignore_index=True)
    except: pass
    if ref_file_obj is not None:
        try:
            ref_file_obj.seek(0)
            temp_ref = pd.read_csv(ref_file_obj) if ref_file_obj.name.endswith('.csv') else pd.read_excel(ref_file_obj)
            temp_ref.columns = temp_ref.columns.str.strip()
            if 'ID' in temp_ref.columns: temp_ref.rename(columns={'ID':'person_id'}, inplace=True)
            elif 'Person ID' in temp_ref.columns: temp_ref.rename(columns={'Person ID':'person_id'}, inplace=True)
            if 'Name' in temp_ref.columns: temp_ref.rename(columns={'Name':'name'}, inplace=True)
            if 'person_id' in temp_ref.columns and 'name' in temp_ref.columns:
                ref_emps = temp_ref[['person_id','name']].dropna().astype(str)
                emp_list = pd.concat([emp_list, ref_emps], ignore_index=True)
            ref_file_obj.seek(0)
        except: pass
    if not emp_list.empty:
        emp_list['person_id'] = emp_list['person_id'].str.strip()
        emp_list = emp_list[~emp_list['person_id'].isin(get_hidden_employees())]
        emp_list = emp_list.drop_duplicates(subset=['person_id'], keep='last').sort_values('name')
    return emp_list

def premium_color_rows(val):
    val_str = str(val)
    if 'Absent' in val_str or 'LOP' in val_str: return 'background-color: rgba(239,68,68,0.15); color: #fca5a5; font-weight: 700;'
    if 'Half Day' in val_str: return 'background-color: rgba(168,85,247,0.15); color: #d8b4fe; font-weight: 700;'
    if 'Week Off' in val_str or 'HOLIDAY' in val_str or 'HL' in val_str: return 'background-color: rgba(16,185,129,0.15); color: #6ee7b7; font-weight: 700;'
    if 'Late' in val_str or 'Early' in val_str: return 'background-color: rgba(245,158,11,0.15); color: #fcd34d; font-weight: 700;'
    if 'PL' in val_str or 'SL' in val_str or 'CL' in val_str or 'CompOff' in val_str or 'CO' in val_str: return 'background-color: rgba(59,130,246,0.15); color: #93c5fd; font-weight: 700;'
    if 'Present' in val_str or 'Work From Home' in val_str: return 'color: #94a3b8;'
    return ''

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS attendance (date TEXT, person_id TEXT, name TEXT, department TEXT, shift_start TEXT, shift_end TEXT, actual_in TEXT, actual_out TEXT, status TEXT, is_late INTEGER, is_early INTEGER, remarks TEXT, admin_note TEXT, PRIMARY KEY (date, person_id))''')
    c.execute('''CREATE TABLE IF NOT EXISTS leave_opening (person_id TEXT PRIMARY KEY, name TEXT, pl_open REAL DEFAULT 0, sl_open REAL DEFAULT 0, cl_open REAL DEFAULT 0)''')
    c.execute('''CREATE TABLE IF NOT EXISTS leave_credits (id INTEGER PRIMARY KEY AUTOINCREMENT, credit_month TEXT, person_id TEXT, pl_credit REAL, sl_credit REAL, cl_credit REAL, added_on TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS employee_salary (person_id TEXT PRIMARY KEY, name TEXT, monthly_salary REAL DEFAULT 0)''')
    c.execute('''CREATE TABLE IF NOT EXISTS inactive_employees (person_id TEXT PRIMARY KEY, name TEXT)''')
    try: c.execute("ALTER TABLE attendance ADD COLUMN admin_note TEXT")
    except: pass
    try: c.execute("ALTER TABLE leave_opening ADD COLUMN comp_open REAL DEFAULT 0")
    except: pass
    try: c.execute("ALTER TABLE leave_credits ADD COLUMN comp_credit REAL DEFAULT 0")
    except: pass
    conn.commit(); conn.close()

init_db()

# ═════════════════════════════════════════════════════════════════════════════
# AUTH PAGES
# ═════════════════════════════════════════════════════════════════════════════

def show_login_page():
    st.markdown("<div class='gradient-header' style='text-align:center;'>🏢 Forehedge HR Portal</div>", unsafe_allow_html=True)
    st.markdown("<p style='text-align:center; color:#94a3b8; margin-bottom:32px;'>Sign in to access your HR dashboard</p>", unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 1.2, 1])
    with col2:
        with st.container(border=True):
            st.markdown("### 🔐 Sign In")
            email = st.text_input("Email Address", placeholder="you@forehedge.org", key="login_email")
            password = st.text_input("Password", type="password", placeholder="Enter your password", key="login_password")
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("Sign In →", type="primary", use_container_width=True):
                if email and password:
                    with st.spinner("Authenticating..."):
                        success, msg, user = login_user(email, password)
                    if success:
                        st.session_state['user'] = user
                        st.rerun()
                    else:
                        st.error(f"🚫 {msg}")
                else:
                    st.warning("Please enter your email and password.")
            st.markdown("<br>", unsafe_allow_html=True)
            st.markdown("<div style='text-align:center;'>", unsafe_allow_html=True)
            if st.button("Don't have an account? Register here", use_container_width=True):
                st.session_state['auth_page'] = 'register'
                st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)

def show_register_page():
    st.markdown("<div class='gradient-header' style='text-align:center;'>🏢 Forehedge HR Portal</div>", unsafe_allow_html=True)
    st.markdown("<p style='text-align:center; color:#94a3b8; margin-bottom:32px;'>Create your employee account</p>", unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 1.2, 1])
    with col2:
        with st.container(border=True):
            st.markdown("### 📝 Register")
            st.caption("Only @forehedge.org email addresses are allowed.")
            full_name = st.text_input("Full Name", placeholder="Alex", key="reg_name")
            email = st.text_input("Company Email", placeholder="Alex.t@forehedge.org", key="reg_email")
            emp_id = st.text_input("Employee ID (optional)", placeholder="e.g. IN00123", key="reg_empid")
            password = st.text_input("Password", type="password", placeholder="Min 8 chars, 1 uppercase, 1 number", key="reg_pass")
            confirm_pass = st.text_input("Confirm Password", type="password", placeholder="Re-enter password", key="reg_confirm")
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("Create Account", type="primary", use_container_width=True):
                if not all([full_name, email, password, confirm_pass]):
                    st.warning("Please fill in all required fields.")
                elif password != confirm_pass:
                    st.error("Passwords do not match.")
                else:
                    with st.spinner("Creating account..."):
                        success, msg = register_user(email, password, full_name, emp_id)
                    if success:
                        st.success(f"✅ {msg}")
                        send_registration_pending(email, full_name)
                        time_module.sleep(2)
                        st.session_state['auth_page'] = 'login'
                        st.rerun()
                    else:
                        st.error(f"🚫 {msg}")
            if st.button("← Back to Login", use_container_width=True):
                st.session_state['auth_page'] = 'login'
                st.rerun()

# ═════════════════════════════════════════════════════════════════════════════
# EMPLOYEE DASHBOARD
# ═════════════════════════════════════════════════════════════════════════════

def show_employee_dashboard(user):
    # Sidebar
    with st.sidebar:
        if os.path.exists("logo.jpeg"): st.image("logo.jpeg", width=180)
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown(f"**👤 {user['full_name']}**")
        st.caption(f"📧 {user['email']}")
        if user.get('employee_id'):
            st.caption(f"🪪 ID: {user['employee_id']}")
        st.markdown("---")
        if st.button("🚪 Sign Out", use_container_width=True):
            st.session_state['user'] = None
            st.session_state['viewing_ticket'] = None
            st.rerun()

    st.markdown(f"<div class='gradient-header'>Welcome, {user['full_name'].split()[0]}! 👋</div>", unsafe_allow_html=True)
    st.caption("Your personal HR dashboard — attendance, payroll, leaves & support.")
    st.markdown("<br>", unsafe_allow_html=True)

    emp_id = user.get('employee_id', '').strip()

    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📋 My Attendance", "💰 My Payroll", "🍃 My Leaves", "🎫 Support Tickets", "⚙️ Settings"
    ])

    # ── TAB 1: MY ATTENDANCE ─────────────────────────────────────────────────
    with tab1:
        st.markdown("### 📋 My Attendance Records")
        if not emp_id:
            st.warning("⚠️ Your profile doesn't have an Employee ID linked. Please contact HR to link your ID.")
        else:
            hist = load_history_for_employee(emp_id)
            if hist.empty:
                st.info("No attendance records found for your Employee ID. Records will appear here once HR processes your attendance.")
            else:
                col_f1, col_f2 = st.columns(2)
                sel_month = col_f1.selectbox("Filter by Month", ['All'] + ['January','February','March','April','May','June','July','August','September','October','November','December'], key="emp_att_month")
                sel_year = col_f2.number_input("Year", 2024, 2030, datetime.now().year, key="emp_att_year")

                hist['date_obj'] = pd.to_datetime(hist['date'])
                filtered = hist.copy()
                if sel_month != 'All':
                    month_map = {'January':1,'February':2,'March':3,'April':4,'May':5,'June':6,'July':7,'August':8,'September':9,'October':10,'November':11,'December':12}
                    filtered = filtered[
                        (filtered['date_obj'].dt.month == month_map[sel_month]) &
                        (filtered['date_obj'].dt.year == sel_year)
                    ]

                if not filtered.empty:
                    present = len(filtered[filtered['status'].isin(['Present','Work From Home'])])
                    absent = len(filtered[filtered['status'].isin(['Absent','LOP'])])
                    late = int(filtered['is_late'].sum())
                    leaves = len(filtered[filtered['status'].isin(['PL','SL','CL','CompOff','CO','Half PL','Half SL','Half CL'])])

                    c1, c2, c3, c4 = st.columns(4)
                    c1.metric("✅ Present Days", present)
                    c2.metric("❌ Absent/LOP", absent)
                    c3.metric("⏰ Late Arrivals", late)
                    c4.metric("🍃 Leave Days", leaves)
                    st.markdown("<br>", unsafe_allow_html=True)

                    display_cols = ['date','Day','status','actual_in_display','actual_out_display','remarks','admin_note']
                    available = [c for c in display_cols if c in filtered.columns]
                    st.dataframe(
                        filtered[available].sort_values('date', ascending=False).style.map(premium_color_rows, subset=['status']),
                        use_container_width=True, hide_index=True, height=400
                    )
                else:
                    st.info("No records found for the selected period.")

    # ── TAB 2: MY PAYROLL ────────────────────────────────────────────────────
    with tab2:
        st.markdown("### 💰 My Payroll Summary")
        if not emp_id:
            st.warning("⚠️ Employee ID not linked. Contact HR.")
        else:
            col_p1, col_p2 = st.columns(2)
            p_month = col_p1.selectbox("Payroll Cycle", ['January','February','March','April','May','June','July','August','September','October','November','December'], index=datetime.now().month-1, key="emp_pay_month")
            p_year = col_p2.number_input("Year", 2024, 2030, datetime.now().year, key="emp_pay_year")
            start_d, end_d = get_payroll_dates(p_month, p_year)
            st.caption(f"📅 Cycle: **{start_d.strftime('%b %d, %Y')}** → **{end_d.strftime('%b %d, %Y')}**")

            hist = load_history_for_employee(emp_id)
            if not hist.empty:
                hist['date_obj'] = pd.to_datetime(hist['date'])
                cycle_data = hist[(hist['date_obj'].dt.date >= start_d) & (hist['date_obj'].dt.date <= end_d)]

                conn = sqlite3.connect(DB_FILE)
                sal_df = pd.read_sql(f"SELECT monthly_salary FROM employee_salary WHERE person_id='{emp_id}'", conn)
                conn.close()
                monthly_sal = sal_df.iloc[0]['monthly_salary'] if not sal_df.empty else 0

                if not cycle_data.empty:
                    absent_days = len(cycle_data[cycle_data['status'].isin(['Absent','LOP'])])
                    half_days = len(cycle_data[cycle_data['status'] == 'Half Day'])
                    half_leaves = len(cycle_data[cycle_data['status'].isin(['Half PL','Half SL','Half CL','Half CompOff'])])
                    late_count = int(cycle_data['is_late'].sum())
                    late_penalty = max(0, (late_count - 5) * 0.5)
                    total_deductions = absent_days + (half_days * 0.5) + (half_leaves * 0.5) + late_penalty
                    daily_wage = monthly_sal / 30.0
                    deducted_amt = total_deductions * daily_wage
                    final_salary = max(0, monthly_sal - deducted_amt)

                    with st.container(border=True):
                        st.markdown("#### 💼 Payroll Breakdown")
                        m1, m2, m3 = st.columns(3)
                        m1.metric("Base Salary", f"₹ {monthly_sal:,.0f}" if monthly_sal > 0 else "Not Set")
                        m2.metric("Deductions", f"₹ {deducted_amt:,.0f}", delta=f"-{total_deductions:.1f} days", delta_color="inverse")
                        m3.metric("Net Payable", f"₹ {final_salary:,.0f}")

                    with st.container(border=True):
                        st.markdown("#### 📊 Attendance Summary (This Cycle)")
                        d1, d2, d3, d4 = st.columns(4)
                        d1.metric("Absent / LOP", absent_days)
                        d2.metric("Half Days", half_days)
                        d3.metric("Late Arrivals", late_count, help="First 5 lates are free; after that 0.5 day per late")
                        d4.metric("Late Penalty Days", f"{late_penalty:.1f}")
                else:
                    st.info("No attendance data found for this payroll cycle.")
            else:
                st.info("No records found. Contact HR if you believe this is an error.")

    # ── TAB 3: MY LEAVES ─────────────────────────────────────────────────────
    with tab3:
        st.markdown("### 🍃 My Leave Balances")
        if not emp_id:
            st.warning("⚠️ Employee ID not linked. Contact HR.")
        else:
            try:
                balances = get_leave_balances()
                emp_bal = balances[balances['person_id'] == emp_id]
                if not emp_bal.empty:
                    row = emp_bal.iloc[0]
                    with st.container(border=True):
                        st.markdown("#### Available Leave Balances")
                        b1, b2, b3, b4 = st.columns(4)
                        b1.metric("🏖️ Paid Leave (PL)", f"{row['PL_Balance']:.1f} days")
                        b2.metric("🤒 Sick Leave (SL)", f"{row['SL_Balance']:.1f} days")
                        b3.metric("💼 Casual Leave (CL)", f"{row['CL_Balance']:.1f} days")
                        b4.metric("🔄 Comp Off", f"{row['CompOff_Balance']:.1f} days")
                else:
                    st.info("Leave balances not configured yet. Contact HR.")
            except Exception as e:
                st.error(f"Could not load leave balances: {e}")

    # ── TAB 4: SUPPORT TICKETS ───────────────────────────────────────────────
    with tab4:
        st.markdown("### 🎫 HR Support Tickets")

        if st.session_state.get('viewing_ticket'):
            ticket = get_ticket_by_id(st.session_state['viewing_ticket'])
            if ticket:
                if st.button("← Back to My Tickets"):
                    st.session_state['viewing_ticket'] = None
                    st.rerun()
                st.markdown(f"### 🎫 {ticket['ticket_number']}")
                c1, c2, c3 = st.columns(3)
                status_html = {'Open':'status-open','In Progress':'status-inprogress','Resolved':'status-resolved','Closed':'status-closed'}
                c1.markdown(f"**Status:** <span class='{status_html.get(ticket['status'],'status-open')}'>{ticket['status']}</span>", unsafe_allow_html=True)
                c2.markdown(f"**Category:** {ticket['category']}")
                c3.markdown(f"**Priority:** {ticket['priority']}")
                st.markdown(f"**Subject:** {ticket['subject']}")
                with st.container(border=True):
                    st.markdown("**Your Original Message:**")
                    st.markdown(f"<div class='reply-bubble-emp'><small style='color:#94a3b8;'>{ticket['created_at']}</small><br>{ticket['message']}</div>", unsafe_allow_html=True)
                replies = get_ticket_replies(ticket['id'])
                if not replies.empty:
                    st.markdown("#### 💬 Conversation Thread")
                    for _, r in replies.iterrows():
                        css_class = 'reply-bubble-hr' if r['sender_role'] == 'admin' else 'reply-bubble-emp'
                        icon = '🏢 HR' if r['sender_role'] == 'admin' else '👤 You'
                        st.markdown(f"<div class='{css_class}'><small style='color:#94a3b8;'>{icon} · {r['created_at']}</small><br>{r['message']}</div>", unsafe_allow_html=True)

                if ticket['status'] not in ['Resolved', 'Closed']:
                    st.markdown("#### ✍️ Send a Reply")
                    reply_text = st.text_area("Your message", placeholder="Type your reply here...", key="emp_reply_text", height=100)
                    if st.button("Send Reply 📤", type="primary"):
                        if reply_text.strip():
                            add_ticket_reply(ticket['id'], user['email'], user['full_name'], 'employee', reply_text.strip())
                            send_ticket_reply_to_hr(HR_EMAIL, ticket['ticket_number'], ticket['subject'], user['full_name'], reply_text.strip())
                            st.success("Reply sent!")
                            time_module.sleep(0.5)
                            st.rerun()
                        else:
                            st.warning("Please type a message before sending.")
        else:
            subtab1, subtab2 = st.tabs(["📋 My Tickets", "➕ Raise New Ticket"])
            with subtab1:
                status_filter = st.selectbox("Filter by Status", ['All','Open','In Progress','Resolved','Closed'], key="emp_ticket_filter")
                tickets_df = get_tickets(employee_email=user['email'], status_filter=status_filter)
                if tickets_df.empty:
                    st.info("You haven't raised any tickets yet. Use 'Raise New Ticket' to get help from HR.")
                else:
                    for _, t in tickets_df.iterrows():
                        with st.container(border=True):
                            col_a, col_b = st.columns([3, 1])
                            with col_a:
                                status_html = {'Open':'status-open','In Progress':'status-inprogress','Resolved':'status-resolved','Closed':'status-closed'}
                                st.markdown(f"**{t['ticket_number']}** — {t['subject']}")
                                st.markdown(f"<span class='{status_html.get(t['status'],'status-open')}'>{t['status']}</span> &nbsp; 📂 {t['category']} &nbsp; 🕐 {t['updated_at'][:16]}", unsafe_allow_html=True)
                            with col_b:
                                if st.button("View →", key=f"view_t_{t['id']}"):
                                    st.session_state['viewing_ticket'] = int(t['id'])
                                    st.rerun()

            with subtab2:
                st.markdown("#### 🆕 Raise a New HR Ticket")
                with st.container(border=True):
                    t_cat = st.selectbox("Category", ['Attendance Issue','Payroll Query','Leave Request','Policy Question','IT / Access Issue','Personal Query','Other'], key="new_t_cat")
                    t_priority = st.selectbox("Priority", ['Normal','High','Low'], key="new_t_priority")
                    t_subject = st.text_input("Subject", placeholder="Brief summary of your issue", key="new_t_subject")
                    t_message = st.text_area("Describe your issue in detail", placeholder="Please provide as much detail as possible so HR can help you quickly.", height=140, key="new_t_message")
                    st.markdown("<br>", unsafe_allow_html=True)
                    if st.button("🚀 Submit Ticket", type="primary", use_container_width=True):
                        if t_subject.strip() and t_message.strip():
                            with st.spinner("Submitting your ticket..."):
                                tid, tnum = create_ticket(
                                    user['email'], user['full_name'], user.get('employee_id',''),
                                    t_cat, t_subject.strip(), t_message.strip(), t_priority
                                )
                                send_ticket_raised_to_hr(HR_EMAIL, tnum, user['full_name'], user['email'], t_cat, t_subject.strip(), t_message.strip(), t_priority)
                                send_ticket_confirmation_to_employee(user['email'], user['full_name'], tnum, t_subject.strip(), t_cat)
                            st.success(f"✅ Ticket **{tnum}** submitted successfully! HR has been notified. You will receive a confirmation email shortly.")
                            time_module.sleep(2)
                            st.rerun()
                        else:
                            st.warning("Please fill in both Subject and Message fields.")

    # ── TAB 5: SETTINGS ──────────────────────────────────────────────────────
    with tab5:
        st.markdown("### ⚙️ Account Settings")
        with st.container(border=True):
            st.markdown("#### 🔒 Change Password")
            old_pass = st.text_input("Current Password", type="password", key="chg_old_pass")
            new_pass = st.text_input("New Password", type="password", placeholder="Min 8 chars, 1 uppercase, 1 number", key="chg_new_pass")
            conf_pass = st.text_input("Confirm New Password", type="password", key="chg_conf_pass")
            if st.button("Update Password", type="primary", key="chg_pass_btn"):
                if new_pass != conf_pass:
                    st.error("New passwords do not match.")
                elif old_pass and new_pass:
                    ok, msg = change_password(user['email'], old_pass, new_pass)
                    if ok: st.success(msg)
                    else: st.error(msg)
                else:
                    st.warning("Please fill all fields.")

# ═════════════════════════════════════════════════════════════════════════════
# ADMIN DASHBOARD
# ═════════════════════════════════════════════════════════════════════════════

def show_admin_dashboard(user):
    with st.sidebar:
        if os.path.exists("logo.jpeg"): st.image("logo.jpeg", width=180)
        st.markdown("<br>", unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown("### 📊 Database Health")
            min_d, max_d, total_recs = get_db_status()
            if total_recs > 0:
                st.success(f"**Live Range:**\n{min_d} ➝ {max_d}")
                st.info(f"**Total Logs:** {total_recs}")
            else:
                st.warning("⚠️ Database is Empty")
        st.markdown("<br>", unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown("### 📂 Upload Center")
            upload_date = st.date_input("Select Processing Date", datetime.now())
            raw_file = st.file_uploader("📥 Daily Raw File", type=['csv','xlsx'])
            ref_file = st.file_uploader("📥 Master Reference File", type=['csv','xlsx'])
            leave_file = st.file_uploader("📥 Approved Leaves", type=['csv','xlsx'])
        st.markdown("<br>", unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown("### ⚙️ Quick Settings")
            is_fun_day = st.checkbox("🎉 Fun Day (Early Logout)")
            override_time = None
            if is_fun_day:
                override_time = st.time_input("Global Logout Time", value=time(13, 0))
                st.warning(f"Cutoff adjusted: {override_time.strftime('%I:%M %p')}")
        st.markdown("---")
        st.markdown(f"**👤 {user['full_name']}**")
        st.caption(f"🔑 Admin · {user['email']}")
        if st.button("🚪 Sign Out", use_container_width=True):
            st.session_state['user'] = None
            st.session_state['admin_viewing_ticket'] = None
            st.rerun()

    global_emp_list = get_all_employees(ref_file if 'ref_file' in dir() else None)

    st.markdown("<div class='gradient-header'>Forehedge Admin Dashboard</div>", unsafe_allow_html=True)
    st.caption("Master HR & Payroll Analytics · Full Access")
    st.markdown("<br>", unsafe_allow_html=True)

    tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8, tab9, tab10 = st.tabs([
        "📝 Daily Processor", "✏️ Corrections", "🍃 Leaves",
        "💰 Payroll", "📉 Shrinkage", "👤 Employee Card",
        "⚙️ Manage Staff", "🗄️ Database Hub", "🎫 Support Tickets", "👥 User Management"
    ])

    # ── TAB 1: DAILY PROCESSOR ───────────────────────────────────────────────
    with tab1:
        st.markdown("### 📝 Daily Attendance Processor")
        if raw_file and ref_file:
            current_file_id = f"{raw_file.name}_{raw_file.size}"
            if st.session_state['last_raw_file'] != current_file_id or st.session_state['last_date'] != upload_date:
                st.session_state['processed_df'] = None
                st.session_state['last_raw_file'] = current_file_id
                st.session_state['last_date'] = upload_date
            st.info(f"📁 **File Queued:** `{raw_file.name}` &nbsp;|&nbsp; 📅 **Date:** `{upload_date.strftime('%b %d, %Y')}`")
            if st.session_state['processed_df'] is None:
                st.markdown("<br>", unsafe_allow_html=True)
                if st.button("⚙️ Process Attendance Data", type="primary", use_container_width=True):
                    with st.spinner("Analyzing punches, cross-referencing shifts..."):
                        time_module.sleep(0.7)
                        try:
                            df_raw = pd.read_csv(raw_file) if raw_file.name.endswith('.csv') else pd.read_excel(raw_file)
                            df_ref = pd.read_csv(ref_file) if ref_file.name.endswith('.csv') else pd.read_excel(ref_file)
                            df_leaves = pd.read_csv(leave_file) if leave_file else None
                            daily_df = process_attendance(df_raw, df_ref, df_leaves, upload_date, override_time)
                            st.session_state['processed_df'] = daily_df
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error parsing files: {e}")
            else:
                daily_df = st.session_state['processed_df']
                if not daily_df.empty:
                    st.success("✅ **Processing Complete!**")
                    lates = len(daily_df[daily_df['Remarks'].str.contains('Late', na=False)])
                    absentees = len(daily_df[daily_df['Attendance Status'].isin(['Absent','LOP'])])
                    col_m1, col_m2 = st.columns(2)
                    col_m1.metric("🚨 Late Arrivals", lates)
                    col_m2.metric("❌ Absentees", absentees)
                    st.markdown("#### 🖱️ Interactive Editor")
                    STATUS_OPTIONS = ['Present','Absent','Half Day','PL','SL','CL','CompOff','LOP','Week Off','Work From Home','HOLIDAY']
                    edited_df = st.data_editor(daily_df, column_config={
                        "Attendance Status": st.column_config.SelectboxColumn("Attendance Status", options=STATUS_OPTIONS, required=True),
                        "Remarks": st.column_config.TextColumn("Remarks")
                    }, disabled=["Date","Day","Person ID","Name","Department","Shift Start","Shift End","Actual In","Actual Out"],
                    use_container_width=True, height=450, hide_index=True)
                    col1, col2, col3 = st.columns([1,2,1])
                    with col1:
                        st.markdown("<br>", unsafe_allow_html=True)
                        if st.button("🔄 Re-Process", use_container_width=True):
                            st.session_state['processed_df'] = None; st.rerun()
                    with col2:
                        st.markdown("<br>", unsafe_allow_html=True)
                        if st.button("💾 Approve & Save to Ledger", type="primary", use_container_width=True):
                            with st.spinner("Verifying Leave Balances and syncing..."):
                                final_df, enforcement_msgs = enforce_leave_balances(edited_df)
                                count = save_to_db(final_df, upload_date)
                                time_module.sleep(1)
                            st.session_state['processed_df'] = None
                            st.balloons()
                            st.success(f"🎉 Saved {count} records to ledger.")
                            for msg in enforcement_msgs: st.warning(msg)
                            time_module.sleep(3); st.rerun()
                else:
                    st.error("No valid data processed.")
                    if st.button("Reset Processor"): st.session_state['processed_df'] = None; st.rerun()
        else:
            st.info("👈 Upload Daily Raw File and Master Reference File in the sidebar.")

    # ── TAB 2: CORRECTIONS ───────────────────────────────────────────────────
    with tab2:
        st.markdown("### ✏️ Corrections & Amnesty Console")
        try:
            history_df = load_history()
            if not history_df.empty:
                with st.expander("🔍 Single Employee Update", expanded=False):
                    c1, c2 = st.columns(2)
                    sel_emp_fix = c1.selectbox("Select Employee", history_df['name'].unique(), key="fix_single_emp")
                    emp_dates = history_df[history_df['name'] == sel_emp_fix].sort_values('date', ascending=False)
                    sel_date_fix = c2.selectbox("Select Date", emp_dates['date'].unique(), key="fix_single_date")
                    curr_row = emp_dates[emp_dates['date'] == sel_date_fix].iloc[0]
                    st.info(f"Current Status: **{curr_row['status']}** | Note: {curr_row['admin_note']}")
                    c3, c4 = st.columns(2)
                    STATUS_OPTIONS = ['Present','Absent','Half Day','PL','SL','CL','CompOff','LOP','Week Off','Work From Home']
                    default_idx = STATUS_OPTIONS.index(curr_row['status']) if curr_row['status'] in STATUS_OPTIONS else 1
                    new_status = c3.selectbox("New Status:", STATUS_OPTIONS, index=default_idx, key="fix_single_status")
                    new_note = c4.text_input("HR Note:", value=curr_row['admin_note'] if curr_row['admin_note'] else "", key="fix_single_note")
                    if st.button("Apply Update", key="fix_single_btn", type="primary"):
                        update_manual_record(curr_row['person_id'], curr_row['date'], new_status, new_note)
                        st.success("Record updated!"); time_module.sleep(0.5); st.rerun()
                st.divider()
                st.markdown("### ⚡ Bulk Amnesty Tool")
                bulk_dates = history_df['date'].unique()
                bulk_date = st.selectbox("1. Select Date", sorted(bulk_dates, reverse=True), key="bulk_date_select")
                day_records = history_df[history_df['date'] == bulk_date].copy()
                filter_opt = st.radio("2. Filter By:", ["Late Comers","Early Leavers","Absentees","Half Days"], horizontal=True, key="bulk_filter_radio")
                if filter_opt == "Late Comers": target_df = day_records[day_records['is_late'] == 1]
                elif filter_opt == "Early Leavers": target_df = day_records[day_records['is_early'] == 1]
                elif filter_opt == "Absentees": target_df = day_records[day_records['status'].isin(['Absent','LOP'])]
                else: target_df = day_records[day_records['status'] == 'Half Day']
                if not target_df.empty:
                    st.dataframe(target_df[['name','status','remarks']].style.map(premium_color_rows, subset=['status']), use_container_width=True, hide_index=True)
                    c_b1, c_b2 = st.columns(2)
                    bulk_new_status = c_b1.selectbox("3. Apply Status:", ['Present','Absent','Half Day','PL','SL','CL','Week Off'], key="bulk_new_status")
                    bulk_note = c_b2.text_input("4. Reason / Note:", key="bulk_note")
                    clear_pen = st.checkbox("Clear Late/Early flags for these employees", key="bulk_clear_pen")
                    if st.button("⚡ Apply Bulk Update", type="primary", use_container_width=True):
                        bulk_update_records(bulk_date, target_df['person_id'].tolist(), bulk_new_status, bulk_note, clear_pen)
                        st.success(f"Updated {len(target_df)} records."); time_module.sleep(0.5); st.rerun()
                else:
                    st.success("No incidents found for this filter.")
        except Exception as e: st.error(f"Error: {e}")

    # ── TAB 3: LEAVES ────────────────────────────────────────────────────────
    with tab3:
        st.markdown("### 🍃 Intelligent Leave Ledger")
        with st.container(border=True):
            col_act1, col_act2 = st.columns(2)
            with col_act1:
                st.markdown("#### 🗓️ Mass Monthly Credit")
                st.caption("Credit +1 PL, +0.5 SL, +0.5 CL to all staff.")
                credit_month = st.text_input("Cycle (YYYY-MM)", value=datetime.now().strftime("%Y-%m"), key="leave_credit_month")
                if st.button("Execute Mass Credit", key="leave_credit_btn", type="primary"):
                    if not global_emp_list.empty:
                        success, msg = credit_monthly_leaves(credit_month, global_emp_list['person_id'].unique())
                        if success: st.success(msg)
                        else: st.warning(msg)
                    else: st.warning("Upload Master Reference File first.")
            with col_act2:
                st.markdown("#### 🏁 Initialize Opening Balance")
                if not global_emp_list.empty:
                    sel_emp_open = st.selectbox("Employee", global_emp_list['name'].unique(), key="leave_open_emp_sel")
                    if sel_emp_open:
                        pid_open = global_emp_list[global_emp_list['name'] == sel_emp_open].iloc[0]['person_id']
                        c1, c2, c3, c4 = st.columns(4)
                        pl_in = c1.number_input("Open PL", value=0.0, step=0.5, key="leave_pl_in")
                        sl_in = c2.number_input("Open SL", value=0.0, step=0.5, key="leave_sl_in")
                        cl_in = c3.number_input("Open CL", value=0.0, step=0.5, key="leave_cl_in")
                        co_in = c4.number_input("Open CompOff", value=0.0, step=0.5, key="leave_co_in")
                        if st.button("Save Opening Balance", key="leave_save_open_btn", type="primary"):
                            set_opening_balance(pid_open, sel_emp_open, pl_in, sl_in, cl_in, co_in)
                            st.success(f"Balances initialized for {sel_emp_open}!"); time_module.sleep(0.5); st.rerun()
                else: st.info("Upload Master Reference File in sidebar.")
        st.divider()
        st.markdown("### 📊 Live Leave Sheet")
        try:
            balance_df = get_leave_balances()
            if not balance_df.empty:
                st.dataframe(balance_df[['name','PL_Balance','SL_Balance','CL_Balance','CompOff_Balance']], use_container_width=True,
                    column_config={"name":"Employee Name","PL_Balance":st.column_config.NumberColumn("PL",format="%.1f"),"SL_Balance":st.column_config.NumberColumn("SL",format="%.1f"),"CL_Balance":st.column_config.NumberColumn("CL",format="%.1f"),"CompOff_Balance":st.column_config.NumberColumn("CompOff",format="%.1f")},
                    hide_index=True, height=400)
            else: st.info("No balance data configured yet.")
        except Exception as e: st.error(f"Error: {e}")

    # ── TAB 4: PAYROLL ───────────────────────────────────────────────────────
    with tab4:
        st.markdown("### 💰 Payroll Operations Center")
        with st.expander("⚙️ Configure Salaries", expanded=False):
            if not global_emp_list.empty:
                c_sal1, c_sal2, c_sal3 = st.columns(3)
                sel_emp_sal = c_sal1.selectbox("Employee", global_emp_list['name'].unique(), key="sal_emp_sel")
                pid_sal = global_emp_list[global_emp_list['name'] == sel_emp_sal].iloc[0]['person_id']
                conn = sqlite3.connect(DB_FILE)
                curr_sal_df = pd.read_sql(f"SELECT monthly_salary FROM employee_salary WHERE person_id='{pid_sal}'", conn); conn.close()
                curr_sal = curr_sal_df.iloc[0]['monthly_salary'] if not curr_sal_df.empty else 0.0
                new_sal = c_sal2.number_input("Monthly Salary (₹)", value=float(curr_sal), step=500.0, key="sal_num_in")
                if c_sal3.button("Save Contract", key="sal_save_btn", type="primary", use_container_width=True):
                    set_salary(pid_sal, sel_emp_sal, new_sal); st.success(f"Salary locked for {sel_emp_sal}!"); time_module.sleep(0.5); st.rerun()
            else: st.info("Upload Master Reference File in the sidebar.")
        try:
            history_df = load_history()
            if not history_df.empty:
                st.divider()
                col_f1, col_f2, col_f3 = st.columns([1,1,2])
                sel_month = col_f1.selectbox("Payroll Cycle", ['January','February','March','April','May','June','July','August','September','October','November','December'], index=datetime.now().month-1, key="pay_month_sel")
                sel_year = col_f2.number_input("Year", 2024, 2030, datetime.now().year, key="pay_year_in")
                search_emp = col_f3.text_input("🔍 Search Employee", placeholder="Type a name...", key="pay_search")
                start_d, end_d = get_payroll_dates(sel_month, sel_year)
                st.caption(f"📅 Cycle: **{start_d.strftime('%b %d, %Y')}** → **{end_d.strftime('%b %d, %Y')}**")
                history_df['date_obj'] = pd.to_datetime(history_df['date'])
                filtered = history_df[(history_df['date_obj'].dt.date >= start_d) & (history_df['date_obj'].dt.date <= end_d)].copy()
                if not filtered.empty:
                    payroll_stats = filtered.groupby(['person_id','name']).agg(
                        Present=('status', lambda x: x.isin(['Present','Work From Home']).sum()),
                        WeekOff=('status', lambda x: x.isin(['Week Off','HOLIDAY','HL']).sum()),
                        PL_Full=('status', lambda x: (x=='PL').sum()),
                        SL_Full=('status', lambda x: (x=='SL').sum()),
                        CL_Full=('status', lambda x: (x=='CL').sum()),
                        CO_Full=('status', lambda x: x.isin(['CompOff','CO']).sum()),
                        Half_Leaves=('status', lambda x: x.isin(['Half PL','Half SL','Half CL','Half CompOff']).sum()),
                        Half_Days=('status', lambda x: (x=='Half Day').sum()),
                        Absent=('status', lambda x: x.isin(['Absent','LOP']).sum()),
                        Late_Count=('is_late','sum'), Early_Count=('is_early','sum')
                    ).reset_index()
                    conn = sqlite3.connect(DB_FILE)
                    salaries_df = pd.read_sql("SELECT person_id, monthly_salary FROM employee_salary", conn); conn.close()
                    payroll_stats = payroll_stats.merge(salaries_df, on='person_id', how='left').fillna(0)
                    payroll_stats['Daily_Wage'] = payroll_stats['monthly_salary'] / 30.0
                    payroll_stats['Late_Penalty_Days'] = payroll_stats['Late_Count'].apply(lambda x: (x-5)*0.5 if x > 5 else 0)
                    payroll_stats['Total_Deductions'] = (payroll_stats['Absent']*1.0) + (payroll_stats['Half_Days']*0.5) + (payroll_stats['Half_Leaves']*0.5) + payroll_stats['Late_Penalty_Days']
                    payroll_stats['Deducted_Amount'] = payroll_stats['Total_Deductions'] * payroll_stats['Daily_Wage']
                    payroll_stats['Final_Salary'] = (payroll_stats['monthly_salary'] - payroll_stats['Deducted_Amount']).apply(lambda x: max(0, x))
                    payroll_stats['Payable_Days'] = 30.0 - payroll_stats['Total_Deductions']
                    def gen_reason(row):
                        r = []
                        if row['Absent'] > 0: r.append(f"{int(row['Absent'])} Absent")
                        if row['Half_Days'] > 0: r.append(f"{int(row['Half_Days'])} Half Day")
                        if row['Half_Leaves'] > 0: r.append(f"{int(row['Half_Leaves'])} Half Leave")
                        if row['Late_Penalty_Days'] > 0: r.append(f"{row['Late_Penalty_Days']:.1f}d Late Pen.")
                        return ", ".join(r) if r else "Flawless Cycle ✅"
                    payroll_stats['Deduction_Breakdown'] = payroll_stats.apply(gen_reason, axis=1)
                    leave_cols = []
                    for lt, col in [('PL','PL_Full'),('SL','SL_Full'),('CL','CL_Full'),('CO','CO_Full')]:
                        payroll_stats[f'{lt}_text'] = payroll_stats[col].apply(lambda x: f"{int(x)} {lt}" if x > 0 else "")
                    payroll_stats['Leaves_Taken_Text'] = payroll_stats.apply(lambda r: ", ".join([v for v in [r['PL_text'],r['SL_text'],r['CL_text'],r['CO_text']] if v]) or "None", axis=1)
                    if search_emp: payroll_stats = payroll_stats[payroll_stats['name'].str.contains(search_emp, case=False, na=False)]
                    display_cols = ['name','Present','WeekOff','PL_Full','SL_Full','CL_Full','Absent','Late_Count','Total_Deductions','monthly_salary','Deducted_Amount','Final_Salary']
                    st.dataframe(payroll_stats[display_cols].rename(columns={'name':'Employee','monthly_salary':'Base Salary','Deducted_Amount':'Deductions','Final_Salary':'Net Pay','Late_Count':'Lates','Total_Deductions':'Deduct Days'}),
                        use_container_width=True, hide_index=True, height=400)
                    st.divider()
                    st.markdown("#### 📥 Export Master Report")
                    col_ex1, col_ex2 = st.columns(2)
                    if col_ex1.button("📊 Generate Full Excel Report", type="primary", use_container_width=True):
                        with st.spinner("Generating report..."):
                            excel_bytes = generate_master_excel(filtered, start_d, end_d, payroll_stats)
                        col_ex2.download_button("⬇️ Download Excel", data=excel_bytes, file_name=f"Forehedge_Payroll_{sel_month}_{sel_year}.xlsx", mime="application/vnd.ms-excel", use_container_width=True)
        except Exception as e: st.error(f"Error: {e}")

    # ── TAB 5: SHRINKAGE ─────────────────────────────────────────────────────
    with tab5:
        st.markdown("### 📉 Workforce Shrinkage Analytics")
        try:
            history_df = load_history()
            if not history_df.empty:
                col_s1, col_s2 = st.columns(2)
                sel_month_sh = col_s1.selectbox("Month", ['January','February','March','April','May','June','July','August','September','October','November','December'], index=datetime.now().month-1, key="sh_month")
                sel_year_sh = col_s2.number_input("Year", 2024, 2030, datetime.now().year, key="sh_year")
                start_sh, end_sh = get_payroll_dates(sel_month_sh, sel_year_sh)
                history_df['date_obj'] = pd.to_datetime(history_df['date'])
                sh_data = history_df[(history_df['date_obj'].dt.date >= start_sh) & (history_df['date_obj'].dt.date <= end_sh)]
                if not sh_data.empty:
                    total_emp = sh_data['person_id'].nunique()
                    total_days = sh_data['date'].nunique()
                    total_slots = total_emp * total_days
                    absent_count = len(sh_data[sh_data['status'].isin(['Absent','LOP'])])
                    late_count = int(sh_data['is_late'].sum())
                    half_count = len(sh_data[sh_data['status']=='Half Day'])
                    shrinkage = (absent_count / total_slots * 100) if total_slots > 0 else 0
                    c1, c2, c3, c4 = st.columns(4)
                    c1.metric("📊 Shrinkage %", f"{shrinkage:.1f}%")
                    c2.metric("🚫 Absences", absent_count)
                    c3.metric("⏰ Late Arrivals", late_count)
                    c4.metric("🔆 Half Days", half_count)
                    dept_stats = sh_data.groupby('department').agg(
                        Total=('person_id','count'),
                        Absent=('status', lambda x: x.isin(['Absent','LOP']).sum())
                    ).reset_index()
                    dept_stats['Shrinkage_%'] = (dept_stats['Absent'] / dept_stats['Total'] * 100).round(1)
                    bar_chart = alt.Chart(dept_stats).mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6).encode(
                        x=alt.X('department:N', title='Department', sort='-y'),
                        y=alt.Y('Shrinkage_%:Q', title='Shrinkage %'),
                        color=alt.Color('Shrinkage_%', scale=alt.Scale(scheme='reds'))
                    ).properties(height=350)
                    st.altair_chart(bar_chart, use_container_width=True)
        except: pass

    # ── TAB 6: EMPLOYEE CARD ─────────────────────────────────────────────────
    with tab6:
        st.markdown("### 👤 Deep-Dive Profile")
        try:
            history_df = load_history()
            if not history_df.empty:
                c_emp1, c_emp2, c_emp3 = st.columns([2,1,1])
                sel_emp = c_emp1.selectbox("Select Employee:", history_df['name'].unique(), key="card_emp_sel")
                sel_month_card = c_emp2.selectbox("Cycle", ['January','February','March','April','May','June','July','August','September','October','November','December'], index=datetime.now().month-1, key="card_month_sel")
                sel_year_card = c_emp3.number_input("Year", 2024, 2030, datetime.now().year, key="card_year_in")
                if sel_emp:
                    start_d, end_d = get_payroll_dates(sel_month_card, sel_year_card)
                    st.caption(f"📅 Cycle: **{start_d.strftime('%b %d, %Y')}** → **{end_d.strftime('%b %d, %Y')}**")
                    emp_data = history_df[history_df['name'] == sel_emp].copy()
                    emp_data['date_obj'] = pd.to_datetime(emp_data['date']).dt.date
                    data = emp_data[(emp_data['date_obj'] >= start_d) & (emp_data['date_obj'] <= end_d)].sort_values('date', ascending=False)
                    tot = len(data); lat = data['is_late'].sum(); ear = data['is_early'].sum()
                    full_days = len(data[data['status'].isin(['Present','Work From Home'])])
                    half_days = len(data[data['status']=='Half Day'])
                    absent_days = len(data[data['status'].isin(['Absent','LOP'])])
                    with st.container(border=True):
                        st.markdown("#### 🎯 Macro Trends")
                        c1,c2,c3,c4,c5,c6 = st.columns(6)
                        c1.metric("Logged",f"{tot}"); c2.metric("Perfect",f"{full_days}"); c3.metric("Half Days",f"{half_days}", delta_color="inverse")
                        c4.metric("Absent",f"{absent_days}", delta_color="inverse"); c5.metric("Late",f"{int(lat)}", delta_color="inverse"); c6.metric("Early Out",f"{int(ear)}", delta_color="inverse")
                    with st.container(border=True):
                        st.markdown("#### ⚖️ Leave Vault")
                        balances = get_leave_balances(); emp_balance = balances[balances['name'] == sel_emp]
                        if not emp_balance.empty:
                            pl_bal, sl_bal, cl_bal, co_bal = emp_balance.iloc[0]['PL_Balance'], emp_balance.iloc[0]['SL_Balance'], emp_balance.iloc[0]['CL_Balance'], emp_balance.iloc[0]['CompOff_Balance']
                        else: pl_bal = sl_bal = cl_bal = co_bal = 0.0
                        pl_t = len(data[data['status']=='PL']) + (len(data[data['status']=='Half PL'])*0.5)
                        sl_t = len(data[data['status']=='SL']) + (len(data[data['status']=='Half SL'])*0.5)
                        cl_t = len(data[data['status']=='CL']) + (len(data[data['status']=='Half CL'])*0.5)
                        co_t = len(data[data['status'].isin(['CompOff','CO'])]) + (len(data[data['status']=='Half CompOff'])*0.5)
                        bc1,bc2,bc3,bc4 = st.columns(4)
                        bc1.metric("PL",f"{pl_bal} Avail",delta=f"{pl_t} Used",delta_color="off"); bc2.metric("SL",f"{sl_bal} Avail",delta=f"{sl_t} Used",delta_color="off")
                        bc3.metric("CL",f"{cl_bal} Avail",delta=f"{cl_t} Used",delta_color="off"); bc4.metric("CompOff",f"{co_bal} Avail",delta=f"{co_t} Used",delta_color="off")
                    st.markdown("#### 🗃️ Granular Timeline")
                    avail_cols = [c for c in ['date','Day','status','actual_in_display','actual_out_display','admin_note'] if c in data.columns]
                    st.dataframe(data[avail_cols].style.map(premium_color_rows, subset=['status']), use_container_width=True, hide_index=True, height=350)
        except Exception as e: st.error(f"Render Fault: {e}")

    # ── TAB 7: MANAGE STAFF ──────────────────────────────────────────────────
    with tab7:
        st.markdown("### ⚙️ Employee Roster Management")
        col_mng1, col_mng2 = st.columns(2)
        with col_mng1:
            with st.container(border=True):
                st.markdown("#### 🗑️ Offboard Employee")
                if not global_emp_list.empty:
                    emp_to_remove = st.selectbox("Select Employee to Remove", global_emp_list['name'].unique(), key="remove_emp_sel")
                    if st.button("🚨 Confirm Removal", type="primary", use_container_width=True):
                        pid_to_remove = global_emp_list[global_emp_list['name'] == emp_to_remove].iloc[0]['person_id']
                        conn = sqlite3.connect(DB_FILE); c = conn.cursor()
                        c.execute("INSERT OR REPLACE INTO inactive_employees (person_id, name) VALUES (?, ?)", (pid_to_remove, emp_to_remove))
                        conn.commit(); conn.close()
                        st.success(f"Offboarded {emp_to_remove}."); time_module.sleep(1); st.rerun()
                else: st.info("Upload Master Reference File to see employees.")
        with col_mng2:
            with st.container(border=True):
                st.markdown("#### ♻️ Restore Employee")
                conn = sqlite3.connect(DB_FILE)
                try: inactive_df = pd.read_sql("SELECT * FROM inactive_employees", conn)
                except: inactive_df = pd.DataFrame()
                conn.close()
                if not inactive_df.empty:
                    emp_to_restore = st.selectbox("Select to Restore", inactive_df['name'].unique(), key="restore_emp_sel")
                    if st.button("✅ Restore Employee", type="secondary", use_container_width=True):
                        pid_to_restore = inactive_df[inactive_df['name'] == emp_to_restore].iloc[0]['person_id']
                        conn = sqlite3.connect(DB_FILE); c = conn.cursor()
                        c.execute("DELETE FROM inactive_employees WHERE person_id = ?", (pid_to_restore,))
                        conn.commit(); conn.close()
                        st.success(f"Restored {emp_to_restore}."); time_module.sleep(1); st.rerun()
                else: st.info("No offboarded employees.")

    # ── TAB 8: DATABASE HUB ──────────────────────────────────────────────────
    with tab8:
        st.markdown("### 🗄️ Database Management Hub")
        col_db1, col_db2 = st.columns([1.5,1])
        with col_db1:
            with st.container(border=True):
                st.markdown("#### 📅 Stored Attendance Days")
                date_summary_df = get_date_summaries()
                if not date_summary_df.empty: st.dataframe(date_summary_df, use_container_width=True, hide_index=True, height=450)
                else: st.info("No attendance data stored yet.")
        with col_db2:
            with st.container(border=True):
                st.markdown("#### 🗑️ Purge Cycle Data")
                st.warning("⚠️ Permanent deletion. Cannot be undone.")
                del_month = st.selectbox("Target Cycle", ['January','February','March','April','May','June','July','August','September','October','November','December'], index=datetime.now().month-1, key="del_month_sel")
                del_year = st.number_input("Year", 2024, 2030, datetime.now().year, key="del_year_in")
                start_del, end_del = get_payroll_dates(del_month, del_year)
                st.info(f"**Range:** `{start_del.strftime('%b %d')}` → `{end_del.strftime('%b %d, %Y')}`")
                if st.button("🚨 Permanently Delete", type="primary", use_container_width=True):
                    with st.spinner("Purging..."):
                        deleted_recs = purge_cycle_data(start_del, end_del); time_module.sleep(1)
                    if deleted_recs > 0: st.success(f"Purged {deleted_recs} records.")
                    else: st.error("No records found in that range.")
                    time_module.sleep(2); st.rerun()

    # ── TAB 9: SUPPORT TICKETS ───────────────────────────────────────────────
    with tab9:
        st.markdown("### 🎫 HR Support Ticket Management")

        if st.session_state.get('admin_viewing_ticket'):
            ticket = get_ticket_by_id(st.session_state['admin_viewing_ticket'])
            if ticket:
                if st.button("← Back to All Tickets"):
                    st.session_state['admin_viewing_ticket'] = None; st.rerun()

                col_h1, col_h2 = st.columns([2,1])
                with col_h1:
                    st.markdown(f"### {ticket['ticket_number']}")
                    st.markdown(f"**Subject:** {ticket['subject']}")
                    st.markdown(f"**From:** {ticket['employee_name']} ({ticket['employee_email']})")
                    st.markdown(f"**Category:** {ticket['category']} &nbsp;|&nbsp; **Priority:** {ticket['priority']}")
                with col_h2:
                    new_st = st.selectbox("Update Status", ['Open','In Progress','Resolved','Closed'],
                        index=['Open','In Progress','Resolved','Closed'].index(ticket['status']), key="admin_ticket_status")
                    if st.button("Update Status", type="secondary", use_container_width=True):
                        update_ticket_status(ticket['id'], new_st)
                        send_ticket_status_update(ticket['employee_email'], ticket['employee_name'], ticket['ticket_number'], ticket['subject'], new_st)
                        st.success(f"Status updated to {new_st}"); time_module.sleep(0.5); st.rerun()

                st.divider()
                with st.container(border=True):
                    st.markdown("**Original Query:**")
                    st.markdown(f"<div class='reply-bubble-emp'><small style='color:#94a3b8;'>👤 {ticket['employee_name']} · {ticket['created_at']}</small><br>{ticket['message']}</div>", unsafe_allow_html=True)

                replies = get_ticket_replies(ticket['id'])
                if not replies.empty:
                    st.markdown("#### 💬 Conversation")
                    for _, r in replies.iterrows():
                        css_class = 'reply-bubble-hr' if r['sender_role'] == 'admin' else 'reply-bubble-emp'
                        icon = f"🏢 {r['sender_name']} (HR)" if r['sender_role'] == 'admin' else f"👤 {r['sender_name']}"
                        st.markdown(f"<div class='{css_class}'><small style='color:#94a3b8;'>{icon} · {r['created_at']}</small><br>{r['message']}</div>", unsafe_allow_html=True)

                st.markdown("#### ✍️ Reply to Employee")
                admin_reply = st.text_area("Your reply", placeholder="Type your response here...", height=120, key="admin_reply_text")
                if st.button("Send Reply 📤", type="primary"):
                    if admin_reply.strip():
                        add_ticket_reply(ticket['id'], user['email'], user['full_name'], 'admin', admin_reply.strip())
                        update_ticket_status(ticket['id'], 'In Progress')
                        send_ticket_reply_to_employee(ticket['employee_email'], ticket['employee_name'], ticket['ticket_number'], ticket['subject'], admin_reply.strip(), user['full_name'])
                        st.success("Reply sent to employee! Email notification dispatched."); time_module.sleep(0.5); st.rerun()
                    else:
                        st.warning("Please type a reply before sending.")
        else:
            col_tf1, col_tf2 = st.columns([2, 1])
            status_filter = col_tf1.selectbox("Filter by Status", ['All','Open','In Progress','Resolved','Closed'], key="admin_ticket_filter")
            with col_tf2:
                stats = get_ticket_stats()
                if not stats.empty:
                    open_count = stats[stats['status']=='Open']['count'].sum() if 'Open' in stats['status'].values else 0
                    st.metric("🔴 Open Tickets", int(open_count))

            all_tickets = get_tickets(status_filter=status_filter)
            if all_tickets.empty:
                st.info("No tickets found." if status_filter != 'All' else "No tickets have been raised yet.")
            else:
                for _, t in all_tickets.iterrows():
                    with st.container(border=True):
                        col_a, col_b, col_c = st.columns([3, 1.5, 0.8])
                        with col_a:
                            status_html = {'Open':'status-open','In Progress':'status-inprogress','Resolved':'status-resolved','Closed':'status-closed'}
                            priority_icon = {'High':'🔴','Normal':'🟡','Low':'🟢'}.get(t['priority'],'🟡')
                            st.markdown(f"**{t['ticket_number']}** {priority_icon} — {t['subject']}")
                            st.markdown(f"<span class='{status_html.get(t['status'],'status-open')}'>{t['status']}</span> &nbsp; 👤 {t['employee_name']} &nbsp; 📂 {t['category']}", unsafe_allow_html=True)
                        with col_b:
                            st.caption(f"🕐 {t['updated_at'][:16]}")
                        with col_c:
                            if st.button("Open →", key=f"admin_view_t_{t['id']}"):
                                st.session_state['admin_viewing_ticket'] = int(t['id']); st.rerun()

    # ── TAB 10: USER MANAGEMENT ──────────────────────────────────────────────
    with tab10:
        st.markdown("### 👥 User & Access Management")
        all_users = get_all_users()
        if not all_users.empty:
            pending = all_users[all_users['is_approved'] == 0]
            if not pending.empty:
                st.markdown("#### ⏳ Pending Approvals")
                st.caption(f"{len(pending)} account(s) waiting for approval.")
                for _, u in pending.iterrows():
                    with st.container(border=True):
                        col_u1, col_u2, col_u3 = st.columns([3, 1, 1])
                        col_u1.markdown(f"**{u['full_name']}** · {u['email']}")
                        col_u1.caption(f"EmpID: {u['employee_id'] or 'Not provided'} · Registered: {u['created_at'][:10] if u['created_at'] else '-'}")
                        if col_u2.button("✅ Approve", key=f"approve_{u['id']}", type="primary", use_container_width=True):
                            approve_user(u['id'])
                            send_account_approved(u['email'], u['full_name'])
                            st.success(f"Approved {u['full_name']}! Confirmation email sent."); time_module.sleep(0.5); st.rerun()
                        if col_u3.button("❌ Reject", key=f"reject_{u['id']}", use_container_width=True):
                            reject_user(u['id']); st.warning(f"Rejected {u['full_name']}."); time_module.sleep(0.5); st.rerun()
                st.divider()

            st.markdown("#### 👤 All Active Users")
            active = all_users[all_users['is_approved'] == 1]
            if not active.empty:
                st.dataframe(active[['full_name','email','employee_id','role','last_login']].rename(columns={'full_name':'Name','email':'Email','employee_id':'Emp ID','role':'Role','last_login':'Last Login'}),
                    use_container_width=True, hide_index=True)
                st.markdown("#### 🔑 Promote to Admin")
                emp_users = active[active['role'] == 'employee']
                if not emp_users.empty:
                    sel_promote = st.selectbox("Select Employee to Grant Admin Access", emp_users['full_name'].unique(), key="promote_sel")
                    if st.button("Promote to Admin", type="secondary"):
                        uid = emp_users[emp_users['full_name'] == sel_promote].iloc[0]['id']
                        promote_to_admin(uid); st.success(f"{sel_promote} is now an admin."); time_module.sleep(0.5); st.rerun()

# ═════════════════════════════════════════════════════════════════════════════
# MAIN ROUTER
# ═════════════════════════════════════════════════════════════════════════════

if st.session_state['user'] is None:
    if st.session_state['auth_page'] == 'register':
        show_register_page()
    else:
        show_login_page()
else:
    user = st.session_state['user']
    if user['role'] == 'admin':
        show_admin_dashboard(user)
    else:
        show_employee_dashboard(user)
