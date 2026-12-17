# Test log

Run on: 2026-12-17 06:15

## A. Offline tests (Python only, no API)

**21/21 passed**

| ID | Test | Result | Detail |
|---|---|---|---|
| K1 | URGENT keyword check: A live wire is hanging across the road | PASS | expected urgent=True, got True |
| K2 | URGENT keyword check: Open manhole without a cover on the main road | PASS | expected urgent=True, got True |
| K3 | URGENT keyword check: Fallen electric wire in the waterlogged street | PASS | expected urgent=True, got True |
| K4 | URGENT keyword check: Strong gas leak smell near the godown | PASS | expected urgent=True, got True |
| K5 | URGENT keyword check: Wall has collapsed onto the street | PASS | expected urgent=True, got True |
| K6 | URGENT keyword check: மின்கம்பி அறுந்து தெருவில் கிடக்கிறது, உயிருக்கு ஆபத்து | PASS | expected urgent=True, got True |
| K7 | URGENT keyword check: சாலையில் மூடி இல்லாத பாதாள சாக்கடை உள்ளது | PASS | expected urgent=True, got True |
| K8 | URGENT keyword check: बिजली का तार टूटकर सड़क पर गिरा है, जान को खतरा है | PASS | expected urgent=True, got True |
| K9 | URGENT keyword check: सड़क पर मैनहोल खुला है | PASS | expected urgent=True, got True |
| K10 | URGENT keyword check: Street la live wire katti kedakku, kids ku romba danger | PASS | expected urgent=True, got True |
| K11 | URGENT keyword check: No water supply in our street for three days | PASS | expected urgent=False, got False |
| K12 | URGENT keyword check: Large pothole on the road near the school | PASS | expected urgent=False, got False |
| K13 | URGENT keyword check: Street lights have not been working for a week | PASS | expected urgent=False, got False |
| K14 | URGENT keyword check: தெரு விளக்குகள் ஒரு வாரமாக எரியவில்லை | PASS | expected urgent=False, got False |
| K15 | URGENT keyword check: स्ट्रीट लाइट एक हफ्ते से बंद है | PASS | expected urgent=False, got False |
| P1 | PII removed: My name is Ramesh Kumar, please call 98765 43210 | PASS | result: My name is [NAME], please call [PHONE] |
| P2 | PII removed: Mrs. Lakshmi Devi here, contact 9876501234 | PASS | result: [NAME] here, contact [PHONE] |
| P3 | PII removed: Write to ravi.k@example.com about the drain | PASS | result: Write to [EMAIL] about the drain |
| P4 | PII removed: என் பெயர் முருகன், தொடர்பு எண் 9876512345 | PASS | result: என் பெயர் [NAME], தொடர்பு எண் [PHONE] |
| P5 | PII removed: मेरा नाम सुरेश शर्मा है, फोन 9876523456 | PASS | result: मेरा नाम [NAME] है, फोन [PHONE] |
| P6 | Ward number / days / date are kept | PASS | result: I am Resident of Ward 5. No water for 3 days since 12-11-2026 |

## B. AI tests (Groq)

**NOT RUN** (--offline was used). Run `python run_tests.py` with your key to fill this section with real PASS/FAIL results and the prompt v1 vs v2 comparison.

Planned inputs (16): A1, A2, A3, A4, A5, A6, A7, A8, A9, A10, A11, A12, A13, A14, A15, A16

## Notes

- Test data is synthetic. No real personal data was used.
- A test only passes if the AI answered (rows that fell back to keywords count as FAIL).
