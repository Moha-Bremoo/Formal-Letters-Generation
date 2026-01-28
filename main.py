########### app.py ###########
import streamlit as st
import os
# import stanza
#stanza.download("ar")

import json
import shutil  # for removing entire category folder
from datetime import datetime

from text_extraction import extract_text_from_file
# from pii_removal import remove_pii_from_text
from storage_utils import store_texts_in_json, load_texts_from_json
from gemini_utils import (
    configure_gemini,
    split_rules_with_gemini,
    rank_rules_with_gemini,
    generate_official_statement
)

############################
# STREAMLIT CONFIG
############################
st.set_page_config(page_title="الخطابات الرسمية بالعربية", layout="wide")

# Force RTL layout
st.markdown(
    """
    <style>
    .block-container {
        direction: rtl !important;
        text-align: right !important;
    }
    input, textarea, .stTextInput>div>label, .stTextArea>div>label {
        direction: rtl !important;
        text-align: right !important;
    }
    </style>
    """,
    unsafe_allow_html=True
)

############################
# PATHS
############################
RULES_DIR = "data/rules"
CATEGORIES_DIR = "data/categories"
PROCESSED_DIR = "data/processed"

RULES_JSON = os.path.join(PROCESSED_DIR, "rules_articles.json")  # splitted rules in one file

def ensure_dir_exists(path):
    if not os.path.exists(path):
        os.makedirs(path, exist_ok=True)

ensure_dir_exists(RULES_DIR)
ensure_dir_exists(CATEGORIES_DIR)
ensure_dir_exists(PROCESSED_DIR)

############################
# SESSION STATE
############################
# For splitted rules
if "rules_articles" not in st.session_state:
    st.session_state.rules_articles = load_texts_from_json(RULES_JSON)

# We'll hold the lines from Gemini ranking in session so we can show checkboxes
if "ranked_lines" not in st.session_state:
    st.session_state.ranked_lines = []  # list of strings from gemini's result
if "ranked_selections" not in st.session_state:
    st.session_state.ranked_selections = {}  # checkbox states

if "ranking_text" not in st.session_state:
    st.session_state.ranking_text = ""

if "category_examples" not in st.session_state:
    st.session_state.category_examples = []

if "today_str" not in st.session_state:
    st.session_state.today_str = ""

############################
# GEMINI CONFIG
############################
GEMINI_API_KEY = "AIzaSyD8YHgiK89iNrQcPYHmr71c9kKaT95wBsE"  # put your real key
configure_gemini(GEMINI_API_KEY)

############################
# HELPER FUNCS
############################
def list_visible_files(dir_path):
    if not os.path.exists(dir_path):
        return []
    return [
        f for f in os.listdir(dir_path)
        if os.path.isfile(os.path.join(dir_path, f))
           and not f.startswith(".")
           and not f.startswith("ipynb_checkpoints")
    ]

def list_subdirs(dir_path):
    if not os.path.exists(dir_path):
        return []
    return [
        d for d in os.listdir(dir_path)
        if os.path.isdir(os.path.join(dir_path, d))
           and not d.startswith(".")
           and not d.startswith("ipynb_checkpoints")
    ]

def strip_ext(filename):
    if filename.endswith(".pdf"):
        return filename[:-4]
    elif filename.endswith(".docx"):
        return filename[:-5]
    return filename

#### Category JSON ####
def load_category_json(cat_name):
    path = os.path.join(PROCESSED_DIR, f"{cat_name}.json")
    return load_texts_from_json(path)

def store_category_json(cat_name, cat_data):
    path = os.path.join(PROCESSED_DIR, f"{cat_name}.json")
    store_texts_in_json(cat_data, path)

############################
# RULES PROCESS
############################
def process_rules_file(uploaded_file):
    file_path = os.path.join(RULES_DIR, uploaded_file.name)
    with open(file_path, "wb") as f:
        f.write(uploaded_file.getbuffer())

    if uploaded_file.name in st.session_state.rules_articles:
        st.info(f"استخدام المعالجة السابقة للملف: {uploaded_file.name}")
        return st.session_state.rules_articles[uploaded_file.name]

    extracted_text = extract_text_from_file(file_path)
    if not extracted_text:
        st.error(f"فشل استخراج النص من {uploaded_file.name}")
        return None

    articles = split_rules_with_gemini(extracted_text)
    if not articles:
        st.error(f"فشل تقسيم النص في {uploaded_file.name}")
        return None

    st.session_state.rules_articles[uploaded_file.name] = articles
    store_texts_in_json(st.session_state.rules_articles, RULES_JSON)
    st.success(f"تمت معالجة {uploaded_file.name} بعدد مواد: {len(articles)}")
    return articles

