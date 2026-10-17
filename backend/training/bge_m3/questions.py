"""Hand-written questions for each provision, in English, Urdu and Roman Urdu.

Each provision has six question seeds; seed *i* asks the same thing in all
three languages, so a seed held out for testing is unseen in every language.
Seeds 0-3 train, seed 4 validates, seed 5 tests (see ``dataset.SPLITS``).

``{year}`` is filled with a tax year when the dataset is generated. For a
provision whose text changed between years, that year also decides which
version is the right answer.

These were written for training and share no question with the retrieval
evaluation set (tests/fixtures/retrieval/questions.json); a test checks that
no question appears in both.
"""

from __future__ import annotations

Seed = tuple[str, str, str]

SEEDS: dict[str, tuple[Seed, ...]] = {
    "ITO2001-S4": (
        (
            "On what amount is income tax charged each tax year?",
            "ہر ٹیکس سال انکم ٹیکس کس رقم پر لگایا جاتا ہے؟",
            "Har tax saal income tax kis raqam par lagaya jata hai?",
        ),
        (
            "How is the tax I owe computed from my taxable income?",
            "میری قابل ٹیکس آمدنی سے واجب الادا ٹیکس کیسے نکالا جاتا ہے؟",
            "Meri qabil-e-tax aamdani se wajib-ul-ada tax kaise nikala jata hai?",
        ),
        (
            "Are tax credits subtracted after the tax rates are applied?",
            "کیا ٹیکس کی شرحیں لگانے کے بعد ٹیکس کریڈٹ منہا کیے جاتے ہیں؟",
            "Kya tax ki sharahain lagane ke baad tax credit minus kiye jate hain?",
        ),
        (
            "Which part of the First Schedule sets the rates of income tax for tax year {year}?",
            "ٹیکس سال {year} کے لیے انکم ٹیکس کی شرحیں پہلے شیڈول کے کس حصے میں ہیں؟",
            "Tax saal {year} ke liye income tax ki sharahain pehle schedule ke kis hissay mein hain?",
        ),
        (
            "Who has to pay income tax under the Ordinance?",
            "آرڈیننس کے تحت انکم ٹیکس کس کو ادا کرنا ہوتا ہے؟",
            "Ordinance ke tehat income tax kis ko ada karna hota hai?",
        ),
        (
            "What is the basic charge of income tax on a person with taxable income?",
            "قابل ٹیکس آمدنی رکھنے والے شخص پر انکم ٹیکس کا بنیادی اطلاق کیا ہے؟",
            "Qabil-e-tax aamdani rakhne wale shakhs par income tax ka bunyadi itlaq kya hai?",
        ),
    ),
    "ITO2001-S4AB": (
        (
            "Is there an extra surcharge on income tax for very high earners in tax year {year}?",
            "کیا ٹیکس سال {year} میں بہت زیادہ کمانے والوں پر انکم ٹیکس کے اوپر اضافی سرچارج ہے؟",
            "Kya tax saal {year} mein bohat zyada kamane walon par income tax ke upar izafi surcharge hai?",
        ),
        (
            "What percentage surcharge applies above ten million rupees of taxable income in {year}?",
            "سال {year} میں ایک کروڑ روپے سے زیادہ قابل ٹیکس آمدنی پر کتنے فیصد سرچارج ہے؟",
            "Saal {year} mein ek crore rupay se zyada qabil-e-tax aamdani par kitne feesad surcharge hai?",
        ),
        (
            "Do salaried employees earning over one crore pay surcharge in tax year {year}?",
            "کیا ٹیکس سال {year} میں ایک کروڑ سے زیادہ کمانے والے ملازمین سرچارج دیتے ہیں؟",
            "Kya tax saal {year} mein ek crore se zyada kamane wale mulazimeen surcharge dete hain?",
        ),
        (
            "Is the surcharge for salaried people different from business people in {year}?",
            "کیا سال {year} میں تنخواہ دار اور کاروباری لوگوں کا سرچارج مختلف ہے؟",
            "Kya saal {year} mein tankhwah daar aur karobari logon ka surcharge mukhtalif hai?",
        ),
        (
            "How is the surcharge worked out on the income tax of a high-income individual in {year}?",
            "سال {year} میں زیادہ آمدنی والے فرد کے انکم ٹیکس پر سرچارج کیسے حساب ہوتا ہے؟",
            "Saal {year} mein zyada aamdani wale fard ke income tax par surcharge kaise hisaab hota hai?",
        ),
        (
            "Above what income does an association of persons pay surcharge in tax year {year}?",
            "ٹیکس سال {year} میں ایسوسی ایشن آف پرسنز کس آمدنی سے اوپر سرچارج دیتی ہے؟",
            "Tax saal {year} mein association of persons kis aamdani se upar surcharge deti hai?",
        ),
    ),
    "ITO2001-S9": (
        (
            "What is the definition of taxable income?",
            "قابل ٹیکس آمدنی کی تعریف کیا ہے؟",
            "Qabil-e-tax aamdani ki tareef kya hai?",
        ),
        (
            "Can deductible allowances reduce my taxable income below zero?",
            "کیا قابل کٹوتی الاؤنس میری قابل ٹیکس آمدنی کو صفر سے کم کر سکتے ہیں؟",
            "Kya qabil-e-katauti allowance meri qabil-e-tax aamdani ko sifar se kam kar sakte hain?",
        ),
        (
            "Is taxable income my total income minus deductible allowances?",
            "کیا قابل ٹیکس آمدنی میری کل آمدنی میں سے قابل کٹوتی الاؤنس نکال کر ہوتی ہے؟",
            "Kya qabil-e-tax aamdani meri kul aamdani mein se qabil-e-katauti allowance nikal kar hoti hai?",
        ),
        (
            "Which income is income tax actually charged on?",
            "انکم ٹیکس اصل میں کس آمدنی پر لگتا ہے؟",
            "Income tax asal mein kis aamdani par lagta hai?",
        ),
        (
            "How do I get from total income to taxable income?",
            "میں کل آمدنی سے قابل ٹیکس آمدنی تک کیسے پہنچوں؟",
            "Main kul aamdani se qabil-e-tax aamdani tak kaise pohanchun?",
        ),
        (
            "What reduces total income when working out taxable income?",
            "قابل ٹیکس آمدنی نکالتے وقت کل آمدنی میں کیا کمی کی جاتی ہے؟",
            "Qabil-e-tax aamdani nikalte waqt kul aamdani mein kya kami ki jati hai?",
        ),
    ),
    "ITO2001-S10": (
        (
            "What does a person's total income consist of?",
            "کسی شخص کی کل آمدنی میں کیا شامل ہوتا ہے؟",
            "Kisi shakhs ki kul aamdani mein kya shamil hota hai?",
        ),
        (
            "Is exempt income counted in total income?",
            "کیا مستثنیٰ آمدنی کل آمدنی میں شمار ہوتی ہے؟",
            "Kya mustasna aamdani kul aamdani mein shumaar hoti hai?",
        ),
        (
            "Is total income the sum of income under all the heads?",
            "کیا کل آمدنی تمام مدات کی آمدنی کا مجموعہ ہے؟",
            "Kya kul aamdani tamam maddaat ki aamdani ka majmua hai?",
        ),
        (
            "How is total income defined in the Income Tax Ordinance?",
            "انکم ٹیکس آرڈیننس میں کل آمدنی کی تعریف کیسے کی گئی ہے؟",
            "Income Tax Ordinance mein kul aamdani ki tareef kaise ki gayi hai?",
        ),
        (
            "Do I add up income from every head to find my total income?",
            "کیا میں اپنی کل آمدنی معلوم کرنے کے لیے ہر مد کی آمدنی جمع کروں؟",
            "Kya main apni kul aamdani maloom karne ke liye har madd ki aamdani jama karun?",
        ),
        (
            "What two parts make up total income for a tax year?",
            "ٹیکس سال کی کل آمدنی کن دو حصوں پر مشتمل ہوتی ہے؟",
            "Tax saal ki kul aamdani kin do hisson par mushtamil hoti hai?",
        ),
    ),
    "ITO2001-S11": (
        (
            "What are the heads of income?",
            "آمدنی کی مدات کون سی ہیں؟",
            "Aamdani ki maddaat kaun si hain?",
        ),
        (
            "Under which head is salary income classified?",
            "تنخواہ کی آمدنی کس مد میں آتی ہے؟",
            "Tankhwah ki aamdani kis madd mein aati hai?",
        ),
        (
            "Is rent from a house income from property or from other sources?",
            "کیا مکان کا کرایہ جائیداد سے آمدنی ہے یا دیگر ذرائع سے؟",
            "Kya makan ka kiraya jaidad se aamdani hai ya deegar zaraye se?",
        ),
        (
            "How many heads of income does the Ordinance have?",
            "آرڈیننس میں آمدنی کی کتنی مدات ہیں؟",
            "Ordinance mein aamdani ki kitni maddaat hain?",
        ),
        (
            "How is all income classified for working out total income?",
            "کل آمدنی کے حساب کے لیے تمام آمدنی کی درجہ بندی کیسے ہوتی ہے؟",
            "Kul aamdani ke hisaab ke liye tamam aamdani ki darja bandi kaise hoti hai?",
        ),
        (
            "Are capital gains a separate head of income?",
            "کیا سرمائے کا منافع آمدنی کی الگ مد ہے؟",
            "Kya sarmaye ka munafa aamdani ki alag madd hai?",
        ),
    ),
    "ITO2001-S12": (
        (
            "What counts as salary for income tax purposes?",
            "انکم ٹیکس کے لیے تنخواہ میں کیا کچھ شامل ہوتا ہے؟",
            "Income tax ke liye tankhwah mein kya kuch shamil hota hai?",
        ),
        (
            "Is a bonus or commission from my employer taxed as salary?",
            "کیا آجر کی طرف سے بونس یا کمیشن تنخواہ کے طور پر ٹیکس ہوتا ہے؟",
            "Kya employer ki taraf se bonus ya commission tankhwah ke taur par tax hota hai?",
        ),
        (
            "Is my travel or utilities allowance part of my salary?",
            "کیا میرا سفری یا یوٹیلیٹی الاؤنس میری تنخواہ کا حصہ ہے؟",
            "Kya mera safri ya utility allowance meri tankhwah ka hissa hai?",
        ),
        (
            "Is leave encashment chargeable to tax under the head salary?",
            "کیا چھٹیوں کے بدلے رقم تنخواہ کی مد میں قابل ٹیکس ہے؟",
            "Kya chhutiyon ke badle raqam tankhwah ki madd mein qabil-e-tax hai?",
        ),
        (
            "Is gratuity received from my job treated as salary?",
            "کیا ملازمت سے ملنے والی گریجویٹی تنخواہ سمجھی جاتی ہے؟",
            "Kya mulazmat se milne wali gratuity tankhwah samjhi jati hai?",
        ),
        (
            "Does an allowance I spend only on my official duties count as salary?",
            "کیا وہ الاؤنس جو میں صرف سرکاری فرائض پر خرچ کرتا ہوں تنخواہ میں شمار ہوتا ہے؟",
            "Kya woh allowance jo main sirf sarkari faraiz par kharch karta hun tankhwah mein shumaar hota hai?",
        ),
    ),
    "ITO2001-S13": (
        (
            "How are perquisites from my employer valued for tax?",
            "آجر کی طرف سے ملنے والی مراعات کی ٹیکس کے لیے قیمت کیسے لگتی ہے؟",
            "Employer ki taraf se milne wali muraat ki tax ke liye qeemat kaise lagti hai?",
        ),
        (
            "Is the value of a company car added to my taxable salary?",
            "کیا کمپنی کی گاڑی کی قیمت میری قابل ٹیکس تنخواہ میں شامل کی جاتی ہے؟",
            "Kya company ki gari ki qeemat meri qabil-e-tax tankhwah mein shamil ki jati hai?",
        ),
        (
            "My employer pays for a housekeeper; is that taxable to me?",
            "میرا آجر گھریلو ملازم کی تنخواہ دیتا ہے؛ کیا یہ میرے لیے قابل ٹیکس ہے؟",
            "Mera employer gharelu mulazim ki tankhwah deta hai; kya yeh mere liye qabil-e-tax hai?",
        ),
        (
            "Are benefits in kind from an employer taxed as part of salary?",
            "کیا آجر کی طرف سے جنس کی صورت میں فوائد تنخواہ کے حصے کے طور پر ٹیکس ہوتے ہیں؟",
            "Kya employer ki taraf se jins ki soorat mein fawaid tankhwah ke hissay ke taur par tax hote hain?",
        ),
        (
            "Which rules decide the value of a perquisite included in salary?",
            "تنخواہ میں شامل مراعات کی قیمت کون سے قواعد طے کرتے ہیں؟",
            "Tankhwah mein shamil muraat ki qeemat kaun se qawaid tay karte hain?",
        ),
        (
            "Is a driver provided by my employer counted in my income?",
            "کیا آجر کی طرف سے دیا گیا ڈرائیور میری آمدنی میں شمار ہوتا ہے؟",
            "Kya employer ki taraf se diya gaya driver meri aamdani mein shumaar hota hai?",
        ),
    ),
    "ITO2001-S61": (
        (
            "Can I claim a tax credit for donating to a university?",
            "کیا یونیورسٹی کو عطیہ دینے پر میں ٹیکس کریڈٹ لے سکتا ہوں؟",
            "Kya university ko atiya dene par main tax credit le sakta hun?",
        ),
        (
            "Are charitable donations to a non-profit organization eligible for a tax credit?",
            "کیا غیر منافع بخش ادارے کو خیراتی عطیات ٹیکس کریڈٹ کے اہل ہیں؟",
            "Kya ghair munafa bakhsh idaray ko khairati atiyat tax credit ke ahl hain?",
        ),
        (
            "Does giving property as a donation give a tax credit?",
            "کیا جائیداد عطیہ کرنے پر ٹیکس کریڈٹ ملتا ہے؟",
            "Kya jaidad atiya karne par tax credit milta hai?",
        ),
        (
            "Which institutions can I donate to and get a tax credit?",
            "کن اداروں کو عطیہ دینے پر مجھے ٹیکس کریڈٹ مل سکتا ہے؟",
            "Kin idaron ko atiya dene par mujhe tax credit mil sakta hai?",
        ),
        (
            "Is there a tax credit for a donation to a relief fund?",
            "کیا امدادی فنڈ کو عطیہ دینے پر ٹیکس کریڈٹ ہے؟",
            "Kya imdadi fund ko atiya dene par tax credit hai?",
        ),
        (
            "Will my charity contributions lower the tax I pay?",
            "کیا میرے خیراتی عطیات میرا ادا کیا جانے والا ٹیکس کم کریں گے؟",
            "Kya mere khairati atiyat mera ada kiya jane wala tax kam karenge?",
        ),
    ),
    "ITO2001-S63": (
        (
            "Do I get a tax credit for paying into a pension fund?",
            "کیا پنشن فنڈ میں رقم جمع کرانے پر مجھے ٹیکس کریڈٹ ملتا ہے؟",
            "Kya pension fund mein raqam jama karane par mujhe tax credit milta hai?",
        ),
        (
            "Can a salaried person claim a credit for the Voluntary Pension System?",
            "کیا تنخواہ دار شخص رضاکارانہ پنشن نظام کے لیے کریڈٹ لے سکتا ہے؟",
            "Kya tankhwah daar shakhs voluntary pension system ke liye credit le sakta hai?",
        ),
        (
            "Who is eligible for the approved pension fund tax credit?",
            "منظور شدہ پنشن فنڈ کے ٹیکس کریڈٹ کا اہل کون ہے؟",
            "Manzoor shuda pension fund ke tax credit ka ahl kaun hai?",
        ),
        (
            "Is a premium paid to an approved pension fund tax deductible?",
            "کیا منظور شدہ پنشن فنڈ کو ادا کیا گیا پریمیم ٹیکس میں کم ہوتا ہے؟",
            "Kya manzoor shuda pension fund ko ada kiya gaya premium tax mein kam hota hai?",
        ),
        (
            "Does saving for retirement in a pension scheme reduce my tax?",
            "کیا پنشن اسکیم میں ریٹائرمنٹ کے لیے بچت میرا ٹیکس کم کرتی ہے؟",
            "Kya pension scheme mein retirement ke liye bachat mera tax kam karti hai?",
        ),
        (
            "Can business people also claim the pension contribution tax credit?",
            "کیا کاروباری لوگ بھی پنشن کی ادائیگی پر ٹیکس کریڈٹ لے سکتے ہیں؟",
            "Kya karobari log bhi pension ki adaigi par tax credit le sakte hain?",
        ),
    ),
    "ITO2001-S74": (
        (
            "What period does a tax year cover?",
            "ٹیکس سال کس مدت پر مشتمل ہوتا ہے؟",
            "Tax saal kis muddat par mushtamil hota hai?",
        ),
        (
            "Does the tax year end on 30 June?",
            "کیا ٹیکس سال 30 جون کو ختم ہوتا ہے؟",
            "Kya tax saal 30 June ko khatam hota hai?",
        ),
        (
            "Which calendar year gives a tax year its name?",
            "کون سا کیلنڈر سال ٹیکس سال کو اس کا نام دیتا ہے؟",
            "Kaun sa calendar saal tax saal ko us ka naam deta hai?",
        ),
        (
            "What is a normal tax year?",
            "عام ٹیکس سال کیا ہوتا ہے؟",
            "Aam tax saal kya hota hai?",
        ),
        (
            "Is tax year {year} the twelve months ending in June {year}?",
            "کیا ٹیکس سال {year} جون {year} میں ختم ہونے والے بارہ مہینے ہیں؟",
            "Kya tax saal {year} June {year} mein khatam hone wale barah mahine hain?",
        ),
        (
            "How long is a tax year and when does it start?",
            "ٹیکس سال کتنا لمبا ہوتا ہے اور کب شروع ہوتا ہے؟",
            "Tax saal kitna lamba hota hai aur kab shuru hota hai?",
        ),
    ),
    "ITO2001-S114": (
        (
            "Do I have to file an income tax return if my income is above the taxable limit?",
            "کیا قابل ٹیکس حد سے زیادہ آمدنی ہونے پر مجھے انکم ٹیکس گوشوارہ جمع کرانا ہوگا؟",
            "Kya qabil-e-tax had se zyada aamdani hone par mujhe income tax return jama karana hoga?",
        ),
        (
            "Must every company file a return of income?",
            "کیا ہر کمپنی کو آمدنی کا گوشوارہ جمع کرانا لازمی ہے؟",
            "Kya har company ko aamdani ka goshwara jama karana lazmi hai?",
        ),
        (
            "Which persons are required to furnish a return for a tax year?",
            "ٹیکس سال کے لیے کن افراد پر گوشوارہ جمع کرانا لازم ہے؟",
            "Tax saal ke liye kin afraad par goshwara jama karana lazim hai?",
        ),
        (
            "Is filing a return compulsory when my income is not taxable?",
            "جب میری آمدنی قابل ٹیکس نہ ہو تو کیا گوشوارہ جمع کرانا لازمی ہے؟",
            "Jab meri aamdani qabil-e-tax na ho to kya goshwara jama karana lazmi hai?",
        ),
        (
            "Who must submit an income tax return in Pakistan?",
            "پاکستان میں انکم ٹیکس گوشوارہ کس کو جمع کرانا چاہیے؟",
            "Pakistan mein income tax return kis ko jama karana chahiye?",
        ),
        (
            "Am I obliged to file a return if I earn more than the exempt amount?",
            "اگر میری کمائی مستثنیٰ رقم سے زیادہ ہو تو کیا گوشوارہ جمع کرانا میری ذمہ داری ہے؟",
            "Agar meri kamai mustasna raqam se zyada ho to kya return jama karana meri zimmedari hai?",
        ),
    ),
    "ITO2001-S118": (
        (
            "By what date must a salaried individual file the return for tax year {year}?",
            "تنخواہ دار فرد کو ٹیکس سال {year} کا گوشوارہ کس تاریخ تک جمع کرانا ہے؟",
            "Tankhwah daar fard ko tax saal {year} ka return kis tareekh tak jama karana hai?",
        ),
        (
            "Must salaried people file their return electronically on the portal?",
            "کیا تنخواہ دار لوگوں کو اپنا گوشوارہ پورٹل پر الیکٹرانک طریقے سے جمع کرانا ہوگا؟",
            "Kya tankhwah daar logon ko apna return portal par electronic tareeqay se jama karana hoga?",
        ),
        (
            "Is 30 September the due date for an individual's income tax return?",
            "کیا 30 ستمبر کسی فرد کے انکم ٹیکس گوشوارے کی آخری تاریخ ہے؟",
            "Kya 30 September kisi fard ke income tax return ki aakhri tareekh hai?",
        ),
        (
            "Does a wealth statement have to go with my return?",
            "کیا میرے گوشوارے کے ساتھ ویلتھ اسٹیٹمنٹ بھی جمع کرانی ہوگی؟",
            "Kya mere return ke saath wealth statement bhi jama karani hogi?",
        ),
        (
            "When is the deadline to submit my tax return after the tax year ends?",
            "ٹیکس سال ختم ہونے کے بعد گوشوارہ جمع کرانے کی آخری تاریخ کب ہے؟",
            "Tax saal khatam hone ke baad return jama karane ki aakhri tareekh kab hai?",
        ),
        (
            "How and by when do I file my return for tax year {year}?",
            "میں ٹیکس سال {year} کا گوشوارہ کیسے اور کب تک جمع کراؤں؟",
            "Main tax saal {year} ka return kaise aur kab tak jama karaun?",
        ),
    ),
    "ITO2001-S149": (
        (
            "How does my employer work out the tax to deduct from my monthly salary?",
            "میرا آجر میری ماہانہ تنخواہ سے کاٹے جانے والے ٹیکس کا حساب کیسے لگاتا ہے؟",
            "Mera employer meri mahana tankhwah se kaate jane wale tax ka hisaab kaise lagata hai?",
        ),
        (
            "Who is responsible for withholding tax on salary?",
            "تنخواہ پر ٹیکس کی کٹوتی کی ذمہ داری کس کی ہے؟",
            "Tankhwah par tax ki katauti ki zimmedari kis ki hai?",
        ),
        (
            "Is tax deducted at source from salary at the average rate?",
            "کیا تنخواہ سے ٹیکس اوسط شرح پر ماخذ پر کاٹا جاتا ہے؟",
            "Kya tankhwah se tax ausat sharah par source par kaata jata hai?",
        ),
        (
            "Can my employer adjust the withholding for my pension fund credit?",
            "کیا میرا آجر پنشن فنڈ کریڈٹ کے لیے کٹوتی میں ردوبدل کر سکتا ہے؟",
            "Kya mera employer pension fund credit ke liye katauti mein adjust kar sakta hai?",
        ),
        (
            "Does my company take income tax out of my pay before paying me?",
            "کیا میری کمپنی مجھے ادائیگی سے پہلے میری تنخواہ میں سے انکم ٹیکس نکال لیتی ہے؟",
            "Kya meri company mujhe adaigi se pehle meri tankhwah mein se income tax nikal leti hai?",
        ),
        (
            "At what point must tax be deducted when salary is paid in tax year {year}?",
            "ٹیکس سال {year} میں تنخواہ ادا کرتے وقت ٹیکس کس مرحلے پر کاٹنا لازم ہے؟",
            "Tax saal {year} mein tankhwah ada karte waqt tax kis marhalay par kaatna lazim hai?",
        ),
    ),
    "ITO2001-S150": (
        (
            "What withholding tax applies to dividends I receive?",
            "مجھے ملنے والے منافع منقسمہ پر کون سا ودہولڈنگ ٹیکس لگتا ہے؟",
            "Mujhe milne wale dividend par kaun sa withholding tax lagta hai?",
        ),
        (
            "Does a company deduct tax from the dividend it pays shareholders?",
            "کیا کمپنی حصص داروں کو ادا کیے گئے منافع منقسمہ سے ٹیکس کاٹتی ہے؟",
            "Kya company shareholders ko ada kiye gaye dividend se tax kaat'ti hai?",
        ),
        (
            "Is tax collected on a dividend paid in specie?",
            "کیا جنس کی صورت میں ادا کیے گئے منافع منقسمہ پر ٹیکس وصول ہوتا ہے؟",
            "Kya jins ki soorat mein ada kiye gaye dividend par tax wasool hota hai?",
        ),
        (
            "Is tax taken from my share dividends before I receive them?",
            "کیا میرے حصص کے منافع سے مجھے ملنے سے پہلے ٹیکس کاٹ لیا جاتا ہے؟",
            "Kya mere shares ke munafa se mujhe milne se pehle tax kaat liya jata hai?",
        ),
        (
            "At which rate is tax deducted on dividend income?",
            "منافع منقسمہ کی آمدنی پر کس شرح سے ٹیکس کاٹا جاتا ہے؟",
            "Dividend ki aamdani par kis sharah se tax kaata jata hai?",
        ),
        (
            "Who deducts the tax on dividends from listed shares?",
            "لسٹڈ حصص کے منافع منقسمہ پر ٹیکس کون کاٹتا ہے؟",
            "Listed shares ke dividend par tax kaun kaat'ta hai?",
        ),
    ),
    "ITO2001-S156": (
        (
            "Is tax deducted when I win a prize on a prize bond?",
            "کیا پرائز بانڈ پر انعام جیتنے پر ٹیکس کاٹا جاتا ہے؟",
            "Kya prize bond par inaam jeetne par tax kaata jata hai?",
        ),
        (
            "Is a prize won in a quiz or a lucky draw taxed?",
            "کیا کوئز یا قرعہ اندازی میں جیتا گیا انعام قابل ٹیکس ہے؟",
            "Kya quiz ya qurra andazi mein jeeta gaya inaam qabil-e-tax hai?",
        ),
        (
            "If I win a car as a prize, is tax collected on its value?",
            "اگر میں انعام میں گاڑی جیتوں تو کیا اس کی قیمت پر ٹیکس وصول ہوگا؟",
            "Agar main inaam mein gari jeetun to kya us ki qeemat par tax wasool hoga?",
        ),
        (
            "Is the tax on lottery winnings a final tax?",
            "کیا لاٹری کی جیت پر ٹیکس حتمی ٹیکس ہے؟",
            "Kya lottery ki jeet par tax hatmi tax hai?",
        ),
        (
            "Do companies deduct tax from prizes in sales promotions?",
            "کیا کمپنیاں فروخت کی تشہیری اسکیموں کے انعامات سے ٹیکس کاٹتی ہیں؟",
            "Kya companiyan sales promotion ke inaamat se tax kaat'ti hain?",
        ),
        (
            "How is tax handled on winnings from a raffle?",
            "ریفل کی جیت پر ٹیکس کا کیا طریقہ ہے؟",
            "Raffle ki jeet par tax ka kya tareeqa hai?",
        ),
    ),
    "ITO2001-S164": (
        (
            "Must the person who deducts my tax give me a certificate?",
            "کیا میرا ٹیکس کاٹنے والا شخص مجھے سرٹیفکیٹ دینے کا پابند ہے؟",
            "Kya mera tax kaatne wala shakhs mujhe certificate dene ka paband hai?",
        ),
        (
            "What proof of withholding tax should I receive?",
            "مجھے ودہولڈنگ ٹیکس کا کیا ثبوت ملنا چاہیے؟",
            "Mujhe withholding tax ka kya saboot milna chahiye?",
        ),
        (
            "Do I get a copy of the CPR for the tax deducted from my payment?",
            "کیا مجھے اپنی ادائیگی سے کاٹے گئے ٹیکس کی سی پی آر کی کاپی ملتی ہے؟",
            "Kya mujhe apni adaigi se kaate gaye tax ki CPR ki copy milti hai?",
        ),
        (
            "When is a withholding tax certificate issued?",
            "ودہولڈنگ ٹیکس سرٹیفکیٹ کب جاری کیا جاتا ہے؟",
            "Withholding tax certificate kab jari kiya jata hai?",
        ),
        (
            "What should a certificate of tax collected or deducted show?",
            "وصول یا کاٹے گئے ٹیکس کے سرٹیفکیٹ میں کیا درج ہونا چاہیے؟",
            "Wasool ya kaate gaye tax ke certificate mein kya darj hona chahiye?",
        ),
        (
            "My bank deducted tax; can I ask it for a deduction certificate?",
            "میرے بینک نے ٹیکس کاٹا ہے؛ کیا میں اس سے کٹوتی کا سرٹیفکیٹ مانگ سکتا ہوں؟",
            "Mere bank ne tax kaata hai; kya main us se katauti ka certificate maang sakta hun?",
        ),
    ),
    "ITO2001-S168": (
        (
            "Is the tax deducted at source treated as tax I have already paid?",
            "کیا ماخذ پر کاٹا گیا ٹیکس میرا پہلے سے ادا کیا گیا ٹیکس سمجھا جاتا ہے؟",
            "Kya source par kaata gaya tax mera pehle se ada kiya gaya tax samjha jata hai?",
        ),
        (
            "Do I get a credit for withholding tax against my tax liability?",
            "کیا مجھے ودہولڈنگ ٹیکس کا اپنی ٹیکس ذمہ داری کے مقابلے میں کریڈٹ ملتا ہے؟",
            "Kya mujhe withholding tax ka apni tax zimmedari ke muqablay mein credit milta hai?",
        ),
        (
            "Is tax withheld from a payment counted as income of the payee?",
            "کیا کسی ادائیگی سے کاٹا گیا ٹیکس وصول کنندہ کی آمدنی میں شمار ہوتا ہے؟",
            "Kya kisi adaigi se kaata gaya tax wasool kunanda ki aamdani mein shumaar hota hai?",
        ),
        (
            "In which tax year is the credit for deducted tax allowed?",
            "کاٹے گئے ٹیکس کا کریڈٹ کس ٹیکس سال میں دیا جاتا ہے؟",
            "Kaate gaye tax ka credit kis tax saal mein diya jata hai?",
        ),
        (
            "Can tax already deducted reduce the tax due on my return?",
            "کیا پہلے سے کاٹا گیا ٹیکس میرے گوشوارے پر واجب ٹیکس کم کر سکتا ہے؟",
            "Kya pehle se kaata gaya tax mere return par wajib tax kam kar sakta hai?",
        ),
        (
            "How is tax collected from me adjusted when I file?",
            "گوشوارہ جمع کراتے وقت مجھ سے وصول کیا گیا ٹیکس کیسے ایڈجسٹ ہوتا ہے؟",
            "Return jama karate waqt mujh se wasool kiya gaya tax kaise adjust hota hai?",
        ),
    ),
    "ITO2001-SCH1-P1-DIV1-CL1": (
        (
            "What are the tax slabs for a non-salaried individual in tax year {year}?",
            "ٹیکس سال {year} میں غیر تنخواہ دار فرد کے لیے ٹیکس سلیب کیا ہیں؟",
            "Tax saal {year} mein ghair tankhwah daar fard ke liye tax slab kya hain?",
        ),
        (
            "How much tax does a shopkeeper pay on his business profit in {year}?",
            "سال {year} میں دکاندار اپنے کاروباری منافع پر کتنا ٹیکس دیتا ہے؟",
            "Saal {year} mein dukandar apne karobari munafa par kitna tax deta hai?",
        ),
        (
            "What rate applies to an association of persons in tax year {year}?",
            "ٹیکس سال {year} میں ایسوسی ایشن آف پرسنز پر کون سی شرح لاگو ہے؟",
            "Tax saal {year} mein association of persons par kaun si sharah lagu hai?",
        ),
        (
            "Is the highest tax rate for business individuals 45 percent?",
            "کیا کاروباری افراد کے لیے سب سے زیادہ ٹیکس کی شرح 45 فیصد ہے؟",
            "Kya karobari afraad ke liye sab se zyada tax ki sharah 45 feesad hai?",
        ),
        (
            "What income tax rates apply to a freelancer who is not on a salary in {year}?",
            "سال {year} میں تنخواہ نہ لینے والے فری لانسر پر انکم ٹیکس کی کون سی شرحیں ہیں؟",
            "Saal {year} mein tankhwah na lene wale freelancer par income tax ki kaun si sharahain hain?",
        ),
        (
            "How is tax computed for an individual earning from a business in tax year {year}?",
            "ٹیکس سال {year} میں کاروبار سے کمانے والے فرد کا ٹیکس کیسے نکلتا ہے؟",
            "Tax saal {year} mein karobar se kamane wale fard ka tax kaise nikalta hai?",
        ),
    ),
    "ITO2001-SCH1-P1-DIV1-CL2": (
        (
            "How much income tax is due on a salary of 2.5 million rupees in tax year {year}?",
            "ٹیکس سال {year} میں 25 لاکھ روپے تنخواہ پر کتنا انکم ٹیکس بنتا ہے؟",
            "Tax saal {year} mein 25 lakh rupay tankhwah par kitna income tax banta hai?",
        ),
        (
            "Up to what salary is there no income tax in {year}?",
            "سال {year} میں کتنی تنخواہ تک کوئی انکم ٹیکس نہیں ہے؟",
            "Saal {year} mein kitni tankhwah tak koi income tax nahi hai?",
        ),
        (
            "What is the salaried tax table for tax year {year}?",
            "ٹیکس سال {year} کے لیے تنخواہ داروں کا ٹیکس جدول کیا ہے؟",
            "Tax saal {year} ke liye tankhwah daaron ka tax table kya hai?",
        ),
        (
            "Which rates apply when more than 75 percent of my income is salary in {year}?",
            "سال {year} میں جب میری 75 فیصد سے زیادہ آمدنی تنخواہ ہو تو کون سی شرحیں لاگو ہوتی ہیں؟",
            "Saal {year} mein jab meri 75 feesad se zyada aamdani tankhwah ho to kaun si sharahain lagu hoti hain?",
        ),
        (
            "What is the top income tax rate for employees in tax year {year}?",
            "ٹیکس سال {year} میں ملازمین کے لیے انکم ٹیکس کی سب سے زیادہ شرح کیا ہے؟",
            "Tax saal {year} mein mulazimeen ke liye income tax ki sab se zyada sharah kya hai?",
        ),
        (
            "Which slab does an annual salary of 4 million fall in for tax year {year}?",
            "ٹیکس سال {year} میں 40 لاکھ سالانہ تنخواہ کس سلیب میں آتی ہے؟",
            "Tax saal {year} mein 40 lakh salana tankhwah kis slab mein aati hai?",
        ),
    ),
}
