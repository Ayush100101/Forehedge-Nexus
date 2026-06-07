# 🏢 Forehedge HR Portal — Deployment Guide

## What's New in This Version

| Feature | Details |
|---|---|
| 🔐 Employee Login | Register with @forehedge.org email, HR approves account |
| 👤 Employee Dashboard | View own attendance, payroll, leaves only |
| 🏢 Admin Dashboard | Full master view — all employees, all data |
| 🎫 Support Tickets | Employee raises ticket → HR notified via email → HR replies via dashboard → Employee gets email + sees in app |
| 📧 Email Notifications | SendGrid integration for all key events |
| 👥 User Management | HR can approve/reject registrations, promote admins |

---

## File Structure

```
forehedge_final/
├── app.py                  ← Main application
├── auth.py                 ← Authentication + ticket logic
├── emailer.py              ← SendGrid email templates
├── requirements.txt        ← Python dependencies
├── logo.jpeg               ← Company logo
├── attendance_history.db   ← SQLite database (auto-created)
├── .gitignore
└── .streamlit/
    └── secrets.toml        ← API keys (DO NOT commit to GitHub)
```

---

## Step-by-Step Deployment on Streamlit Cloud

### Step 1: Set Up SendGrid (Free)
1. Go to https://sendgrid.com and create a free account
2. Go to **Settings → API Keys → Create API Key**
3. Choose "Full Access" and copy the key (starts with `SG.`)
4. Go to **Settings → Sender Authentication** and verify `hr@forehedge.org` as a sender

### Step 2: Push to GitHub
1. Create a **private** GitHub repository (e.g., `forehedge-hr-portal`)
2. Upload all files from this folder EXCEPT `.streamlit/secrets.toml` and `.db` files
   - The `.gitignore` already excludes these for you
3. Make sure these files are in the root of the repo:
   - `app.py`
   - `auth.py`
   - `emailer.py`
   - `requirements.txt`
   - `logo.jpeg`

### Step 3: Deploy on Streamlit Cloud
1. Go to https://share.streamlit.io
2. Sign in with your GitHub account
3. Click **"New app"**
4. Select your repository, branch (`main`), and set **Main file path** to `app.py`
5. Click **"Deploy"**

### Step 4: Add Secrets (API Keys)
1. After deploying, go to your app on Streamlit Cloud
2. Click **⚙️ Settings → Secrets**
3. Paste the following (replace with your actual values):

```toml
SENDGRID_API_KEY = "SG.your_actual_key_here"
FROM_EMAIL = "hr@forehedge.org"
```

4. Click **Save** — the app will restart automatically

---

## Default Admin Login

| Field | Value |
|---|---|
| Email | `hr@forehedge.org` |
| Password | `Admin@123` |

> ⚠️ **Change this password immediately after first login** via Settings tab.

---

## How It Works

### For Employees:
1. Visit the app URL
2. Click "Register" → fill name, `@forehedge.org` email, Employee ID, password
3. Wait for HR approval (email confirmation sent)
4. Once approved, log in to see personal attendance, payroll, leaves
5. Raise tickets under "Support Tickets" tab

### For HR Admin:
1. Log in with `hr@forehedge.org`
2. Go to **User Management** tab to approve pending registrations
3. Use all 10 tabs for full HR operations
4. Respond to tickets via **Support Tickets** tab — employee gets email automatically

### Ticket Flow:
```
Employee raises ticket
        ↓
Email sent to hr@forehedge.org
        ↓
HR opens ticket in dashboard → replies
        ↓
Email sent to employee + visible in their dashboard
        ↓
Employee replies → HR gets email notification
        ↓
HR marks Resolved → Employee gets status email
```

---

## Important Notes

- **Database**: SQLite is used. On Streamlit Cloud free tier, data persists between sessions but resets if the app goes to sleep for extended periods. For production with permanent data, consider upgrading or using an external DB like Supabase (free).
- **Email without SendGrid**: The app works fully without SendGrid — emails just won't be sent. You can set up SendGrid later.
- **Employee IDs**: When an employee registers, they enter their Employee ID. HR should ensure this matches the ID in the attendance system for their attendance/payroll data to appear correctly.

---

## Password Rules
- Minimum 8 characters
- At least 1 uppercase letter
- At least 1 number
