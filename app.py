import os
import json
import mimetypes
import streamlit as st
from docx import Document
from google import genai
from google.genai import types

# ==========================================
# 1. Page Configuration
# ==========================================
st.set_page_config(
    page_title="স্মার্ট কলেজ এআই অ্যাসিস্ট্যান্ট",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)

FILE_STORAGE_DIR = "uploaded_files"
METADATA_FILE = "uploaded_docs.json"
os.makedirs(FILE_STORAGE_DIR, exist_ok=True)

# ==========================================
# 2. Custom CSS (Modern UI Design)
# ==========================================
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Hind Siliguri', sans-serif;
    }

    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 3rem;
        max-width: 950px;
    }

    .hero-banner {
        background: linear-gradient(135deg, #1e3a8a 0%, #3b82f6 50%, #0ea5e9 100%);
        padding: 28px 32px;
        border-radius: 16px;
        color: white;
        box-shadow: 0 10px 25px rgba(30, 58, 138, 0.2);
        margin-bottom: 24px;
    }
    .hero-banner h1 {
        color: white !important;
        margin: 0;
        font-size: 2.1rem;
        font-weight: 700;
    }
    .hero-banner p {
        color: #e0f2fe;
        margin-top: 8px;
        margin-bottom: 0;
        font-size: 1.05rem;
    }

    .status-badge {
        display: inline-block;
        background: rgba(255, 255, 255, 0.2);
        padding: 4px 12px;
        border-radius: 20px;
        font-size: 0.85rem;
        margin-top: 12px;
        border: 1px solid rgba(255, 255, 255, 0.35);
    }

    section[data-testid="stSidebar"] {
        background-color: #f8fafc;
        border-right: 1px solid #e2e8f0;
    }

    .doc-card {
        background: white;
        padding: 10px 14px;
        border-radius: 10px;
        border: 1px solid #e2e8f0;
        margin-bottom: 8px;
        font-size: 0.92rem;
        color: #1e293b;
        box-shadow: 0 1px 3px rgba(0,0,0,0.04);
        word-break: break-word;
    }

    [data-testid="stChatMessage"] {
        border-radius: 14px;
        padding: 14px 18px;
        margin-bottom: 12px;
        box-shadow: 0 2px 6px rgba(0,0,0,0.04);
        border: 1px solid #f1f5f9;
    }
</style>
""", unsafe_allow_html=True)

# ==========================================
# 3. API Key & Gemini Client Setup
# ==========================================
try:
    GEMINI_API_KEY = st.secrets["GEMINI_API_KEY"]
    ADMIN_PASSWORD = st.secrets["ADMIN_PASSWORD"]
except Exception:
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "Teacher@2026")

if not GEMINI_API_KEY or "এখানে_আপনার" in GEMINI_API_KEY:
    st.error("⚠️ `.streamlit/secrets.toml` ফাইলে সঠিক `GEMINI_API_KEY` বসানো হয়নি!")
    st.stop()

client = genai.Client(api_key=GEMINI_API_KEY)

# ==========================================
# 4. Helper Functions (PDF, DOCX, Image)
# ==========================================
def load_docs():
    if os.path.exists(METADATA_FILE):
        try:
            with open(METADATA_FILE, "r", encoding="utf-8") as f:
                content = f.read().strip()
                return json.loads(content) if content else []
        except Exception:
            return []
    return []

def save_docs(docs_list):
    with open(METADATA_FILE, "w", encoding="utf-8") as f:
        json.dump(docs_list, f, ensure_ascii=False, indent=2)

def extract_text_from_docx(docx_path):
    doc = Document(docx_path)
    full_text = []

    for para in doc.paragraphs:
        if para.text.strip():
            full_text.append(para.text)

    for table in doc.tables:
        for row in table.rows:
            row_data = [cell.text.strip().replace("\n", " ") for cell in row.cells]
            full_text.append(" | ".join(row_data))

    return "\n".join(full_text)

def prepare_and_upload_to_gemini(local_path, display_name):
    ext = os.path.splitext(display_name)[1].lower()

    if ext == ".docx":
        extracted_text = extract_text_from_docx(local_path)
        txt_path = local_path + ".txt"
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(f"ডকুমেন্টের নাম: {display_name}\n\n{extracted_text}")

        gemini_file = client.files.upload(
            file=txt_path,
            config=types.UploadFileConfig(
                display_name=display_name,
                mime_type="text/plain"
            )
        )
        return gemini_file.name
    else:
        mime_type, _ = mimetypes.guess_type(local_path)
        if not mime_type:
            mime_type = "application/pdf" if ext == ".pdf" else "image/jpeg"

        gemini_file = client.files.upload(
            file=local_path,
            config=types.UploadFileConfig(
                display_name=display_name,
                mime_type=mime_type
            )
        )
        return gemini_file.name

def get_active_gemini_files(docs_list):
    active_files = []
    updated = False

    for doc in docs_list:
        try:
            f_obj = client.files.get(name=doc["gemini_file_name"])
            active_files.append(f_obj)
        except Exception:
            if os.path.exists(doc["local_path"]):
                new_gemini_name = prepare_and_upload_to_gemini(doc["local_path"], doc["display_name"])
                doc["gemini_file_name"] = new_gemini_name
                f_obj = client.files.get(name=new_gemini_name)
                active_files.append(f_obj)
                updated = True

    if updated:
        save_docs(docs_list)

    return active_files

def get_file_icon(filename):
    ext = os.path.splitext(filename)[1].lower()
    if ext == ".pdf":
        return "📕"
    elif ext == ".docx":
        return "📘"
    elif ext in [".jpg", ".jpeg", ".png"]:
        return "🖼️"
    return "📄"

# ==========================================
# 5. Sidebar: Admin Panel
# ==========================================
with st.sidebar:
    st.markdown("### 🔐 শিক্ষক / অ্যাডমিন প্যানেল")
    st.caption("PDF, Word (.docx) বা ছবি আপলোড ও ম্যানেজ করতে লগইন করুন।")

    if "is_admin" not in st.session_state:
        st.session_state.is_admin = False

    if not st.session_state.is_admin:
        with st.form("admin_login_form"):
            pwd = st.text_input("অ্যাডমিন পাসওয়ার্ড", type="password", placeholder="পাসওয়ার্ড লিখুন...")
            submit_login = st.form_submit_button("🔓 লগইন করুন", use_container_width=True, type="primary")
            if submit_login:
                if pwd == ADMIN_PASSWORD:
                    st.session_state.is_admin = True
                    st.rerun()
                else:
                    st.error("❌ পাসওয়ার্ড সঠিক নয়!")
    else:
        st.success("✅ অ্যাডমিন মোড চালু আছে")
        if st.button("🔒 লগআউট করুন", use_container_width=True):
            st.session_state.is_admin = False
            st.rerun()

        st.divider()
        st.markdown("#### 📤 নতুন ফাইল আপলোড")
        uploaded_files = st.file_uploader(
            "PDF, Word (.docx) বা ছবি (.jpg, .png) নির্বাচন করুন",
            type=["pdf", "docx", "jpg", "jpeg", "png"],
            accept_multiple_files=True
        )

        if st.button("🚀 সিস্টেমে যুক্ত করুন", type="primary", use_container_width=True):
            if uploaded_files:
                docs = load_docs()
                existing_names = {d["display_name"] for d in docs}
                added_count = 0

                with st.spinner("ফাইল প্রসেস ও আপলোড হচ্ছে..."):
                    for up_file in uploaded_files:
                        if up_file.name in existing_names:
                            st.warning(f"'{up_file.name}' ফাইলটি আগেই যুক্ত আছে।")
                            continue

                        local_path = os.path.join(FILE_STORAGE_DIR, up_file.name)
                        with open(local_path, "wb") as f:
                            f.write(up_file.getvalue())

                        try:
                            gemini_name = prepare_and_upload_to_gemini(local_path, up_file.name)
                            docs.append({
                                "display_name": up_file.name,
                                "local_path": local_path,
                                "gemini_file_name": gemini_name
                            })
                            added_count += 1
                        except Exception as e:
                            st.error(f"'{up_file.name}' আপলোডে সমস্যা হয়েছে: {e}")

                    save_docs(docs)

                if added_count > 0:
                    st.success(f"🎉 {added_count}টি নতুন ফাইল যুক্ত হয়েছে!")
                    st.rerun()
            else:
                st.warning("অনুগ্রহ করে অন্তত একটি ফাইল সিলেক্ট করুন।")

        st.divider()
        st.markdown("#### 📚 সংরক্ষিত ফাইলসমূহ")
        docs = load_docs()
        if not docs:
            st.info("এখনো কোনো ফাইল আপলোড করা হয়নি।")
        else:
            for idx, doc in enumerate(docs):
                icon = get_file_icon(doc["display_name"])
                col1, col2 = st.columns([4, 1])
                col1.markdown(f"<div class='doc-card'>{icon} {doc['display_name']}</div>", unsafe_allow_html=True)
                if col2.button("🗑️", key=f"del_{idx}", help="ফাইলটি মুছে ফেলুন"):
                    try:
                        client.files.delete(name=doc["gemini_file_name"])
                    except Exception:
                        pass
                    if os.path.exists(doc["local_path"]):
                        os.remove(doc["local_path"])
                    if os.path.exists(doc["local_path"] + ".txt"):
                        os.remove(doc["local_path"] + ".txt")
                    docs.pop(idx)
                    save_docs(docs)
                    st.rerun()

    st.divider()
    if st.button("🧹 চ্যাট হিস্ট্রি মুছুন", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

# ==========================================
# 6. Main Screen: Public Chat Interface
# ==========================================
docs_count = len(load_docs())

st.markdown(f"""
<div class="hero-banner">
    <h1>🎓 স্মার্ট কলেজ এআই অ্যাসিস্ট্যান্ট</h1>
    <p>কোর্স লেকচার (PDF/Word), ক্লাস রুটিনের ছবি ও নোটিশ সংক্রান্ত যেকোনো প্রশ্ন করুন।</p>
    <div class="status-badge">📚 সিস্টেমে বর্তমানে <b>{docs_count}টি</b> অফিসিয়াল ফাইল যুক্ত আছে</div>
</div>
""", unsafe_allow_html=True)

if "messages" not in st.session_state or len(st.session_state.messages) == 0:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": "আসসালামু আলাইকুম! 👋 আমি তোমাদের কোর্সের এআই অ্যাসিস্ট্যান্ট। স্যারের আপলোড করা লেকচার শিট, Word নোটস বা রুটিনের ছবি থেকে কী জানতে চাও, নিচে লিখে প্রশ্ন করো।"
        }
    ]

for msg in st.session_state.messages:
    avatar = "🤖" if msg["role"] == "assistant" else "🧑‍🎓"
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])

if user_prompt := st.chat_input("আপনার প্রশ্নটি এখানে লিখুন (বাংলা বা ইংরেজিতে)..."):
    st.session_state.messages.append({"role": "user", "content": user_prompt})
    with st.chat_message("user", avatar="🧑‍🎓"):
        st.markdown(user_prompt)

    with st.chat_message("assistant", avatar="🤖"):
        docs = load_docs()
        if not docs:
            msg_text = "⚠️ সিস্টেমে এখনো কোনো ডকুমেন্ট বা ছবি আপলোড করা হয়নি। অনুগ্রহ করে শিক্ষককে ফাইল আপলোড করতে বলুন।"
            st.warning(msg_text)
            st.session_state.messages.append({"role": "assistant", "content": msg_text})
        else:
            with st.spinner("ডকুমেন্ট ও ছবি বিশ্লেষণ করে উত্তর তৈরি করা হচ্ছে..."):
                try:
                    active_files = get_active_gemini_files(docs)

                    system_instruction = (
                        "তুমি একজন কলেজ শিক্ষকের স্মার্ট এআই অ্যাসিস্ট্যান্ট। "
                        "তোমাকে দেওয়া PDF, Word ডকুমেন্ট এবং ছবিগুলোর (যেমন: রুটিনের স্ক্রিনশট, নোটিশ বা নোটের ছবি) "
                        "তথ্যের ভিত্তিতে শিক্ষার্থীদের প্রশ্নের সহজ, গোছানো ও নির্ভুল উত্তর দাও। "
                        "উত্তরের শেষে সম্ভব হলে কোন ফাইল বা ছবি থেকে তথ্যটি নেওয়া হয়েছে তা সংক্ষেপে উল্লেখ করো। "
                        "যদি প্রশ্নের উত্তর প্রদত্ত ফাইলগুলোতে না থাকে, তবে স্পষ্টভাবে বলো: "
                        "'দুঃখিত, আপলোড করা ডকুমেন্ট বা ছবিগুলোতে এই বিষয়ে কোনো তথ্য পাওয়া যায়নি।' "
                        "নিজে থেকে অনুমান করে কোনো তথ্য বানিয়ে বলবে না।"
                    )

                    contents = active_files + [user_prompt]

                    response = client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=contents,
                        config=types.GenerateContentConfig(
                            system_instruction=system_instruction,
                            temperature=0.4
                        )
                    )

                    reply = response.text
                    st.markdown(reply)
                    st.session_state.messages.append({"role": "assistant", "content": reply})

                except Exception as e:
                    st.error(f"দুঃখিত, উত্তর তৈরিতে সমস্যা হয়েছে: {str(e)}")