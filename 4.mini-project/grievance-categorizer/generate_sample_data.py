"""Generate the SYNTHETIC sample dataset data/grievances.csv (180 rows).

All complaints, names and phone numbers are made up - no real personal data.
Run:  python generate_sample_data.py
"""
import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

SEED = 42
N_TOTAL = 180
LAST_DAY = date(2026, 12, 16)
N_WARDS = 12
OUT = Path(__file__).resolve().parent / "data" / "grievances.csv"

CATS = ["Water", "Roads", "Sanitation", "Electricity", "Others"]

EN = {
    "Water": [
        "No drinking water supply in our street for the last three days",
        "Dirty, foul-smelling water is coming from the tap",
        "The main water pipeline has burst and water is flowing onto the road",
        "Water pressure is extremely low in our area every morning",
        "The public water tank is leaking and nobody has repaired it",
        "The water tanker has not arrived despite repeated requests",
    ],
    "Roads": [
        "Large potholes on the road are making it difficult for vehicles to pass",
        "The road is badly damaged after the recent rains",
        "The footpath is broken and pedestrians cannot walk safely",
        "The speed breaker is too high and is damaging many vehicles",
        "Road work was left half-finished and gravel is spread everywhere",
        "The road has not been relaid for years and is full of cracks",
    ],
    "Sanitation": [
        "Garbage has not been collected from our street for two days",
        "The garbage bin is overflowing and stray animals are scattering waste",
        "The drain is blocked and dirty water is flowing onto the street",
        "The public toilet is extremely unclean and has no water",
        "Mosquito menace is very high and fogging has not been done",
        "Sewage is overflowing near the houses and causing a bad smell",
    ],
    "Electricity": [
        "Street lights have not been working for a week",
        "Frequent power cuts happen in our area every evening",
        "The transformer is making a loud noise and the voltage keeps fluctuating",
        "The electricity meter box is damaged and the bill is incorrect",
        "The street light keeps flickering every night",
        "Power supply has been off since morning and no one is responding",
    ],
    "Others": [
        "Unauthorised construction is going on without permission",
        "Stray dogs are a big problem in our street",
        "Playground equipment in the park is broken",
        "Loud music from a function hall is disturbing residents late at night",
        "Shop owners have encroached on the pavement and are blocking the lane",
        "The ward office staff are not responding to our certificate request",
    ],
}
TA = {
    "Water": [
        "எங்கள் தெருவில் மூன்று நாட்களாக குடிநீர் வரவில்லை",
        "குழாயில் அசுத்தமான தண்ணீர் வருகிறது",
        "பிரதான குடிநீர் குழாய் உடைந்து தண்ணீர் வீணாகிறது",
        "தண்ணீர் அழுத்தம் மிகவும் குறைவாக உள்ளது",
        "தண்ணீர் லாரி பலமுறை கேட்டும் வரவில்லை",
    ],
    "Roads": [
        "சாலையில் பெரிய குழிகள் உள்ளன, வாகனங்கள் செல்ல முடியவில்லை",
        "மழைக்குப் பிறகு சாலை மிகவும் சேதமடைந்துள்ளது",
        "நடைபாதை உடைந்து கிடப்பதால் மக்கள் நடக்க முடியவில்லை",
        "சாலைப் பணி பாதியில் நிறுத்தப்பட்டு ஜல்லிக்கற்கள் சிதறிக் கிடக்கின்றன",
        "வேகத்தடை மிக உயரமாக இருப்பதால் வாகனங்கள் சேதமடைகின்றன",
    ],
    "Sanitation": [
        "இரண்டு நாட்களாக குப்பை அள்ளப்படவில்லை",
        "குப்பைத் தொட்டி நிரம்பி வழிகிறது",
        "கழிவுநீர் கால்வாய் அடைத்துக்கொண்டு தெருவில் ஓடுகிறது",
        "பொதுக் கழிப்பறை மிகவும் அசுத்தமாக உள்ளது",
        "கொசுத் தொல்லை அதிகமாக உள்ளது, புகை மருந்து அடிக்கவில்லை",
    ],
    "Electricity": [
        "தெரு விளக்குகள் ஒரு வாரமாக எரியவில்லை",
        "எங்கள் பகுதியில் தினமும் மாலையில் மின்வெட்டு ஏற்படுகிறது",
        "மின்மாற்றியில் இருந்து அதிக சத்தம் வருகிறது",
        "மின் மீட்டர் பழுதடைந்துள்ளது, மின் கட்டணம் தவறாக வந்துள்ளது",
        "காலை முதல் மின்சாரம் இல்லை, யாரும் பதில் சொல்லவில்லை",
    ],
    "Others": [
        "அனுமதியின்றி கட்டிடம் கட்டப்படுகிறது",
        "தெருநாய்த் தொல்லை அதிகமாக உள்ளது",
        "பூங்காவில் விளையாட்டு உபகரணங்கள் உடைந்துள்ளன",
        "கடைக்காரர்கள் நடைபாதையை ஆக்கிரமித்துள்ளனர்",
        "இரவு நேரத்தில் மண்டப இசை சத்தம் மிகவும் தொந்தரவாக உள்ளது",
    ],
}
HI = {
    "Water": [
        "हमारे मोहल्ले में तीन दिनों से पानी की सप्लाई बंद है",
        "नल से गंदा और बदबूदार पानी आ रहा है",
        "मुख्य पाइपलाइन फट गई है और पानी बर्बाद हो रहा है",
        "पानी का दबाव बहुत कम है",
        "बार-बार कहने पर भी पानी का टैंकर नहीं आया",
    ],
    "Roads": [
        "सड़क पर बड़े-बड़े गड्ढे हैं, गाड़ियाँ निकलना मुश्किल है",
        "बारिश के बाद सड़क पूरी तरह टूट गई है",
        "फुटपाथ टूटा हुआ है और लोगों को चलने में परेशानी हो रही है",
        "सड़क का काम अधूरा छोड़ दिया गया है और हर तरफ बजरी फैली है",
        "स्पीड ब्रेकर बहुत ऊँचा है जिससे गाड़ियों को नुकसान हो रहा है",
    ],
    "Sanitation": [
        "दो दिन से कचरा नहीं उठाया गया है",
        "कूड़ेदान भरकर बाहर बह रहा है",
        "नाली जाम हो गई है और गंदा पानी सड़क पर बह रहा है",
        "सार्वजनिक शौचालय बहुत गंदा है",
        "मच्छरों की समस्या बहुत बढ़ गई है, फॉगिंग नहीं हुई",
    ],
    "Electricity": [
        "स्ट्रीट लाइट एक हफ्ते से बंद है",
        "हमारे इलाके में रोज़ शाम को बिजली कटती है",
        "ट्रांसफॉर्मर से तेज़ आवाज़ आ रही है",
        "बिजली का मीटर खराब है और बिल गलत आया है",
        "सुबह से बिजली गुल है और कोई जवाब नहीं दे रहा",
    ],
    "Others": [
        "बिना अनुमति के अवैध निर्माण हो रहा है",
        "आवारा कुत्तों की समस्या बहुत बढ़ गई है",
        "पार्क में झूले टूटे हुए हैं",
        "दुकानदारों ने फुटपाथ पर कब्ज़ा कर लिया है",
        "रात में मैरिज हॉल के तेज़ संगीत से लोग परेशान हैं",
    ],
}
LOC_EN = ["near the bus stop", "opposite the school", "near the temple", "on the main road",
          "in the 3rd cross street", "near the market", "behind the ration shop", "near the park"]
