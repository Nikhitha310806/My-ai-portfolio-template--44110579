import os
import json
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

st.title("Invoice Payment Extractor")
email_text = st.text_area("Paste one invoice email here", height=200)

if st.button("Extract"):
    if not email_text.strip():
        st.error("Please paste an email first.")
    else:
        system_prompt = (
            "Extract details from the payment email. "
            "Reply only with JSON using exactly these keys: "
            "name, client_name, payment. "
            "If something is missing, use an empty string."
        )
        try:
            response = client.chat.completions.create(
               model="openai/gpt-oss-120b",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": email_text},
                ],
                response_format={"type": "json_object"},
                temperature=0,
            )
            data = json.loads(response.choices[0].message.content)
        except Exception as e:
            st.error(f"Something went wrong: {e}")
        else:
            st.success("Extracted!")
            st.json(data)

            clean = lambda v: str(v).replace("|", "/")
            row = f"| {clean(data.get('name', ''))} | {clean(data.get('client_name', ''))} | {clean(data.get('payment', ''))} |\n"

            if not os.path.exists("log.md"):
                with open("log.md", "w", encoding="utf-8") as f:
                    f.write("| Name | Client name | Payment |\n|---|---|---|\n")
            with open("log.md", "a", encoding="utf-8") as f:
                f.write(row)

if os.path.exists("log.md"):
    st.subheader("Log")
    with open("log.md", encoding="utf-8") as f:
        st.markdown(f.read())