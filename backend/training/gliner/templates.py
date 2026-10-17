"""Sentence templates, one parallel set per language.

Template ``i`` says the same thing in English, Urdu and Roman Urdu, so the
held-out templates are unseen in every language, not merely in one. They are
the kinds of text FinBot masks: certificate lines, statement narrations,
letters and the questions users type. Some hold no identifier at all, so the
model also learns what not to mask: amounts, dates, references, employee
numbers and employer names.

Placeholders marked as entities are labelled; the others are context.
"""

from __future__ import annotations

EN = (
    "My name is {name} and my CNIC is {cnic}.",
    "Employee: {name} | CNIC: {cnic} | NTN: {ntn}",
    "Please credit the salary of {name} to account {iban}.",
    "For queries contact {name} at {phone} or {email}.",
    "Certified that {name}, holder of CNIC No. {cnic}, is employed with {employer}"
    " as {designation}.",
    "Taxpayer {name} (NTN {ntn}) filed the return for tax year {year}.",
    "Correspondence address: {address}.",
    "IBAN {iban} belongs to {name}, residing at {address}.",
    "Salary of Rs. {amount} for {month} was transferred on {date}. Ref {ref}.",
    "{employer} deducted Rs. {amount} as income tax from employee no. {emp_no}.",
    "Dear {name}, your refund of Rs. {amount} will be sent to {iban}.",
    "Send the signed certificate to {email} before {date}.",
    "Mobile: {phone}  Email: {email}",
    "I am {name}, NTN {ntn}. How much tax do I owe on Rs. {amount}?",
    "The account holder {name} can be reached on {phone}.",
    "CNIC {cnic} was verified against the record of {name}.",
    "Statement period {date} to {date2}; account title {name}; IBAN {iban}.",
    "Funds transfer from {name} received on {date}, reference {ref}.",
    "Registered office: {address}. NTN of the employer: {ntn}.",
    "Signed by {name}, {designation}, {employer}.",
    "Total gross salary Rs. {amount}; tax deducted Rs. {amount2}; tax year {year}.",
    "Please update my number to {phone} and my address to {address}.",
    "Employee number {emp_no} belongs to {name}.",
    "Contact: {email}",
    "Name: {name}  Address: {address}  Phone: {phone}",
    "The certificate was issued to {name} of {address} on {date}.",
    "Please courier the documents to {name}, {address}.",
    "{name} paid Rs. {amount} from account {iban} on {date}.",
    "NTN {ntn} and CNIC {cnic} are registered to {name}.",
    "Call {phone} to confirm the transfer of Rs. {amount}.",
)

UR = (
    "میرا نام {name} ہے اور میرا شناختی کارڈ نمبر {cnic} ہے۔",
    "ملازم: {name} | شناختی کارڈ: {cnic} | این ٹی این: {ntn}",
    "براہ کرم {name} کی تنخواہ اکاؤنٹ {iban} میں جمع کریں۔",
    "مزید معلومات کے لیے {name} سے {phone} یا {email} پر رابطہ کریں۔",
    "تصدیق کی جاتی ہے کہ {name}، شناختی کارڈ نمبر {cnic}،"
    " {employer} میں {designation} کے عہدے پر فائز ہیں۔",
    "ٹیکس دہندہ {name} (این ٹی این {ntn}) نے ٹیکس سال {year} کا گوشوارہ جمع کرایا۔",
    "خط و کتابت کا پتہ: {address}",
    "آئی بی اے این {iban} {name} کا ہے جو {address} میں رہائش پذیر ہیں۔",
    "{month} کی تنخواہ {amount} روپے {date} کو منتقل کی گئی۔ حوالہ {ref}",
    "{employer} نے ملازم نمبر {emp_no} سے {amount} روپے انکم ٹیکس کاٹا۔",
    "محترم {name}، آپ کا {amount} روپے کا ریفنڈ {iban} میں بھیجا جائے گا۔",
    "دستخط شدہ سرٹیفکیٹ {date} سے پہلے {email} پر بھیجیں۔",
    "موبائل: {phone} ای میل: {email}",
    "میں {name} ہوں، میرا این ٹی این {ntn} ہے۔ {amount} روپے پر کتنا ٹیکس بنتا ہے؟",
    "اکاؤنٹ ہولڈر {name} سے {phone} پر رابطہ کیا جا سکتا ہے۔",
    "شناختی کارڈ نمبر {cnic} کی تصدیق {name} کے ریکارڈ سے کی گئی۔",
    "اکاؤنٹ کا عنوان {name}؛ آئی بی اے این {iban}؛ مدت {date} تا {date2}",
    "{name} کی طرف سے {date} کو رقم موصول ہوئی، حوالہ {ref}",
    "رجسٹرڈ دفتر: {address}۔ آجر کا این ٹی این: {ntn}",
    "دستخط: {name}، {designation}، {employer}",
    "کل تنخواہ {amount} روپے؛ کٹوتی شدہ ٹیکس {amount2} روپے؛ ٹیکس سال {year}",
    "براہ کرم میرا نمبر {phone} اور پتہ {address} کر دیں۔",
    "ملازم نمبر {emp_no} {name} کا ہے۔",
    "رابطہ: {email}",
    "نام: {name} پتہ: {address} فون: {phone}",
    "یہ سرٹیفکیٹ {date} کو {address} کے رہائشی {name} کو جاری کیا گیا۔",
    "براہ کرم کاغذات {name}، {address} کو بھیج دیں۔",
    "{name} نے {date} کو اکاؤنٹ {iban} سے {amount} روپے ادا کیے۔",
    "این ٹی این {ntn} اور شناختی کارڈ {cnic} {name} کے نام پر رجسٹرڈ ہیں۔",
    "{amount} روپے کی منتقلی کی تصدیق کے لیے {phone} پر کال کریں۔",
)

