from __future__ import annotations

from datetime import date, datetime
from email.message import EmailMessage
import smtplib

import pandas as pd
import streamlit as st

from database import create_product, delete_product, get_product, init_db, list_products, update_product


def parse_iso_date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def compute_status(expiry: date, today: date) -> tuple[str, str, int]:
    days_left = (expiry - today).days
    if days_left < 0:
        return "Ληγμένο", "#f8d7da", days_left
    if days_left <= 7:
        return "Λήγει ≤7 ημέρες", "#fff3cd", days_left
    if days_left <= 30:
        return "Λήγει ≤30 ημέρες", "#d1ecf1", days_left
    return "OK", "#d4edda", days_left


def rows_to_dataframe(rows: list) -> pd.DataFrame:
    today = date.today()
    records: list[dict] = []
    for row in rows:
        expiry = parse_iso_date(row["expiry_date"])
        status, _, days_left = compute_status(expiry, today)
        records.append(
            {
                "ID": row["id"],
                "Όνομα": row["name"],
                "Κατηγορία": row["category"],
                "Ποσότητα": row["quantity"],
                "Ημ/νία Λήξης": row["expiry_date"],
                "Μέρες έως λήξη": days_left,
                "Κατάσταση": status,
                "Σημειώσεις": row["notes"],
            }
        )
    return pd.DataFrame.from_records(records)


def style_by_status(dataframe: pd.DataFrame) -> pd.io.formats.style.Styler:
    status_to_color = {
        "Ληγμένο": "#f8d7da",
        "Λήγει ≤7 ημέρες": "#fff3cd",
        "Λήγει ≤30 ημέρες": "#d1ecf1",
        "OK": "#d4edda",
    }

    def row_style(row: pd.Series) -> list[str]:
        color = status_to_color.get(str(row["Κατάσταση"]), "white")
        return [f"background-color: {color}"] * len(row)

    return dataframe.style.apply(row_style, axis=1)


def build_email_report(expired_df: pd.DataFrame, d7_df: pd.DataFrame, d30_df: pd.DataFrame) -> str:
    lines: list[str] = [
        "Αναφορά λήξεων προϊόντων",
        "",
        f"Ληγμένα: {len(expired_df)}",
        f"Λήγουν σε 7 ημέρες: {len(d7_df)}",
        f"Λήγουν σε 30 ημέρες: {len(d30_df)}",
        "",
    ]

    for title, df in (
        ("Ληγμένα", expired_df),
        ("Λήγουν σε 7 ημέρες", d7_df),
        ("Λήγουν σε 30 ημέρες", d30_df),
    ):
        lines.append(f"{title}:")
        if df.empty:
            lines.append("- Καμία εγγραφή")
        else:
            for _, row in df.iterrows():
                lines.append(
                    f"- {row['Όνομα']} | {row['Κατηγορία']} | qty={row['Ποσότητα']} | λήξη={row['Ημ/νία Λήξης']}"
                )
        lines.append("")

    return "\n".join(lines)


def send_email_notification(
    *,
    smtp_host: str,
    smtp_port: int,
    smtp_username: str,
    smtp_password: str,
    from_email: str,
    to_email: str,
    body: str,
) -> None:
    message = EmailMessage()
    message["Subject"] = "Αναφορά λήξεων προϊόντων"
    message["From"] = from_email
    message["To"] = to_email
    message.set_content(body)

    with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as smtp:
        smtp.starttls()
        smtp.login(smtp_username, smtp_password)
        smtp.send_message(message)


def reset_edit_state() -> None:
    st.session_state["editing_product_id"] = None


def render_logo() -> None:
    st.markdown(
        """
<div role="img" aria-label="StockFresh: προϊόντα και ημερομηνίες λήξης" style="display:flex;align-items:center;gap:14px;max-width:100%;">
<svg aria-hidden="true" width="72" height="72" viewBox="0 0 80 80" xmlns="http://www.w3.org/2000/svg" style="flex:none;">
<rect width="80" height="80" rx="24" fill="#087f5b"/>
<path d="M13 27 35 16 57 27 35 38 13 27Z" fill="#d8f8e5"/>
<path d="M13 30v18l20 10V40L13 30Z" fill="#86dfaf"/>
<path d="M57 30v18L37 58V40l20-10Z" fill="#b7f1cf"/>
<path d="m24 21.5 22 11" fill="none" stroke="#087f5b" stroke-width="2.5" stroke-linecap="round"/>
<rect x="43" y="40" width="29" height="30" rx="7" fill="#fff" stroke="#087f5b" stroke-width="2"/>
<path d="M44 49h27" stroke="#bce9d0" stroke-width="2"/>
<path d="M51 37v6m13-6v6" stroke="#fff" stroke-width="3" stroke-linecap="round"/>
<circle cx="57.5" cy="58.5" r="6.5" fill="none" stroke="#087f5b" stroke-width="2"/>
<path d="M57.5 54.5v4l3 2" fill="none" stroke="#087f5b" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
<div style="font-family:system-ui,-apple-system,sans-serif;font-size:clamp(25px,6vw,34px);font-weight:750;letter-spacing:-1.3px;line-height:1.1;white-space:nowrap;"><span>Stock</span><span style="color:#11a66e;">Fresh</span></div>
</div>
""",
        unsafe_allow_html=True,
    )