LOC_TA = ["பேருந்து நிறுத்தம் அருகில்", "பள்ளி எதிரில்", "கோயில் அருகில்",
          "பிரதான சாலையில்", "சந்தை அருகில்", "பூங்கா அருகில்"]
LOC_HI = ["बस स्टॉप के पास", "स्कूल के सामने", "मंदिर के पास", "मुख्य सड़क पर", "बाज़ार के पास",
          "पार्क के पास"]

# (text, language label, how many days ago at most, status hint)
URGENT = [
    ("A live wire is hanging low across the road near the school gate and children walk below it", "English"),
    ("Open manhole without a cover on the main road, someone could fall in tonight", "English"),
    ("Electric pole is leaning badly and may fall on the houses at any moment", "English"),
    ("Strong gas leak smell near the cylinder godown, there is a risk to life", "English"),
    ("Wall of the old building has collapsed onto the street and another section is about to fall", "English"),
    ("Transformer caught fire near the apartments", "English"),
    ("Fallen electric wire is lying in the waterlogged street and a child got an electric shock", "English"),
    ("மின்கம்பி அறுந்து தெருவில் கிடக்கிறது, உயிருக்கு ஆபத்து", "Tamil"),
    ("சாலையில் மூடி இல்லாத பாதாள சாக்கடை உள்ளது, குழந்தைகள் விழும் அபாயம்", "Tamil"),
    ("மின்கம்பம் சாய்ந்து விழும் நிலையில் உள்ளது", "Tamil"),
    ("बिजली का तार टूटकर सड़क पर गिरा है, जान को खतरा है", "Hindi"),
    ("सड़क पर मैनहोल खुला है, बच्चों के गिरने का खतरा है", "Hindi"),
    ("पुरानी इमारत की दीवार गिर गई है और बगल की दीवार भी गिरने वाली है", "Hindi"),
    ("Street la live wire katti kedakku, kids ku romba danger", "Tamil"),
    ("Gali mein open manhole hai, koi bhi gir sakta hai, please urgent dekhiye", "Hindi"),
]
MIXED = [
    ("Namma street la 3 days ah water vara illa, please fix pannunga", "Tamil"),
    ("Road la periya pothole irukku, bike la poga mudiyala", "Tamil"),
    ("Kuppai eduthu 2 naal aachu, smell romba bad ah irukku", "Tamil"),
    ("Street light eriyala for a week, night la romba dark ah iruku", "Tamil"),
    ("Hamare area mein paani nahi aa raha for two days, please check", "Hindi"),
    ("Road pe bahut bada pothole hai and nobody is fixing it", "Hindi"),
    ("Kachra nahi uthaya gaya, bahut smell aa rahi hai", "Hindi"),
    ("Light kal raat se gayi hui hai, transformer ka issue lagta hai", "Hindi"),
]
TWO_DEPT = [
    ("Garbage is overflowing near the market and the street light next to it has not worked for a week", "English"),
    ("The road is full of potholes and the water pipeline is leaking onto it", "English"),
    ("The blocked drain has flooded the street and the street lights in the same lane are not working", "English"),
    ("Stray dogs are gathering around the garbage dump on our road", "English"),
    ("குப்பை அள்ளப்படவில்லை, மேலும் தெரு விளக்கும் எரியவில்லை", "Tamil"),
    ("सड़क पर गड्ढे हैं और पानी की पाइपलाइन भी लीक हो रही है", "Hindi"),
]
# synthetic names / numbers on purpose, to test PII removal
PII = [
    ("My name is Ramesh Kumar, please call 98765 43210. Garbage has not been collected from our street for two days", "English"),
    ("Mrs. Lakshmi Devi here. The drain is blocked, contact 9876501234", "English"),
    ("I am Arun Prakash, mobile 98765-11223. Street lights are not working in our lane", "English"),
    ("என் பெயர் முருகன், தொடர்பு எண் 9876512345. தெரு விளக்குகள் எரியவில்லை", "Tamil"),
    ("மெயின் ரோட்டில் பெரிய குழி உள்ளது. தொடர்புக்கு 9876522222", "Tamil"),
    ("मेरा नाम सुरेश शर्मा है, फोन 9876523456। सड़क पर गड्ढे हैं", "Hindi"),
]


