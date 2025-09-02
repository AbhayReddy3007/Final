import streamlit as st
import requests

BACKEND_URL = "http://localhost:8000"

st.set_page_config(page_title="Chatbot", page_icon="🤖", layout="wide")

st.title("Chatbot")

# ---------------- STATE ----------------
if "messages" not in st.session_state:
    st.session_state.messages = []
if "outline" not in st.session_state:
    st.session_state.outline = None
if "ppt_mode" not in st.session_state:
    st.session_state.ppt_mode = False
if "user_prompt" not in st.session_state:
    st.session_state.user_prompt = ""

# ---------------- CHAT UI ----------------
for role, content in st.session_state.messages:
    with st.chat_message(role):
        st.markdown(content)

if prompt := st.chat_input("Type a message or ask for a PPT..."):
    # Append user message
    st.session_state.messages.append(("user", prompt))

    if "ppt" in prompt.lower() or "presentation" in prompt.lower():
        # Switch to PPT mode and generate outline automatically
        st.session_state.ppt_mode = True
        st.session_state.user_prompt = prompt
        st.session_state.outline = None

        try:
            with st.spinner("Generating outline..."):
                resp = requests.post(
                    f"{BACKEND_URL}/generate-outline",
                    json={"description": prompt},
                )
                resp.raise_for_status()
                st.session_state.outline = resp.json()
                st.success("✅ Outline generated!")
        except Exception as e:
            st.error(f"❌ Error generating outline: {e}")

    else:
        # Normal chatbot call
        try:
            resp = requests.post(f"{BACKEND_URL}/chat", json={"message": prompt})
            bot_reply = resp.json().get("response", "⚠️ Error")
        except Exception as e:
            bot_reply = f"⚠️ Backend error: {e}"
        st.session_state.messages.append(("assistant", bot_reply))

    st.rerun()

# ---------------- PPT MODE ----------------
if st.session_state.ppt_mode and st.session_state.outline:
    outline = st.session_state.outline
    st.subheader(f"📌 Outline: {outline['title']}")

    for idx, slide in enumerate(outline["slides"], start=1):
        with st.expander(f"Slide {idx}: {slide['title']}"):
            st.markdown(outline["slides"][idx-1]["description"].replace("\n", "\n- "))

    col1, col2 = st.columns(2)
    with col1:
        if st.button("✅ Generate PPT"):
            with st.spinner("Generating PPT..."):
                try:
                    resp = requests.post(
                        f"{BACKEND_URL}/generate-ppt",
                        json={"description": st.session_state.user_prompt, "outline": outline},
                    )
                    if resp.status_code == 200:
                        filename = (
                            resp.headers.get("content-disposition", "presentation.pptx")
                            .split("filename=")[-1]
                            .strip('"')
                        )
                        with open(filename, "wb") as f:
                            f.write(resp.content)
                        st.success("PPT generated successfully!")
                        with open(filename, "rb") as f:
                            st.download_button("⬇️ Download PPT", f, file_name=filename)
                    else:
                        st.error(f"❌ API Error: {resp.text}")
                except Exception as e:
                    st.error(f"❌ Error: {e}")
    with col2:
        feedback = st.text_area("✏️ Suggest changes to outline:")
        if st.button("🔄 Apply Feedback"):
            with st.spinner("Updating outline..."):
                try:
                    resp = requests.post(
                        f"{BACKEND_URL}/edit-outline",
                        json={"outline": outline, "feedback": feedback},
                    )
                    resp.raise_for_status()
                    st.session_state.outline = resp.json()
                    st.success("✅ Outline updated!")
                    st.rerun()
                except Exception as e:
                    st.error(f"❌ Error: {e}")