st.set_page_config(page_title="Expiry Tracker", page_icon="📦", layout="wide")
render_logo()
st.caption("📦 Παρακολούθηση ημερομηνιών λήξης προϊόντων")

init_db()

if "editing_product_id" not in st.session_state:
    st.session_state["editing_product_id"] = None
if "confirm_delete_id" not in st.session_state:
    st.session_state["confirm_delete_id"] = None

st.sidebar.header("Φίλτρα")
search_term = st.sidebar.text_input("Αναζήτηση (όνομα, κατηγορία, σημειώσεις)")
sort_by_gr = st.sidebar.selectbox(
    "Ταξινόμηση κατά",
    ("Ημερομηνία λήξης", "Όνομα", "Κατηγορία", "Ποσότητα", "Ημ/νία δημιουργίας"),
)
sort_dir = st.sidebar.selectbox("Σειρά", ("ASC", "DESC"))

sort_key_map = {
    "Ημερομηνία λήξης": "expiry_date",
    "Όνομα": "name",
    "Κατηγορία": "category",
    "Ποσότητα": "quantity",
    "Ημ/νία δημιουργίας": "created_at",
}

rows = list_products(search=search_term, sort_by=sort_key_map[sort_by_gr], sort_dir=sort_dir)
df = rows_to_dataframe(rows)

col_left, col_right = st.columns((2, 3))

with col_left:
    st.subheader("Προσθήκη / Επεξεργασία προϊόντος")
    editing_id = st.session_state["editing_product_id"]
    editing_row = get_product(editing_id) if editing_id is not None else None

    default_name = editing_row["name"] if editing_row else ""
    default_category = editing_row["category"] if editing_row else ""
    default_quantity = int(editing_row["quantity"]) if editing_row else 1
    default_expiry = parse_iso_date(editing_row["expiry_date"]) if editing_row else date.today()
    default_notes = editing_row["notes"] if editing_row else ""

    with st.form("product_form", clear_on_submit=False):
        name = st.text_input("Όνομα", value=default_name)
        category = st.text_input("Κατηγορία", value=default_category)
        quantity = st.number_input("Ποσότητα", min_value=0, step=1, value=default_quantity)
        expiry_date = st.date_input("Ημερομηνία λήξης", value=default_expiry, format="YYYY-MM-DD")
        notes = st.text_area("Σημειώσεις", value=default_notes, height=90)

        submit_label = "Αποθήκευση αλλαγών" if editing_row else "Προσθήκη προϊόντος"
        submitted = st.form_submit_button(submit_label, type="primary")
        cancel_edit = st.form_submit_button("Ακύρωση επεξεργασίας") if editing_row else False

        if cancel_edit:
            reset_edit_state()
            st.rerun()

        if submitted:
            cleaned_name = name.strip()
            cleaned_category = category.strip()
            cleaned_notes = notes.strip()
            if not cleaned_name:
                st.error("Το όνομα είναι υποχρεωτικό.")
            elif not cleaned_category:
                st.error("Η κατηγορία είναι υποχρεωτική.")
            else:
                if editing_row:
                    update_product(
                        editing_row["id"],
                        name=cleaned_name,
                        category=cleaned_category,
                        quantity=int(quantity),
                        expiry_date=expiry_date.isoformat(),
                        notes=cleaned_notes,
                    )
                    st.success("Το προϊόν ενημερώθηκε.")
                    reset_edit_state()
                else:
                    create_product(
                        name=cleaned_name,
                        category=cleaned_category,
                        quantity=int(quantity),
                        expiry_date=expiry_date.isoformat(),
                        notes=cleaned_notes,
                    )
                    st.success("Το προϊόν προστέθηκε.")
                st.rerun()