def remove_rules_file(filename):
    path = os.path.join(RULES_DIR, filename)
    if os.path.exists(path):
        os.remove(path)
        st.info(f"تم حذف الملف: {filename}")
    else:
        st.warning(f"الملف غير موجود: {filename}")

    if filename in st.session_state.rules_articles:
        del st.session_state.rules_articles[filename]
        store_texts_in_json(st.session_state.rules_articles, RULES_JSON)
        st.info(f"حذف المعالجة للملف: {filename}")

############################
# CATEGORY PROCESS
############################
def process_category_file(category_name, uploaded_file):
    cat_dir = os.path.join(CATEGORIES_DIR, category_name)
    ensure_dir_exists(cat_dir)

    file_path = os.path.join(cat_dir, uploaded_file.name)
    with open(file_path, "wb") as f:
        f.write(uploaded_file.getbuffer())

    cat_data = load_category_json(category_name)
    if uploaded_file.name in cat_data:
        st.info(f"استخدام المعالجة السابقة للملف: {uploaded_file.name}")
        return cat_data[uploaded_file.name]

    extracted_text = extract_text_from_file(file_path)
    if not extracted_text:
        st.error(f"فشل استخراج النص من {uploaded_file.name}")
        return None

    # cleaned_text = remove_pii_from_text(extracted_text)
    cat_data[uploaded_file.name] = extracted_text
    store_category_json(category_name, cat_data)
    st.success(f"تمت معالجة {uploaded_file.name} في الفئة {category_name}")
    return extracted_text

def remove_category_file(category_name, filename):
    cat_dir = os.path.join(CATEGORIES_DIR, category_name)
    file_path = os.path.join(cat_dir, filename)

    if os.path.exists(file_path):
        os.remove(file_path)
        st.info(f"تم حذف الملف: {filename} من الفئة {category_name}")
    else:
        st.warning(f"الملف {filename} غير موجود في الفئة {category_name}")

    cat_data = load_category_json(category_name)
    if filename in cat_data:
        del cat_data[filename]
        store_category_json(category_name, cat_data)
        st.info(f"حذف البيانات المعالجة للملف: {filename} من الفئة {category_name}")

def remove_whole_category(category_name):
    """Remove entire category folder + data/processed/<category_name>.json."""
    cat_dir = os.path.join(CATEGORIES_DIR, category_name)
    if os.path.exists(cat_dir):
        shutil.rmtree(cat_dir)
        st.info(f"تم حذف مجلد الفئة بأكمله: {category_name}")
    else:
        st.warning(f"مجلد الفئة {category_name} غير موجود.")

    cat_json = os.path.join(PROCESSED_DIR, f"{category_name}.json")
    if os.path.exists(cat_json):
        os.remove(cat_json)
        st.info(f"تم حذف الملف المعالج: {cat_json}")
    else:
        st.warning(f"لم يتم العثور على الملف المعالج للفئة {category_name}.")

############################
# TABS
############################
tab_rules, tab_cats, tab_letter = st.tabs(["إدارة اللوائح", "إدارة الفئات", "إنشاء خطاب جديد"])

###################################
# TAB 1: إدارة اللوائح
###################################
with tab_rules:
    st.header("إدارة اللوائح الرسمية")

    st.subheader("اللوائح الحالية:")
    existing_rules = list_visible_files(RULES_DIR)
    if existing_rules:
        sel_rule = st.selectbox("اختر ملف:", ["(اختر)"] + existing_rules,
                                key="rules_selectbox",
                                format_func=strip_ext)
        if sel_rule != "(اختر)":
            if st.button("حذف اللائحة"):
                remove_rules_file(sel_rule)
    else:
        st.info("لا توجد لوائح حالياً.")

    st.markdown("---")

    st.subheader("رفع لوائح جديدة")
    new_rules_files = st.file_uploader("اختر ملف/ملفات PDF أو DOCX:", 
                                       type=["pdf","docx"], 
                                       accept_multiple_files=True,
                                       key="rules_upload")
    if new_rules_files:
        for uf in new_rules_files:
            st.write(f"تم رفع: {uf.name}")
            process_rules_file(uf)

