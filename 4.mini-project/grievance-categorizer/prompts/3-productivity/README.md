From: P.Nikhitha, nikhithanaidu597@gmail.com
To: Mr. Dineshkumar, Dineshkumar12@gmail.com
Date: 19 December 2026
Subject: Submission of Generative AI Mini-Project AI-40: Public Grievance Categorizer
Attachment: I have attached a PDF with screenshots of a successful full run, in case the daily request limit is reached during evaluation.
Dear Sir,

Please find my submission for Generative AI Mini-Project AI-40: Public Grievance Categorizer.

Links
- GitHub repository: https://github.com/Nikhitha310806/My-ai-portfolio-template--44110579/tree/main/4.mini-project/grievance-categorizer
- Live app (Streamlit Community Cloud): https://my-ai-portfolio-template--44110579-kpjzfrxp6utjhnxtgqddmf.streamlit.app/

What the app does
Officials upload a grievances CSV (English / Tamil / Hindi) and the app:
- validates the file and shows clear errors for an empty or wrong file;
- computes complaints per ward and category, and open-case ageing, using pandas;
- classifies each complaint into Water, Roads, Sanitation, Electricity or Others and routes it to the responsible department;
- translates non-English complaints into English summaries;
- marks any complaint mentioning danger to life (for example live wire, open manhole) as URGENT, using a Python keyword check combined with the AI flag, where either one triggers URGENT;
- shows a ward x category heatmap, an ageing table and the routed complaint list;
- generates a weekly hotspot report that can be downloaded.

Technical details
- Stack: Streamlit, Groq API, pandas
- Model used: openai/gpt-oss-20b (via Groq API)
- Dataset: 180 synthetic rows (data/grievances.csv), generated with generate_sample_data.py; no real personal data
- All counts, totals, averages and filters are computed with pandas, not by the LLM
- The API key is read from Streamlit Secrets or a local .env file; no key is committed to the repository

Testing and improvement
- Offline tests: 21 of 21 passed (run_tests.py --offline)
- Live tests on 16 labelled inputs, including mixed-language and two-department edge cases: v1 16/16, v2 16/16 passed
- One prompt change (edge-case rules block): v1 16/16 vs v2 16/16. It did not help, because v1 already passed every test; I kept v2 as the default because it adds explicit URGENT rules.
- Full details are in test-log.md and the README

Responsible AI
- Names, phone numbers and e-mails are removed before any text is sent to the API (regex-based, best effort)
- - Translation check by a native speaker: pending
- Low-confidence or failed AI results are flagged for manual review

Note
The app uses Groq's free tier, so if the daily request limit is reached it shows a clear message instead of failing. I have attached screenshots of a successful full run in case this happens during evaluation.

Thank you for your time.

Yours sincerely,
P.Nikhitha
B.E. CSE, Sathyabama Institute of Science and Technology
Batch: TIO5
Register No.: 4410579
Phone: 7095456516
Email: nikhithanaidu597@gmail.com
