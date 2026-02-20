import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import urllib.parse
from docx import Document
import io

# إعدادات الصفحة
st.set_page_config(page_title="مساعد الجدول الذكي", layout="wide")

# دالة لتنظيف رقم الهاتف
def clean_phone_number(phone):
    clean = ''.join(filter(str.isdigit, str(phone)))
    if clean.startswith('0') and not clean.startswith('00'):
        clean = '2' + clean
    elif clean.startswith('1'):
        clean = '20' + clean
    return clean

# دالة لتصدير الجدول إلى Word
def export_to_word(df):
    doc = Document()
    doc.add_heading('الجدول الدراسي الأسبوعي', 0)
    table = doc.add_table(rows=1, cols=len(df.columns))
    table.style = 'Table Grid'
    hdr_cells = table.rows[0].cells
    for i, column in enumerate(df.columns):
        hdr_cells[i].text = column
    for _, row in df.iterrows():
        row_cells = table.add_row().cells
        for i, value in enumerate(row):
            row_cells[i].text = str(value)
    bio = io.BytesIO()
    doc.save(bio)
    return bio.getvalue()

# قائمة المراحل الدراسية
grades_list = [
    "أولى ابتدائي", "ثانية ابتدائي", "ثالثة ابتدائي", "رابعة ابتدائي", "خامسة ابتدائي", "سادسة ابتدائي",
    "أولى إعدادي", "ثانية إعدادي", "ثالثة إعدادي",
    "أولى ثانوي", "ثانية ثانوي", "ثالثة ثانوي"
]

st.title("📅 نظام تنظيم وتوزيع الحصص الذكي")

# --- 1. مدخلات الإعدادات ---
with st.sidebar:
    st.header("⚙️ إعدادات الجدول العام")
    session_duration = st.selectbox("مدة الحصة (بالدقائق)", [45, 60, 90], index=1)
    working_days = st.multiselect("أيام العمل المتاحة", 
                                  ["الأحد", "الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت"],
                                  default=["الأحد", "الثلاثاء", "الخميس"])
    
    # وقت البدء
    start_time_input = st.time_input("وقت بدء أول حصة يومياً", value=datetime.strptime("02:00 PM", "%I:%M %p").time())
    max_sessions_per_day = st.number_input("أقصى عدد حصص في اليوم الواحد", min_value=1, value=5)

    st.divider()
    st.header("👤 إضافة طالب جديد")
    with st.form("student_form", clear_on_submit=True):
        s_name = st.text_input("اسم الطالب")
        s_level = st.selectbox("المرحلة الدراسية", grades_list)
        s_phone = st.text_input("هاتف الطالب / ولي الأمر")
        s_group = st.text_input("المجموعة (إن وجد)")
        s_freq = st.selectbox("عدد الحصص في الأسبوع", ["1", "2", "3", "طوال أيام العمل"])
        
        submitted = st.form_submit_button("إضافة الطالب للقائمة")
        if submitted and s_name:
            if 'temp_students' not in st.session_state:
                st.session_state['temp_students'] = []
            st.session_state['temp_students'].append({
                "الاسم": s_name, "المرحلة": s_level, "هاتف الطالب / ولي الأمر": s_phone, "المجموعة": s_group, "التكرار": s_freq
            })
            st.success(f"تم إضافة {s_name}")

# عرض قائمة الطلاب المضافين
if 'temp_students' in st.session_state and len(st.session_state['temp_students']) > 0:
    with st.expander("👥 الطلاب المضافون حالياً"):
        st.table(pd.DataFrame(st.session_state['temp_students']))
        if st.button("مسح القائمة والبدء من جديد"):
            st.session_state['temp_students'] = []
            st.rerun()

# --- 2. خوارزمية التوزيع الآلي ---
if st.button("🚀 إنشاء جدول"):
    if 'temp_students' in st.session_state and working_days:
        raw_students = st.session_state['temp_students']
        
        expanded_list = []
        for s in raw_students:
            count = 0
            if s['التكرار'] == "طوال أيام العمل": count = len(working_days)
            else: count = int(s['التكرار'])
            for i in range(count):
                expanded_list.append(s.copy())

        df_expanded = pd.DataFrame(expanded_list)
        
        # ترتيب ذكي يعتمد على ترتيب قائمة المراحل grades_list
        df_expanded['grade_rank'] = df_expanded['المرحلة'].apply(lambda x: grades_list.index(x))
        df_expanded = df_expanded.sort_values(by="grade_rank")

        schedule = []
        day_clocks = {day: datetime.combine(datetime.today(), start_time_input) for day in working_days}
        day_session_counts = {day: 0 for day in working_days}
        
        current_day_idx = 0
        for _, student in df_expanded.iterrows():
            attempts = 0
            found_day = False
            while attempts < len(working_days):
                day = working_days[current_day_idx]
                if day_session_counts[day] < max_sessions_per_day:
                    schedule.append({
                        "اليوم": day,
                        "الوقت": day_clocks[day].strftime("%I:%M %p"), # تأكيد نظام 12 ساعة
                        "الاسم": student["الاسم"],
                        "المرحلة": student["المرحلة"],
                        "المجموعة": student["المجموعة"],
                        "هاتف الطالب / ولي الأمر": student["هاتف الطالب / ولي الأمر"]
                    })
                    day_clocks[day] += timedelta(minutes=session_duration)
                    day_session_counts[day] += 1
                    current_day_idx = (current_day_idx + 1) % len(working_days)
                    found_day = True
                    break
                current_day_idx = (current_day_idx + 1) % len(working_days)
                attempts += 1
            
            if not found_day:
                st.warning(f"لم نجد مكاناً متاحاً لـ {student['الاسم']} بناءً على أقصى عدد حصص يومياً.")

        st.session_state['master_df'] = pd.DataFrame(schedule)
    else:
        st.error("يرجى إضافة طلاب واختيار أيام العمل أولاً.")

# --- 3. العرض والتعديل ---
if 'master_df' in st.session_state:
    st.subheader("📝 الجدول الدراسي النهائي (قابل للتعديل اليدوي)")
    edited_df = st.data_editor(st.session_state['master_df'], num_rows="dynamic", use_container_width=True)

    st.divider()
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("📲 إرسال المواعيد")
        student_names = edited_df["الاسم"].unique().tolist()
        student_to_notify = st.selectbox("اختر الطالب لإرسال رسالة له", student_names)
        
        s_schedule = edited_df[edited_df["الاسم"] == student_to_notify]
        # تجميع المواعيد بنظام 12 ساعة في الرسالة
        dates_str = " و ".join([f"{r['اليوم']} الساعة {r['الوقت']}" for _, r in s_schedule.iterrows()])
        
        phone_val = s_schedule.iloc[0]["هاتف الطالب / ولي الأمر"]
        clean_phone = clean_phone_number(phone_val)
        msg = f"أهلاً {student_to_notify}، مواعيد حصصك ({s_schedule.iloc[0]['المرحلة']}) هي: {dates_str}."
        wa_url = f"https://wa.me/{clean_phone}?text={urllib.parse.quote(msg)}"
        
        st.markdown(f'[ارسل المواعيد عبر واتساب 💬]({wa_url})')

    with col2:
        st.subheader("📥 حفظ وتصدير")
        word_file = export_to_word(edited_df)
        st.download_button(
            label="تحميل الجدول كـ Word (.docx)",
            data=word_file,
            file_name="جدول_المدرس_المطور.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