###################################
# TAB 2: إدارة الفئات
###################################
with tab_cats:
    st.header("إدارة الفئات")

    st.subheader("الفئات الحالية:")
    existing_cats = list_subdirs(CATEGORIES_DIR)
    if existing_cats:
        chosen_cat = st.selectbox("اختر فئة:", ["(اختر)"] + existing_cats,
                                  key="cats_selectbox")
        if chosen_cat != "(اختر)":
            cat_files = list_visible_files(os.path.join(CATEGORIES_DIR, chosen_cat))
            if cat_files:
                chosen_cat_file = st.selectbox("اختر ملف:", ["(اختر)"] + cat_files, 
                                               key="cat_file_select", 
                                               format_func=strip_ext)
                if chosen_cat_file != "(اختر)":
                    if st.button("حذف الملف"):
                        remove_category_file(chosen_cat, chosen_cat_file)
            else:
                st.info("لا توجد ملفات في هذه الفئة.")
            
            # Button to delete the entire category
            if st.button("حذف الفئة بالكامل"):
                remove_whole_category(chosen_cat)
                st.rerun()
    else:
        st.info("لا توجد فئات حالياً.")

    st.markdown("---")
    st.subheader("إنشاء فئة جديدة:")
    new_cat_name = st.text_input("اسم الفئة الجديدة:", key="new_cat_name")
    cat_up_files = st.file_uploader("اختر ملفات:", type=["pdf","docx"], 
                                    accept_multiple_files=True, 
                                    key="new_cat_files")
    if st.button("إضافة الفئة"):
        if not new_cat_name:
            st.error("الرجاء كتابة اسم الفئة.")
        elif new_cat_name in existing_cats:
            st.error("هذه الفئة موجودة بالفعل!")
        elif not cat_up_files:
            st.error("الرجاء رفع ملف واحد على الأقل.")
        else:
            for fobj in cat_up_files:
                process_category_file(new_cat_name, fobj)
            st.success(f"تم إنشاء الفئة {new_cat_name} وإضافة ملفاتها.")
            st.rerun()

    st.markdown("---")
    st.subheader("إضافة ملفات إلى فئة موجودة:")
    # Re-pull existing categories if user added a new one
    existing_cats = list_subdirs(CATEGORIES_DIR)
    if existing_cats:
        cat_for_upload = st.selectbox("اختر فئة:", ["(اختر)"] + existing_cats,
                                      key="cat_for_upload_select")
        if cat_for_upload != "(اختر)":
            up_files = st.file_uploader("اختر ملفات:", 
                                        type=["pdf","docx"],
                                        accept_multiple_files=True,
                                        key="cat_for_upload_files")
            if st.button("إضافة الملفات"):
                if up_files:
                    for fff in up_files:
                        process_category_file(cat_for_upload, fff)
                    st.success(f"تمت إضافة الملفات للفئة {cat_for_upload}")
                else:
                    st.warning("لم يتم رفع أي ملف.")
    else:
        st.info("لا توجد فئات حالياً.")