ROMAN_UR = (
    "Mera naam {name} hai aur mera CNIC {cnic} hai.",
    "Mulazim: {name} | Shanakhti card: {cnic} | NTN: {ntn}",
    "Meharbani kar ke {name} ki tankhwah account {iban} mein jama karein.",
    "Maloomat ke liye {name} se {phone} ya {email} par rabta karein.",
    "Tasdeeq ki jati hai ke {name}, CNIC number {cnic}, {employer} mein {designation} hain.",
    "Taxpayer {name} (NTN {ntn}) ne tax saal {year} ka return jama karwaya.",
    "Khat o kitabat ka pata: {address}",
    "IBAN {iban} {name} ka hai jo {address} mein rehte hain.",
    "{month} ki tankhwah Rs. {amount} {date} ko transfer hui. Hawala {ref}",
    "{employer} ne mulazim number {emp_no} se Rs. {amount} income tax kata.",
    "Janab {name}, aap ka Rs. {amount} ka refund {iban} mein bheja jaye ga.",
    "Dastakhat shuda certificate {date} se pehle {email} par bhejein.",
    "Mobile: {phone} Email: {email}",
    "Main {name} hoon, mera NTN {ntn} hai. Rs. {amount} par kitna tax banta hai?",
    "Account holder {name} se {phone} par rabta ho sakta hai.",
    "CNIC {cnic} ki tasdeeq {name} ke record se ki gayi.",
    "Account title {name}; IBAN {iban}; muddat {date} se {date2}",
    "{name} ki taraf se {date} ko raqam mili, hawala {ref}",
    "Registered daftar: {address}. Employer ka NTN: {ntn}",
    "Dastakhat: {name}, {designation}, {employer}",
    "Kul tankhwah Rs. {amount}; tax katoti Rs. {amount2}; tax saal {year}",
    "Meharbani kar ke mera number {phone} aur pata {address} kar dein.",
    "Mulazim number {emp_no} {name} ka hai.",
    "Rabta: {email}",
    "Naam: {name} Pata: {address} Phone: {phone}",
    "Yeh certificate {date} ko {address} ke rehne wale {name} ko jari kiya gaya.",
    "Meharbani kar ke kaghzaat {name}, {address} ko bhej dein.",
    "{name} ne {date} ko account {iban} se Rs. {amount} ada kiye.",
    "NTN {ntn} aur CNIC {cnic} {name} ke naam par registered hain.",
    "Rs. {amount} ki muntaqili ki tasdeeq ke liye {phone} par call karein.",
)

TEMPLATES = {"EN": EN, "UR": UR, "ROMAN_UR": ROMAN_UR}

# Which template numbers each split may use; disjoint, and each split holds every
# entity kind. The held-out test templates are never trained on in any language.
TEST_TEMPLATES = (3, 7, 8, 13, 15, 18)
VALIDATION_TEMPLATES = (0, 5, 11, 16, 21)
TRAIN_TEMPLATES = tuple(i for i in range(len(EN)) if i not in TEST_TEMPLATES + VALIDATION_TEMPLATES)