def main() -> None:
    rnd = random.Random(SEED)
    specials = ([(t, l, "urgent") for t, l in URGENT] + [(t, l, "mixed") for t, l in MIXED]
                + [(t, l, "two") for t, l in TWO_DEPT] + [(t, l, "pii") for t, l in PII])
    n_regular = N_TOTAL - len(specials)

    hot = {7: "Water", 3: "Roads", 11: "Sanitation", 5: "Electricity"}  # planted hotspots
    base_p = {"Water": 0.24, "Roads": 0.22, "Sanitation": 0.24, "Electricity": 0.18, "Others": 0.12}
    day_offsets = list(range(0, 63))
    day_w = [1 + (62 - o) / 18 if o > 14 else 4.0 for o in day_offsets]   # more recent = busier

    rows = []
    for _ in range(n_regular):
        ward = rnd.choices(range(1, N_WARDS + 1),
                           weights=[2.5 if x in hot else 1 for x in range(1, N_WARDS + 1)])[0]
        w = {c: base_p[c] * (8 if hot.get(ward) == c else 1) for c in CATS}
        cat = rnd.choices(CATS, weights=[w[c] for c in CATS])[0]
        lang = rnd.choices(["English", "Tamil", "Hindi"], weights=[0.42, 0.33, 0.25])[0]
        if lang == "English":
            text = f"{rnd.choice(EN[cat])}, {rnd.choice(LOC_EN)}."
        elif lang == "Tamil":
            text = f"{rnd.choice(LOC_TA)} {rnd.choice(TA[cat])}."
        else:
            text = f"{rnd.choice(LOC_HI)} {rnd.choice(HI[cat])}।"
        rows.append((ward, rnd.choices(day_offsets, weights=day_w)[0], lang, text))

    for text, lang, kind in specials:
        ward = rnd.randint(1, N_WARDS)
        offset = rnd.randint(0, 6) if kind == "urgent" else rnd.randint(0, 40)
        if not text.endswith((".", "।")):
            text += "।" if lang == "Hindi" and kind != "mixed" else "."
        rows.append((ward, offset, lang, text))

    rnd.shuffle(rows)
    records = []
    for ward, offset, lang, text in rows:
        submitted = LAST_DAY - timedelta(days=offset)
        if offset > 45:
            p_closed = 0.75
        elif offset > 20:
            p_closed = 0.5
        elif offset > 7:
            p_closed = 0.3
        else:
            p_closed = 0.1
        is_urgent_text = any(text.startswith(u[0][:25]) for u in URGENT)
        status = "Open" if is_urgent_text or rnd.random() > p_closed else "Closed"
        records.append({"ward": ward, "submitted_on": submitted.isoformat(), "language": lang,
                        "complaint_text": text, "status": status})

    df = pd.DataFrame(records).sort_values(["submitted_on", "ward"]).reset_index(drop=True)
    df.insert(0, "grievance_id", [f"GRV-2026{i + 1:04d}" for i in range(len(df))])
    OUT.parent.mkdir(exist_ok=True)
    df.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"Wrote {len(df)} rows to {OUT}")
    print(df["language"].value_counts().to_dict(), df["status"].value_counts().to_dict())


if __name__ == "__main__":
    main()