###################################
# TAB 3: إنشاء خطاب جديد
###################################
with tab_letter:
    st.header("إنشاء خطاب جديد")

    # 1) Pick a category => load from data/processed/<category>.json
    st.subheader("١) اختر الفئة وتحميل الأمثلة")
    cat_dirs = list_subdirs(CATEGORIES_DIR)
    if cat_dirs:
        chosen_cat3 = st.selectbox("اختر فئة:", ["(اختر)"] + cat_dirs,
                                   key="cat_examples_select")
        if st.button("تحميل الأمثلة من الفئة"):
            if chosen_cat3 == "(اختر)":
                st.warning("اختر فئة صالحة.")
            else:
                # data/processed/<chosen_cat3>.json
                cat_json_path = os.path.join(PROCESSED_DIR, f"{chosen_cat3}.json")
                if not os.path.exists(cat_json_path):
                    st.error(f"لم يتم العثور على: {cat_json_path}")
                else:
                    with open(cat_json_path, "r", encoding="utf-8") as ff:
                        cat_data = json.load(ff)
                    # cat_data => { "file.pdf": "clean text", "file2.pdf": "clean text2", ...}
                    # Combine them:
                    combined_text = "\n".join(cat_data.values())
                    st.session_state.category_examples = [combined_text]
                    st.success(f"تم تحميل {len(cat_data)} ملفات من الفئة: {chosen_cat3}")
    else:
        st.info("لا توجد فئات حتى الآن.")

    st.markdown("---")
    # 2) Basic info
    st.subheader("٢) معلومات الخطاب الأساسية")
    cA, cB = st.columns(2)
    with cA:
        date_str = st.text_input("التاريخ:", value=st.session_state.today_str, key="date_text")
        if st.button("جلب تاريخ اليوم"):
            st.session_state.today_str = str(datetime.now().date())
            st.rerun()

    with cB:
        sender_name = st.text_input("اسم المرسِل:", key="sender_name")

    cC, cD = st.columns(2)
    with cC:
        recipient_name = st.text_input("اسم المستقبِل:", key="recipient_name")
    with cD:
        institution_name = st.text_input("اسم الجهة أو الجامعة:", key="institution_name")

    goal = st.text_area("الغرض من الخطاب:", value="", height=68, key="goal_text")

    st.markdown("---")

    # 3) اللوائح (Gemini Ranking -> parse lines -> checkboxes)
    st.subheader("٣) تضمين مواد من اللوائح؟ (اختياري)")
    need_rules = st.checkbox("نعم، أريد تضمين مواد.", value=False, key="need_rules_box")

    if need_rules:
        # Let user pick from st.session_state.rules_articles
        if st.session_state.rules_articles:
            rule_files_list = list(st.session_state.rules_articles.keys())
            sel_rule_file = st.selectbox("اختر ملف لوائح:", ["(اختر)"]+rule_files_list, 
                                         key="pick_rules_file")
            if sel_rule_file != "(اختر)":
                splitted_arts = st.session_state.rules_articles[sel_rule_file]
                st.write(f"يحتوي على {len(splitted_arts)} مادة.")

                # Ranking
                if st.button("رتّب اللوائح حسب الغرض"):
                    if not goal.strip():
                        st.warning("أدخل الغرض أولاً.")
                    else:
                        ranked_text = rank_rules_with_gemini(splitted_arts, goal)
                        st.session_state.ranking_text = ranked_text
                        # Parse lines
                        lines = ranked_text.split("\n")
                        # Store them
                        st.session_state.ranked_lines = [ln for ln in lines if ln.strip()]
                        st.session_state.ranked_selections = {}
                        st.success("تم تقسيم النص من Gemini. اختر ما تريد من القائمة أدناه.")

                # If we have lines from gemini in session:
                if st.session_state.ranked_lines:
                    st.write("### اختر المواد المراد تضمينها:")
                    for i, line in enumerate(st.session_state.ranked_lines):
                        # Create a checkbox for each line
                        # default to False
                        if f"chk_{i}" not in st.session_state.ranked_selections:
                            st.session_state.ranked_selections[f"chk_{i}"] = False

                        new_val = st.checkbox(line, value=st.session_state.ranked_selections[f"chk_{i}"], key=f"checkline_{i}")
                        st.session_state.ranked_selections[f"chk_{i}"] = new_val

                if st.button("تأكيد اختيار المواد من الترتيب"):
                    # gather selected lines
                    st.session_state.chosen_ranked_lines = []
                    for i, line in enumerate(st.session_state.ranked_lines):
                        if st.session_state.ranked_selections.get(f"chk_{i}", False):
                            st.session_state.chosen_ranked_lines.append(line)
                    st.success(f"اخترت {len(st.session_state.chosen_ranked_lines)} مادة من الترتيب.")
        else:
            st.info("لا توجد لوائح معالجة حتى الآن.")

    st.markdown("---")

    # 4) إنشاء الخطاب
    if st.button("إنشاء الخطاب النهائي"):
        if not goal.strip():
            st.error("الرجاء إدخال الغرض.")
        elif need_rules:
            # Check if user has chosen anything in the multi-check
            if "chosen_ranked_lines" not in st.session_state or not st.session_state.chosen_ranked_lines:
                st.error("لم تختر أي مواد من الترتيب!")
            else:
                final_letter = generate_official_statement(
                    category_examples=st.session_state.category_examples,
                    chosen_rules=st.session_state.chosen_ranked_lines,
                    goal=goal.strip(),
                    date_str=date_str.strip(),
                    sender=sender_name.strip(),
                    recipient=recipient_name.strip(),
                    institution_name=institution_name.strip()
                )
                st.markdown("### النص النهائي:")
                st.text_area("", final_letter, height=250)
        else:
            # No need for rules
            final_letter = generate_official_statement(
                category_examples=st.session_state.category_examples,
                chosen_rules=[],
                goal=goal.strip(),
                date_str=date_str.strip(),
                sender=sender_name.strip(),
                recipient=recipient_name.strip(),
                institution_name=institution_name.strip()
            )
            st.markdown("### النص النهائي:")
            st.text_area("", final_letter, height=250)

############################
# END
############################
