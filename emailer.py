import smtplib
import os
import streamlit as st
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

def get_gmail_credentials():
    try:
        user = st.secrets.get("GMAIL_USER", "") or os.environ.get("GMAIL_USER", "")
        password = st.secrets.get("GMAIL_APP_PASSWORD", "") or os.environ.get("GMAIL_APP_PASSWORD", "")
        return user, password
    except Exception:
        return "", ""

def send_email(to_email, subject, html_body):
    """Send email via Gmail SMTP. Returns (success, message)."""
    try:
        gmail_user, gmail_password = get_gmail_credentials()
        if not gmail_user or not gmail_password:
            return False, "Gmail credentials not configured (missing GMAIL_USER or GMAIL_APP_PASSWORD)"

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"Forehedge HR <{gmail_user}>"
        msg["To"] = to_email

        msg.attach(MIMEText(html_body, "html"))

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(gmail_user, gmail_password)
            server.sendmail(gmail_user, to_email, msg.as_string())

        return True, "Email sent successfully"
    except smtplib.SMTPAuthenticationError:
        return False, "Gmail authentication failed. Check your App Password."
    except smtplib.SMTPException as e:
        return False, f"SMTP error: {str(e)}"
    except Exception as e:
        return False, f"Email error: {str(e)}"

# ── Email Templates ───────────────────────────────────────────────────────────

def email_base(content: str) -> str:
    return f"""
    <div style="font-family: 'Segoe UI', Arial, sans-serif; max-width: 600px; margin: 0 auto; background: #f8fafc; border-radius: 12px; overflow: hidden; border: 1px solid #e2e8f0;">
      <div style="background: linear-gradient(135deg, #10b981, #059669); padding: 28px 32px; text-align: center;">
        <h1 style="color: white; margin: 0; font-size: 22px; letter-spacing: 0.5px;">🏢 Forehedge Marketing</h1>
        <p style="color: rgba(255,255,255,0.85); margin: 6px 0 0; font-size: 13px;">HR Management System</p>
      </div>
      <div style="padding: 32px; background: white;">
        {content}
      </div>
      <div style="padding: 16px 32px; background: #f1f5f9; text-align: center; font-size: 12px; color: #94a3b8;">
        This is an automated message from Forehedge HR System. Please do not reply directly to this email.
      </div>
    </div>
    """

def send_registration_pending(employee_email, full_name):
    content = f"""
    <h2 style="color: #1e293b; margin-top: 0;">Registration Received ✅</h2>
    <p style="color: #475569;">Hi <strong>{full_name}</strong>,</p>
    <p style="color: #475569;">Your registration request has been submitted successfully. HR will review and approve your account shortly.</p>
    <div style="background: #f0fdf4; border-left: 4px solid #10b981; padding: 16px; border-radius: 6px; margin: 20px 0;">
      <p style="margin: 0; color: #065f46;"><strong>Email:</strong> {employee_email}</p>
      <p style="margin: 8px 0 0; color: #065f46;">You will receive another email once your account is approved.</p>
    </div>
    """
    return send_email(employee_email, "Registration Received – Forehedge HR", email_base(content))

def send_account_approved(employee_email, full_name):
    content = f"""
    <h2 style="color: #1e293b; margin-top: 0;">Account Approved 🎉</h2>
    <p style="color: #475569;">Hi <strong>{full_name}</strong>,</p>
    <p style="color: #475569;">Your account has been approved by HR. You can now log in to the Forehedge HR dashboard.</p>
    <div style="background: #f0fdf4; border-left: 4px solid #10b981; padding: 16px; border-radius: 6px; margin: 20px 0;">
      <p style="margin: 0; color: #065f46;">✅ Access your attendance records</p>
      <p style="margin: 6px 0 0; color: #065f46;">✅ View your payroll information</p>
      <p style="margin: 6px 0 0; color: #065f46;">✅ Raise HR queries & support tickets</p>
    </div>
    """
    return send_email(employee_email, "Account Approved – Forehedge HR", email_base(content))

def send_ticket_raised_to_hr(hr_email, ticket_number, employee_name, employee_email, category, subject, message, priority):
    content = f"""
    <h2 style="color: #1e293b; margin-top: 0;">New Support Ticket 🎫</h2>
    <p style="color: #475569;">A new ticket has been raised by an employee.</p>
    <table style="width: 100%; border-collapse: collapse; margin: 20px 0;">
      <tr style="background: #f8fafc;"><td style="padding: 10px 14px; font-weight: 600; color: #374151; width: 140px;">Ticket #</td><td style="padding: 10px 14px; color: #1e293b; font-weight: 700; font-family: monospace;">{ticket_number}</td></tr>
      <tr><td style="padding: 10px 14px; font-weight: 600; color: #374151;">Employee</td><td style="padding: 10px 14px; color: #475569;">{employee_name} ({employee_email})</td></tr>
      <tr style="background: #f8fafc;"><td style="padding: 10px 14px; font-weight: 600; color: #374151;">Category</td><td style="padding: 10px 14px; color: #475569;">{category}</td></tr>
      <tr><td style="padding: 10px 14px; font-weight: 600; color: #374151;">Priority</td><td style="padding: 10px 14px; color: {'#dc2626' if priority == 'High' else '#d97706' if priority == 'Normal' else '#6b7280'}; font-weight: 700;">{priority}</td></tr>
      <tr style="background: #f8fafc;"><td style="padding: 10px 14px; font-weight: 600; color: #374151;">Subject</td><td style="padding: 10px 14px; color: #475569;">{subject}</td></tr>
    </table>
    <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 16px; margin: 16px 0;">
      <p style="margin: 0 0 8px; font-weight: 600; color: #374151;">Message:</p>
      <p style="margin: 0; color: #475569; line-height: 1.6;">{message}</p>
    </div>
    <p style="color: #94a3b8; font-size: 13px;">Please log in to the HR dashboard to respond to this ticket.</p>
    """
    return send_email(hr_email, f"[{priority}] New Ticket {ticket_number} – {subject}", email_base(content))