with col_right:
    st.subheader("Λίστα προϊόντων")
    if df.empty:
        st.info("Δεν υπάρχουν προϊόντα ακόμη.")
    else:
        styled_df = style_by_status(df)
        st.dataframe(styled_df, use_container_width=True, hide_index=True)

        csv_bytes = df.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "📥 Export σε CSV",
            data=csv_bytes,
            file_name=f"products_{date.today().isoformat()}.csv",
            mime="text/csv",
        )

        product_options = [
            (int(row["id"]), f"#{row['id']} • {row['name']} • λήξη {row['expiry_date']}")
            for row in rows
        ]
        selected_id = st.selectbox(
            "Επιλογή προϊόντος για ενέργεια",
            options=[item[0] for item in product_options],
            format_func=lambda value: next(text for pid, text in product_options if pid == value),
        )

        action_col1, action_col2, action_col3 = st.columns((1, 1, 2))
        with action_col1:
            if st.button("✏️ Επεξεργασία", use_container_width=True):
                st.session_state["editing_product_id"] = selected_id
                st.rerun()
        with action_col2:
            if st.button("🗑️ Διαγραφή", use_container_width=True):
                st.session_state["confirm_delete_id"] = selected_id
        with action_col3:
            confirm_id = st.session_state["confirm_delete_id"]
            if confirm_id == selected_id:
                if st.button("✅ Επιβεβαίωση διαγραφής", type="secondary", use_container_width=True):
                    delete_product(selected_id)
                    st.session_state["confirm_delete_id"] = None
                    if st.session_state["editing_product_id"] == selected_id:
                        reset_edit_state()
                    st.success("Το προϊόν διαγράφηκε.")
                    st.rerun()

today = date.today()
expired_df = df[df["Μέρες έως λήξη"] < 0].copy() if not df.empty else df
d7_df = df[(df["Μέρες έως λήξη"] >= 0) & (df["Μέρες έως λήξη"] <= 7)].copy() if not df.empty else df
d30_df = df[(df["Μέρες έως λήξη"] >= 8) & (df["Μέρες έως λήξη"] <= 30)].copy() if not df.empty else df

st.subheader("Ειδοποιήσεις λήξης")
metric_col1, metric_col2, metric_col3 = st.columns(3)
metric_col1.metric("Ληγμένα", len(expired_df))
metric_col2.metric("Λήγουν σε 7 ημέρες", len(d7_df))
metric_col3.metric("Λήγουν σε 30 ημέρες", len(d30_df))

tab1, tab2, tab3 = st.tabs(["Ληγμένα", "≤7 ημέρες", "≤30 ημέρες"])
with tab1:
    if expired_df.empty:
        st.success("Δεν υπάρχουν ληγμένα προϊόντα.")
    else:
        st.dataframe(style_by_status(expired_df), use_container_width=True, hide_index=True)
with tab2:
    if d7_df.empty:
        st.success("Δεν υπάρχουν προϊόντα που λήγουν στις επόμενες 7 ημέρες.")
    else:
        st.dataframe(style_by_status(d7_df), use_container_width=True, hide_index=True)
with tab3:
    if d30_df.empty:
        st.success("Δεν υπάρχουν προϊόντα που λήγουν στις επόμενες 30 ημέρες.")
    else:
        st.dataframe(style_by_status(d30_df), use_container_width=True, hide_index=True)

with st.expander("Προαιρετικό: αποστολή email αναφοράς"):
    st.caption("Χρησιμοποιεί SMTP με TLS (π.χ. Gmail App Password).")
    smtp_host = st.text_input("SMTP Host", value="smtp.gmail.com")
    smtp_port = st.number_input("SMTP Port", min_value=1, max_value=65535, value=587, step=1)
    smtp_username = st.text_input("SMTP Username")
    smtp_password = st.text_input("SMTP Password / App Password", type="password")
    from_email = st.text_input("From Email")
    to_email = st.text_input("To Email")

    if st.button("📧 Αποστολή αναφοράς"):
        if not smtp_username or not smtp_password or not from_email or not to_email:
            st.error("Συμπλήρωσε SMTP username/password και from/to email.")
        else:
            report_body = build_email_report(expired_df, d7_df, d30_df)
            try:
                send_email_notification(
                    smtp_host=smtp_host.strip(),
                    smtp_port=int(smtp_port),
                    smtp_username=smtp_username.strip(),
                    smtp_password=smtp_password,
                    from_email=from_email.strip(),
                    to_email=to_email.strip(),
                    body=report_body,
                )
                st.success("Η αναφορά εστάλη επιτυχώς.")
            except smtplib.SMTPException as exc:
                st.error(f"SMTP error: {exc}")
            except OSError as exc:
                st.error(f"Network error: {exc}")
