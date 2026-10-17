"""Invented values the templates are filled with (SRS 3.5: no real taxpayer data).

Names are common Pakistani given names and family names, combined at random,
in Latin and Urdu script. Each pool is split: training draws from the first
part, validation and test from the rest, so the held-out set also measures
names the model has never seen.

Identifiers are built so that none can belong to anyone (see ``values.py``).
"""

from __future__ import annotations

# (Latin, Urdu) pairs.
GIVEN_NAMES = (
    ("Areeb", "عریب"),
    ("Ahmed", "احمد"),
    ("Bilal", "بلال"),
    ("Usman", "عثمان"),
    ("Hamza", "حمزہ"),
    ("Faisal", "فیصل"),
    ("Imran", "عمران"),
    ("Kashif", "کاشف"),
    ("Naveed", "نوید"),
    ("Saad", "سعد"),
    ("Tariq", "طارق"),
    ("Zeeshan", "ذیشان"),
    ("Ayesha", "عائشہ"),
    ("Fatima", "فاطمہ"),
    ("Sana", "ثنا"),
    ("Hina", "حنا"),
    ("Maryam", "مریم"),
    ("Zainab", "زینب"),
    ("Amna", "آمنہ"),
    ("Sadia", "سعدیہ"),
    ("Hassan", "حسن"),
    ("Junaid", "جنید"),
    ("Waqas", "وقاص"),
    ("Rizwan", "رضوان"),
    ("Nimra", "نمرہ"),
    ("Rabia", "رابعہ"),
    ("Hira", "حرا"),
    ("Saima", "صائمہ"),
    ("Adnan", "عدنان"),
    ("Farhan", "فرحان"),
)
FAMILY_NAMES = (
    ("Khan", "خان"),
    ("Malik", "ملک"),
    ("Qureshi", "قریشی"),
    ("Sheikh", "شیخ"),
    ("Chaudhry", "چوہدری"),
    ("Butt", "بٹ"),
    ("Raza", "رضا"),
    ("Iqbal", "اقبال"),
    ("Akhtar", "اختر"),
    ("Siddiqui", "صدیقی"),
    ("Hashmi", "ہاشمی"),
    ("Mirza", "مرزا"),
    ("Abbasi", "عباسی"),
    ("Javed", "جاوید"),
    ("Nawaz", "نواز"),
    ("Khokhar", "کھوکھر"),
    ("Bhatti", "بھٹی"),
    ("Rana", "رانا"),
    ("Awan", "اعوان"),
    ("Gondal", "گوندل"),
)
LOCALITIES = (
    ("Model Town", "ماڈل ٹاؤن"),
    ("Gulberg", "گلبرگ"),
    ("Satellite Town", "سیٹلائٹ ٹاؤن"),
    ("Johar Town", "جوہر ٹاؤن"),
    ("Civil Lines", "سول لائنز"),
    ("Peoples Colony", "پیپلز کالونی"),
    ("Iqbal Town", "اقبال ٹاؤن"),
    ("Garden Town", "گارڈن ٹاؤن"),
)
CITIES = (
    ("Lahore", "لاہور"),
    ("Karachi", "کراچی"),
    ("Islamabad", "اسلام آباد"),
    ("Faisalabad", "فیصل آباد"),
    ("Multan", "ملتان"),
    ("Rawalpindi", "راولپنڈی"),
    ("Peshawar", "پشاور"),
    ("Chiniot", "چنیوٹ"),
)
EMPLOYERS = (
    ("Zarnab Textile Mills (Private) Limited", "زرناب ٹیکسٹائل ملز"),
    ("Kohsaar Cement Works Limited", "کوہسار سیمنٹ ورکس"),
    ("Rawalgarh Software House (Pvt.) Ltd.", "راولگڑھ سافٹ ویئر ہاؤس"),
    ("Indravati Foods Limited", "اندراوتی فوڈز"),
    ("Margalgah Pharmaceuticals (Private) Limited", "مارگلگاہ فارماسیوٹیکلز"),
    ("Chenabpur Logistics Limited", "چناب پور لاجسٹکس"),
)
DESIGNATIONS = (
    ("Senior Quality Analyst", "سینئر کوالٹی اینالسٹ"),
    ("Accounts Officer", "اکاؤنٹس آفیسر"),
    ("Software Engineer", "سافٹ ویئر انجینئر"),
    ("Sales Manager", "سیلز منیجر"),
    ("Lecturer", "لیکچرار"),
    ("Store Keeper", "اسٹور کیپر"),
)
MONTHS = (
    ("July", "جولائی"),
    ("August", "اگست"),
    ("September", "ستمبر"),
    ("October", "اکتوبر"),
    ("November", "نومبر"),
    ("December", "دسمبر"),
    ("January", "جنوری"),
    ("February", "فروری"),
    ("March", "مارچ"),
    ("April", "اپریل"),
    ("May", "مئی"),
    ("June", "جون"),
)
EMAIL_DOMAINS = ("example.test", "mail.test", "finbot.test")
# Fraction of each name pool reserved for training; the rest is held out.
TRAIN_SHARE = 0.8


def split_pool(pool: tuple[tuple[str, str], ...], *, held_out: bool) -> tuple[tuple[str, str], ...]:
    """The training part of a pool, or its held-out remainder."""
    cut = round(len(pool) * TRAIN_SHARE)
    return pool[cut:] if held_out else pool[:cut]