def send_ticket_confirmation_to_employee(employee_email, employee_name, ticket_number, subject, category):
    content = f"""
    <h2 style="color: #1e293b; margin-top: 0;">Ticket Raised Successfully 🎫</h2>
    <p style="color: #475569;">Hi <strong>{employee_name}</strong>,</p>
    <p style="color: #475569;">Your support ticket has been submitted. HR will respond shortly.</p>
    <div style="background: #eff6ff; border-left: 4px solid #3b82f6; padding: 20px; border-radius: 6px; margin: 20px 0;">
      <p style="margin: 0; color: #1e40af; font-size: 18px; font-weight: 700; font-family: monospace;">{ticket_number}</p>
      <p style="margin: 8px 0 0; color: #1d4ed8;"><strong>Subject:</strong> {subject}</p>
      <p style="margin: 4px 0 0; color: #1d4ed8;"><strong>Category:</strong> {category}</p>
    </div>
    <p style="color: #475569;">You can track the status of your ticket and view replies by logging into the HR portal.</p>
    """
    return send_email(employee_email, f"Ticket Raised: {ticket_number} – {subject}", email_base(content))

def send_ticket_reply_to_employee(employee_email, employee_name, ticket_number, subject, reply_message, replier_name):
    content = f"""
    <h2 style="color: #1e293b; margin-top: 0;">HR has replied to your ticket 💬</h2>
    <p style="color: #475569;">Hi <strong>{employee_name}</strong>,</p>
    <p style="color: #475569;">Your ticket <strong style="font-family: monospace;">{ticket_number}</strong> — <em>{subject}</em> — has received a response from HR.</p>
    <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 20px; margin: 20px 0;">
      <p style="margin: 0 0 6px; font-size: 13px; color: #94a3b8;">Reply from <strong>{replier_name}</strong>:</p>
      <p style="margin: 0; color: #1e293b; line-height: 1.7; font-size: 15px;">{reply_message}</p>
    </div>
    <p style="color: #475569;">Log in to the HR portal to reply or view the full conversation thread.</p>
    """
    return send_email(employee_email, f"Re: [{ticket_number}] {subject}", email_base(content))

def send_ticket_reply_to_hr(hr_email, ticket_number, subject, employee_name, reply_message):
    content = f"""
    <h2 style="color: #1e293b; margin-top: 0;">Employee replied to ticket 💬</h2>
    <p style="color: #475569;"><strong>{employee_name}</strong> has replied to ticket <strong style="font-family: monospace;">{ticket_number}</strong>.</p>
    <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 20px; margin: 20px 0;">
      <p style="margin: 0 0 6px; font-size: 13px; color: #94a3b8;">Subject: <strong>{subject}</strong></p>
      <p style="margin: 0; color: #1e293b; line-height: 1.7;">{reply_message}</p>
    </div>
    <p style="color: #94a3b8; font-size: 13px;">Log in to the HR dashboard to respond.</p>
    """
    return send_email(hr_email, f"Re: [{ticket_number}] {subject} — Employee Reply", email_base(content))

def send_ticket_status_update(employee_email, employee_name, ticket_number, subject, new_status):
    status_colors = {'Resolved': '#10b981', 'Closed': '#6b7280', 'In Progress': '#f59e0b', 'Open': '#3b82f6'}
    color = status_colors.get(new_status, '#6b7280')
    content = f"""
    <h2 style="color: #1e293b; margin-top: 0;">Ticket Status Updated</h2>
    <p style="color: #475569;">Hi <strong>{employee_name}</strong>,</p>
    <p style="color: #475569;">The status of your ticket has been updated by HR.</p>
    <table style="width: 100%; border-collapse: collapse; margin: 20px 0;">
      <tr style="background: #f8fafc;"><td style="padding: 10px 14px; font-weight: 600; color: #374151;">Ticket #</td><td style="padding: 10px 14px; font-family: monospace; font-weight: 700;">{ticket_number}</td></tr>
      <tr><td style="padding: 10px 14px; font-weight: 600; color: #374151;">Subject</td><td style="padding: 10px 14px; color: #475569;">{subject}</td></tr>
      <tr style="background: #f8fafc;"><td style="padding: 10px 14px; font-weight: 600; color: #374151;">New Status</td><td style="padding: 10px 14px; font-weight: 700; color: {color};">{new_status}</td></tr>
    </table>
    """
    return send_email(employee_email, f"Ticket {ticket_number} Status: {new_status}", email_base(content))
