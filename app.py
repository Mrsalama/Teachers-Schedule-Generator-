import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import urllib.parse

# إعدادات الصفحة
st.set_page_config(page_title="مجدول الحصص الذكي", layout="wide")

st.title("📅 المجدول الآلي الذكي للمدرسين")
st.info("قم بإدخال بيانات الطلاب وأوقات العمل، وسأقوم بتوزيعهم تلقائياً حسب المرحلة الدراسية.")

# --- 1. مدخلات الإعدادات في الشريط الجانبي ---
with st.sidebar:
    st.header("⚙️ إعدادات الجدول")
    session_duration = st.selectbox("مدة الحصة (بالدقائق)", [45, 60, 90], index=1)
    
    st.subheader("📆 أيام العمل")
    working_days = st.multiselect("اختر أيام العمل", 
                                  ["الأحد", "الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت"],
                                  default=["الأحد", "الثلاثاء", "الخميس"])
    
    start_time_input = st.time_input("وقت بدء أول حصة", value=datetime.strptime("14:00", "%H:%M").time())
    max_sessions_per_day = st.number_input("أقصى عدد حصص في اليوم", min_value=1, max_value=12, value=5)

    st.divider()
    st.header("👥 إدخال الطلاب")
    st.caption("الصيغة: الاسم - المرحلة - رقم الهاتف")
    raw_data = st.text_area("أدخل قائمة الطلاب", 
                            height=200,
                            placeholder="أحمد - أولى ثانوي - 201xxxxxxxxx\nسارة - ثالثة ثانوي - 201xxxxxxxxx")

# --- 2. خوارزمية التوزيع التلقائي ---
if st.button("🚀 توليد الجدول تلقائياً") and raw_data and working_days:
    # تحويل النص إلى قائمة بيانات
    lines = raw_data.strip().split('\n')
    students = []
    for line in lines:
        parts = line.split('-')
        if len(parts) == 3:
            students.append({
                "الاسم": parts[0].strip(),
                "المرحلة": parts[1].strip(),
                "الهاتف": parts[2].strip()
            })
    
    df_students = pd.DataFrame(students)
    
    # "الاقتراح الذكي": ترتيب الطلاب حسب المرحلة لضمان تتابع التحضير
    df_students = df_students.sort_values(by="المرحلة")

    # التوزيع على الأيام والساعات
    schedule_data = []
    current_student_idx = 0
    total_students = len(df_students)

    for day in working_days:
        if current_student_idx >= total_students:
            break
            
        current_time = datetime.combine(datetime.today(), start_time_input)
        
        for _ in range(max_sessions_per_day):
            if current_student_idx < total_students:
                student = df_students.iloc[current_student_idx]
                
                schedule_data.append({
                    "اليوم": day,
                    "الوقت": current_time.strftime("%I:%M %p"),
                    "الاسم": student["الاسم"],
                    "المرحلة": student["المرحلة"],
                    "الهاتف": student["الهاتف"]
                })
                
                # إضافة مدة الحصة للوقت التالي
                current_time += timedelta(minutes=session_duration)
                current_student_idx += 1
            else:
                break

    # حفظ الجدول في Session State للسماح بالتعديل اليدوي لاحقاً
    st.session_state['master_schedule'] = pd.DataFrame(schedule_data)

# --- 3. عرض الجدول والتعديل اليدوي ---
if 'master_schedule' in st.session_state:
    st.subheader("📝 الجدول المقترح (يمكنك التعديل مباشرة في الخلايا)")
    
    # استخدام st.data_editor للتعديل اليدوي
    edited_df = st.data_editor(
        st.session_state['master_schedule'],
        num_rows="dynamic",
        use_container_width=True
    )

    # --- 4. التنبيهات والتصدير ---
    st.divider()
    col_a, col_b = st.columns(2)
    
    with col_a:
        st.subheader("📲 إرسال المواعيد")
        selected_student = st.selectbox("اختر طالب لإرسال موعده", edited_df["الاسم"].tolist())
        
        # استخراج بيانات الطالب المختار
        student_row = edited_df[edited_df["الاسم"] == selected_student].iloc[0]
        msg = f"أهلاً {student_row['الاسم']}، تم تحديد موعد حصتك (مرحلة {student_row['المرحلة']}) يوم {student_row['اليوم']} الساعة {student_row['الوقت']}."
        encoded_msg = urllib.parse.quote(msg)
        wa_url = f"https://wa.me/{student_row['الهاتف']}?text={encoded_msg}"
        
        st.markdown(f'<a href="{wa_url}" target="_blank" style="text-decoration:none;"><button style="background-color:#25D366; color:white; border:none; padding:10px 20px; border-radius:5px; cursor:pointer;">ارسل عبر واتساب ✅</button></a>', unsafe_allow_html=True)

    with col_b:
        st.subheader("📥 التصدير")
        st.button("تحميل كـ PDF (قريباً)")
        # تحويل لـ Excel كخيار سريع متاح
        csv = edited_df.to_csv(index=False).encode('utf-8-sig')
        st.download_button("تحميل الجدول كـ CSV (لفتحه في Excel)", data=csv, file_name="schedule.csv", mime="text/csv")

else:
    st.warning("الرجاء إدخال بيانات الطلاب واختيار أيام العمل ثم الضغط على 'توليد الجدول'.")