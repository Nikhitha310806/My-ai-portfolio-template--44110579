From: P. Nikhitha <nikhithanaidu597@gmail.com>

To: Mr. Dineshkumar <Dineshkumar12@gmail.com>

Date: 19 December 2026

Subject: Submission of Generative AI Mini-Project AI-40: Public Grievance Categorizer

Attachment: Public_Grievance_Categorizer.pdf



Dear Mr. Dineshkumar,


I hope you are doing well. I am pleased to submit my Generative AI mini-project, AI-40: Public Grievance Categorizer, completed under the T.I.M.E. Placement Training Programme.



Problem and Solution

Municipal offices receive hundreds of free-text complaints in several languages. Staff have to read each one, decide which department owns it, spot dangerous cases quickly and find problem areas.

This project reduces that effort. An official uploads a CSV of complaints, and the application classifies each one, routes it to the right department, flags life-threatening cases as URGENT and shows hotspots by ward.



What the Application Does

The application is built with Streamlit, the Groq API and Pandas. After a CSV is uploaded, it:

- Validates the required columns and shows a clear error for a wrong or empty file

- Shows complaints per ward and category, and open-case ageing

- Classifies each complaint into Water, Roads, Sanitation, Electricity or Others and routes it to the responsible department

- Translates Tamil and Hindi complaints into English summaries

- Marks any complaint that mentions danger to life (for example a live wire or an open manhole) as URGENT, whatever the category

- Shows a ward x category heatmap, an ageing table and the routed complaint list

- Generates a weekly hotspot report that can be downloaded



How It Works

1. Pandas reads the CSV and computes all counts, totals, averages and filters. The AI never calculates numbers.

2. Names, phone numbers and e-mails are removed in Python. The Groq model then classifies and translates the complaints in batches. Only the id, language and cleaned text are sent, never the whole CSV.

3. URGENT is decided by two independent checks: a Python keyword check (English, Tamil and Hindi) and the AI flag. Either one triggers URGENT.

4. The weekly report is written by the model using only the numbers computed by pandas.



Project Details

Dataset: 180 synthetic complaints (grievances.csv) in English, Tamil, Hindi and mixed languages. It includes edge cases for testing, such as complaints covering two departments, 15 danger-to-life complaints, and a few with fake names and phone numbers to test redaction.

Model used: openai/gpt-oss-20b (through the Groq API)

API key: stored in Streamlit Secrets, not in the code

Error handling: clear messages for API errors, rate limits, empty results and invalid AI output



Testing and Responsible AI

I ran 21 offline tests (URGENT keywords in English, Tamil and Hindi, and name and phone removal), and all 21 passed. I also ran 16 live AI test inputs, including a mixed-language complaint and a two-department complaint. v1 of the prompt passed 16 of 16 and v2 passed 16 of 16. The full record is in test-log.md.

I made one prompt change (a block of edge-case rules) and re-tested. It did not help, because v1 already passed every test, so there was nothing for v2 to fix. I kept v2 as the default because it adds explicit URGENT rules.

Personal data is removed before any text is sent to the API, and only synthetic data is used. The native-speaker check of the translations is pending; the translations to be reviewed are listed in test-log.md, section D. Low-confidence or failed AI results are flagged for manual review.



Submission Links

GitHub Repository: https://github.com/Nikhitha310806/My-ai-portfolio-template--44110579/tree/main/4.mini-project/grievance-categorizer

Live Application: https://my-ai-portfolio-template--44110579-kpjzfrxp6utjhnxtgqddmf.streamlit.app/


The README in the repository covers the problem and dataset source, the AI workflow and prompts, test results, the prompt improvement and re-test, and the Responsible AI checks. The project presentation is attached as a PDF.

The app uses Groq's free tier, so if the daily request limit is reached it shows a clear message instead of failing. The attached PDF includes screenshots of a successful full run for that case.


Kindly review the submission and let me know if any changes or further information are required.

Thank you for your time and guidance.



Yours sincerely,


P. Nikhitha

Reg. No.: 4410579

B.E. Computer Science and Engineering

Sathyabama Institute of Science and Technology, Chennai

Batch: TIO5

Phone: +91 7095456516
