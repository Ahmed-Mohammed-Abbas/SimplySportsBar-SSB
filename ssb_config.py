# -*- coding: utf-8 -*-
"""SimplySportsBar settings: options, colour themes, palette and the
English / Arabic text of the screens."""
from __future__ import absolute_import, division, print_function

import sys
import time

from Components.config import config, ConfigSubsection, ConfigSelection, ConfigYesNo, \
    ConfigInteger, ConfigText

try:
    from . import ssb_data
    from . import ssb_draw as DRAW
    from .ssb_leagues import STARTER_LEAGUE_SLUGS
except (ImportError, ValueError):
    import ssb_data
    import ssb_draw as DRAW
    from ssb_leagues import STARTER_LEAGUE_SLUGS

PY2 = sys.version_info[0] == 2
VERSION = "1.4.0"
AUTHOR = "reali22"
REPO = "Ahmed-Mohammed-Abbas/SimplySportsBar-SSB"
BRANCH = "main"

# ---------------------------------------------------------------------------
# Language
# ---------------------------------------------------------------------------
LANG = "en"

AR = {
    # sections
    "Matches": u"المباريات", "Behaviour": u"السلوك", "Position and size": u"الموضع والحجم",
    "Style": u"النمط", "Shape": u"الشكل", "Colours": u"الألوان", "Text": u"النص",
    # labels
    "Leagues": u"الدوريات", "Choose leagues": u"اختيار الدوريات",
    "Live matches": u"المباريات المباشرة", "Upcoming matches": u"المباريات القادمة",
    "Finished matches": u"المباريات المنتهية", "Matches from": u"مباريات الفترة",
    "Favourite teams": u"الفرق المفضلة", "Order": u"الترتيب", "Most matches": u"أقصى عدد للمباريات",
    "When there are no matches": u"عند عدم وجود مباريات",
    "Layout": u"التصميم", "Matches shown at once": u"عدد المباريات المعروضة معاً",
    "Next page every": u"الانتقال للصفحة التالية كل", "Team names": u"أسماء الفرق",
    "Team logos": u"شعارات الفرق", "League name and logo": u"اسم الدوري وشعاره",
    "Red cards": u"البطاقات الحمراء", "Flash on goals": u"وميض عند الأهداف",
    "Page counter": u"عداد الصفحات",
    "Arrow keys": u"أزرار الأسهم", "EXIT closes the bar": u"زر EXIT يغلق الشريط",
    "Hide while the channel banner shows": u"إخفاء أثناء ظهور شريط معلومات القناة",
    "Show over menus and other screens": u"الظهور فوق القوائم والشاشات الأخرى",
    "Start with the receiver": u"التشغيل مع تشغيل الجهاز",
    "Check scores every": u"تحديث النتائج كل", "Clock": u"صيغة الوقت",
    "Position": u"الموضع", "Distance from the screen edge": u"المسافة عن حافة الشاشة",
    "Width": u"العرض", "Height": u"الارتفاع",
    "Bar shape": u"شكل الشريط", "Corner size": u"حجم الزوايا", "Border": u"الإطار",
    "Background": u"الخلفية", "Opacity": u"درجة التعتيم", "Accent stripes": u"الخطوط الجانبية",
    "Stripe width": u"عرض الخط", "Lines between matches": u"فواصل بين المباريات",
    "Score box shape": u"شكل مربع النتيجة", "Status badge shape": u"شكل شارة الحالة",
    "Logo backing": u"خلفية الشعار",
    "Colour theme": u"سمة الألوان", "Background top": u"أعلى الخلفية",
    "Background bottom": u"أسفل الخلفية", "Border colour": u"لون الإطار",
    "Stripe colour (left/top)": u"لون الخط (يسار/أعلى)",
    "Stripe colour (right/bottom)": u"لون الخط (يمين/أسفل)",
    "Team names colour": u"لون أسماء الفرق", "League name colour": u"لون اسم الدوري",
    "Score box": u"مربع النتيجة", "Score text": u"نص النتيجة",
    "Live badge": u"شارة المباشر", "Live badge text": u"نص شارة المباشر",
    "Upcoming badge": u"شارة القادمة", "Upcoming badge text": u"نص شارة القادمة",
    "Finished badge": u"شارة المنتهية", "Finished badge text": u"نص شارة المنتهية",
    "Goal flash colour": u"لون وميض الهدف", "Logo backing colour": u"لون خلفية الشعار",
    "Font": u"الخط", "Text size": u"حجم النص", "Language": u"اللغة",
    # 1.2.0: credits, start, looks, updates
    "by reali22": u"من تطوير reali22", "Loading live scores...": u"جارٍ تحميل النتائج المباشرة...",
    "Start": u"التشغيل", "Start screen": u"شاشة البداية", "Go back to TV after starting": u"العودة إلى التلفاز بعد التشغيل",
    "Squircle (Apple)": u"زوايا آبل المنحنية", "Liquid Glass (Apple)": u"زجاج سائل (آبل)",
    "Auto (changes)": u"تلقائي (يتغيّر)",
    "Liquid Glass Dark (Apple)": u"زجاج سائل داكن (آبل)", "Liquid Glass Light (Apple)": u"زجاج سائل فاتح (آبل)",
    "Graphite (Apple)": u"غرافيت (آبل)",
    "Auto style": u"المظهر التلقائي", "Random look (changes everything)": u"مظهر عشوائي (يغيّر كل شيء)",
    "Change the look every": u"تغيير المظهر كل", "%d min": u"%d دقيقة",
    "Order of changes": u"ترتيب التغيير", "In turn": u"بالتتابع", "At random": u"عشوائياً",
    "Show the next look now": u"عرض المظهر التالي الآن", "Next look": u"المظهر التالي",
    "Use the Apple Liquid Glass look": u"استخدام مظهر آبل الزجاجي",
    "Updates": u"التحديثات", "Check for updates": u"البحث عن تحديثات",
    "Check for updates automatically": u"البحث عن التحديثات تلقائياً",
    "Checking for updates...": u"جارٍ البحث عن تحديثات...",
    "SimplySportsBar %s is available (you have %s).\n\nUpdate now?":
        u"يتوفر SimplySportsBar %s (لديك %s).\n\nهل تريد التحديث الآن؟",
    "You have the latest version (%s).": u"لديك أحدث إصدار (%s).",
    "Could not check for updates. Please try again later.": u"تعذّر البحث عن التحديثات. حاول لاحقاً.",
    "Updating...": u"جارٍ التحديث...",
    "Updated to %s.\n\nRestart the GUI now?": u"تم التحديث إلى %s.\n\nهل تريد إعادة تشغيل الواجهة الآن؟",
    "The update failed: %s": u"فشل التحديث: %s",
    "The files on GitHub are not version %s yet. Please try again in a few minutes.":
        u"ملفات GitHub ليست بالإصدار %s بعد. حاول مرة أخرى بعد بضع دقائق.",
    "SimplySportsBar %s is available. Open the bar settings to update.":
        u"يتوفر SimplySportsBar %s. افتح إعدادات الشريط للتحديث.",
    # animations
    "Animations": u"الرسوم المتحركة", "Goal": u"الهدف", "Goal taken back (VAR)": u"إلغاء الهدف (VAR)",
    "Red card": u"البطاقة الحمراء", "Whistles (kick-off, half-time, full-time)": u"الصافرات (البداية، الاستراحة، النهاية)",
    "Speed": u"السرعة", "Slow": u"بطيئة", "Normal": u"عادية", "Fast": u"سريعة",
    "Path of the ball": u"مسار الكرة", "The match's part of the bar": u"جزء المباراة من الشريط",
    "The whole bar": u"الشريط كاملاً", "Animation side": u"جهة الرسوم المتحركة",
    "Away from the screen edge": u"بعيداً عن حافة الشاشة", "Below the bar": u"أسفل الشريط",
    "Above the bar": u"أعلى الشريط", "Player name and minute": u"اسم اللاعب والدقيقة",
    "Confetti": u"قصاصات الاحتفال", "Play a demo": u"تشغيل عرض تجريبي",
    "Animation demo": u"عرض الرسوم المتحركة",
    "GOAL!": u"هدف!", "PENALTY GOAL!": u"هدف من ركلة جزاء!", "OWN GOAL!": u"هدف عكسي!",
    "NO GOAL - VAR": u"إلغاء الهدف - VAR", "RED CARD": u"بطاقة حمراء", "KICK-OFF": u"صافرة البداية",
    "HALF-TIME": u"نهاية الشوط الأول", "SECOND HALF": u"بداية الشوط الثاني", "FULL-TIME": u"نهاية المباراة",
    # choices
    "Same as SimplySports": u"نفس دوريات SimplySports", "My own list": u"قائمتي الخاصة",
    "Today": u"اليوم", "12 hours either side": u"12 ساعة قبل وبعد",
    "24 hours either side": u"24 ساعة قبل وبعد",
    "All teams": u"كل الفرق", "Favourites first": u"المفضلة أولاً", "Favourites only": u"المفضلة فقط",
    "Live, then upcoming, then results": u"المباشرة ثم القادمة ثم النتائج",
    "By kick-off time": u"حسب وقت البداية", "By league": u"حسب الدوري",
    "Show a message": u"عرض رسالة", "Hide the bar": u"إخفاء الشريط",
    "Compact (one line)": u"مضغوط (سطر واحد)", "Classic (league on top)": u"كلاسيكي (الدوري في الأعلى)",
    "Scoreboard (team colours)": u"لوحة النتائج (ألوان الفرق)",
    "Fit to space": u"حسب المساحة", "Short (MCI)": u"مختصر (MCI)",
    "Medium (Man City)": u"متوسط (Man City)", "Full (Manchester City)": u"كامل (Manchester City)",
    "Close the bar": u"إغلاق الشريط", "Hide for %d seconds": u"إخفاء لمدة %d ثانية",
    "24-hour": u"24 ساعة", "12-hour": u"12 ساعة",
    "Top left": u"أعلى اليسار", "Top centre": u"أعلى الوسط", "Top right": u"أعلى اليمين",
    "Bottom left": u"أسفل اليسار", "Bottom centre": u"أسفل الوسط", "Bottom right": u"أسفل اليمين",
    "Middle left": u"منتصف اليسار", "Middle right": u"منتصف اليمين", "Custom": u"مخصص",
    "Rectangle": u"مستطيل", "Rounded": u"زوايا دائرية", "Pill": u"كبسولة", "Slanted": u"مائل",
    "Tab (rounded top)": u"تبويب (أعلى دائري)", "Leaf": u"ورقة", "None": u"بدون",
    "Solid": u"لون واحد", "Gradient": u"متدرج", "Glass": u"زجاجي",
    "Left": u"يسار", "Right": u"يمين", "Both sides": u"الجانبان", "Top": u"أعلى", "Bottom": u"أسفل",
    "Circle": u"دائرة", "Rounded square": u"مربع بزوايا دائرية",
    "Automatic": u"تلقائي", "Skin font": u"خط الواجهة",
    "%d seconds": u"%d ثانية",
    # themes
    "SimplySports Purple": u"بنفسجي SimplySports", "Midnight Glass": u"زجاج منتصف الليل",
    "Champions Night": u"ليلة الأبطال", "LaLiga Coral": u"مرجاني الليغا",
    "Serie A Navy": u"كحلي الدوري الإيطالي", "Ligue 1 Lime": u"ليموني الدوري الفرنسي",
    "Bundesliga Red": u"أحمر البوندسليغا", "Sky Blue": u"أزرق سماوي",
    "Clean Light": u"فاتح نظيف", "Black and Gold": u"أسود وذهبي",
    # messages and badges
    "Loading scores...": u"جارٍ تحميل النتائج...",
    "No leagues selected. Press MENU to choose leagues.": u"لم يتم اختيار دوريات. اضغط MENU لاختيار الدوريات.",
    "Scores unavailable. Trying again...": u"النتائج غير متاحة. جارٍ إعادة المحاولة...",
    "No matches right now in your leagues": u"لا توجد مباريات الآن في دورياتك",
    "GOAL": u"هدف", "LIVE": u"مباشر", "FT": u"انتهت", "HT": u"استراحة", "AET": u"إضافي",
    "PENS": u"ترجيح", "Tomorrow": u"غداً", "Yesterday": u"أمس",
    "PPD": u"مؤجلة", "CAN": u"ملغاة", "SUSP": u"متوقفة",
    # quick menu, buttons, editor, league chooser
    "Bar settings": u"إعدادات الشريط", "Move and resize": u"تحريك وتغيير الحجم",
    "Refresh scores now": u"تحديث النتائج الآن", "Receiver main menu": u"القائمة الرئيسية للجهاز",
    "Cancel": u"إلغاء", "Save": u"حفظ", "Move / resize": u"تحريك / حجم",
    "Use SimplySports": u"دوريات SimplySports",
    "Arrows: move": u"الأسهم: تحريك", "RED / GREEN: narrower / wider": u"الأحمر / الأخضر: تضييق / توسيع",
    "YELLOW / BLUE: shorter / taller": u"الأصفر / الأزرق: تقصير / تطويل",
    "1 / 2 / 3: step size": u"1 / 2 / 3: مقدار الخطوة", "OK: save   EXIT: cancel": u"OK: حفظ   EXIT: إلغاء",
    "Step: %d px": u"الخطوة: %d بكسل", "%d x %d px": u"%d × %d بكسل",
    "OK: select or clear": u"OK: اختيار أو إلغاء", "%d selected": u"%d مختارة",
    "SimplySportsBar is on. It shows over live TV; press MENU on it for settings.":
        u"SimplySportsBar يعمل الآن. يظهر فوق البث المباشر؛ اضغط MENU عليه للإعدادات.",
    # descriptions
    "D_leagues": u"نفس الدوريات المختارة في SimplySports، أو قائمة خاصة بالشريط.",
    "D_choose": u"اضغط OK أو الزر الأزرق لاختيار دوريات الشريط.",
    "D_window": u"المباريات القادمة والمنتهية من هذه الفترة. المباريات المباشرة تظهر دائماً.",
    "D_fav": u"الفرق المفضلة كما حُفظت في SimplySports.",
    "D_order": u"ترتيب المباريات في الشريط.",
    "D_max": u"أكبر عدد من المباريات يدور عليه الشريط.",
    "D_empty": u"عند عدم وجود مباريات: عرض رسالة قصيرة أو إخفاء الشريط حتى تبدأ مباراة.",
    "D_layout": u"مضغوط: سطر واحد. كلاسيكي: اسم الدوري في الأعلى (يحتاج ارتفاع 70 أو أكثر). لوحة النتائج: ألوان قمصان الفرق. عمودي: بطاقات المباريات بعضها تحت بعض على جانب الشاشة (الارتفاع يحدد حجم البطاقة).",
    "D_slots": u"عدد المباريات جنباً إلى جنب. يقل تلقائياً إذا كان الشريط ضيقاً.",
    "D_rotate": u"مدة عرض كل صفحة قبل الانتقال للتالية.",
    "D_names": u"حسب المساحة يختار أطول اسم يتسع.",
    "D_flash": u"وميض مربع النتيجة وكلمة هدف عند تسجيل هدف في كرة القدم أو الهوكي.",
    "D_pager": u"يعرض رقم الصفحة الحالية من مجموع الصفحات.",
    "D_nav": u"الأسهم تبقى للتنقل بين القنوات. اختر إغلاق الشريط أو إخفاءه مؤقتاً ثم عودته.",
    "D_exit": u"EXIT يغلق الشريط وهو ظاهر فوق البث.",
    "D_banner": u"يختفي الشريط أثناء ظهور شريط معلومات القناة ويعود بعده.",
    "D_over": u"عادةً يختفي الشريط عند فتح القوائم أو الدليل أو قائمة القنوات.",
    "D_autostart": u"يبدأ الشريط تلقائياً بعد تشغيل الجهاز.",
    "D_refresh": u"أثناء المباريات المباشرة. في غير ذلك يتم التحديث كل 5 دقائق.",
    "D_clock": u"صيغة أوقات بداية المباريات.",
    "D_position": u"اختر موضعاً جاهزاً، أو استخدم التحريك وتغيير الحجم (الزر الأصفر).",
    "D_margin": u"المسافة بين الشريط وحافة الشاشة للمواضع الجاهزة.",
    "D_size": u"بمقياس شاشة 1920×1080، ويتكيف مع دقة جهازك.",
    "D_move": u"اضغط OK أو الزر الأصفر لتحريك الشريط وتغيير حجمه بالريموت.",
    "D_shape": u"شكل الشريط نفسه.",
    "D_radius": u"حجم استدارة الزوايا أو ميلان الشكل المائل.",
    "D_bg": u"متدرج: من اللون العلوي إلى السفلي. زجاجي: متدرج مع لمعة.",
    "D_opacity": u"100٪ معتم تماماً. القيم الأقل تُظهر البث خلف الشريط.",
    "D_stripes": u"خطوط ملونة على أطراف الشريط.",
    "D_seps": u"خطوط رفيعة بين المباريات المعروضة معاً.",
    "D_parts": u"شكل مربع النتيجة وشارة الوقت والحالة.",
    "D_plate": u"خلفية فاتحة خلف الشعارات لتظهر الشعارات الداكنة بوضوح.",
    "D_theme": u"اختيار سمة يملأ كل الألوان. تغيير أي لون يحوّل السمة إلى مخصص.",
    "D_colour": u"تغيير هذا اللون يحوّل السمة إلى مخصص.",
    "D_font": u"خطوط مثبتة في الجهاز (/usr/share/fonts). الحروف غير الموجودة تأتي من خط الواجهة.",
    "D_size_text": u"تكبير أو تصغير كل نصوص الشريط.",
    "D_language": u"تلقائي: لغة SimplySports، أو لغة الجهاز.",
    "D_fx": u"رسوم متحركة قصيرة بجانب الشريط للأهداف والبطاقات الحمراء وتقنية VAR وصافرات الحكم. تظهر في المساحة المجاورة للشريط وتتبع طوله وارتفاعه وشكله.",
    "D_fx_goal": u"تنطلق الكرة من جهة الفريق المسجل إلى الشباك في الطرف الآخر، مع قصاصات بألوان الفريق.",
    "D_fx_var": u"عند إلغاء هدف: شاشة الحكم، وعلامة X حمراء على المرمى، وعودة الكرة.",
    "D_fx_red": u"تخرج بطاقة حمراء من الشريط عند جهة الفريق.",
    "D_fx_whistle": u"البداية والشوط الثاني: صافرة واحدة. الاستراحة: صافرتان. النهاية: ثلاث، وتتجه الكرة نحو الفائز.",
    "D_fx_speed": u"سرعة تشغيل الرسوم المتحركة.",
    "D_fx_path": u"مسار الكرة: جزء الشريط الذي يعرض المباراة، أو طول الشريط كاملاً.",
    "D_fx_side": u"تلقائي: أسفل الشريط إذا كان في النصف العلوي من الشاشة، وأعلاه إذا كان في النصف السفلي.",
    "D_fx_text": u"يعرض اسم المسجل أو المطرود والدقيقة عند توفرها في مصدر النتائج.",
    "D_fx_confetti": u"قصاصات بألوان الفريق بعد الأهداف وعند نهاية المباراة.",
    "D_fx_demo": u"اضغط OK لمشاهدة كل الرسوم المتحركة على الشريط بإعداداته الحالية.",
    "D_splash": u"شاشة بداية قصيرة عند فتح الشريط من قائمة الإضافات، لتعرف أنه بدأ.",
    "D_to_tv": u"بعد التشغيل من قائمة الإضافات تُغلق القائمة ويعود التلفاز، فترى الشريط مباشرة.",
    "D_auto_random": u"يغيّر المظهر كله عشوائياً: الألوان والتخطيط والأشكال والخلفية والخطوط والزوايا.",
    "D_auto_every": u"عدد مرات تغيّر الإعدادات المضبوطة على تلقائي (أو المظهر العشوائي).",
    "D_auto_order": u"بالتتابع: خيار بعد آخر. عشوائياً: أي خيار آخر في كل مرة.",
    "D_auto_next": u"اضغط OK للانتقال إلى المظهر التالي الآن.",
    "D_apple": u"بضغطة واحدة: شريط بزوايا آبل المنحنية، وخلفية الزجاج السائل، وشارات كبسولية، وألوان آبل للوضع الداكن.",
    "D_update_check": u"يبحث عن إصدار جديد على GitHub عند تشغيل الشريط (مرة يومياً) ويُعلمك عند توفره.",
    "D_update_now": u"اضغط OK للبحث عن إصدار جديد الآن وتثبيته.",
    # 1.3.0: Simple settings, vertical bar, timeline
    "Simple settings": u"الإعدادات البسيطة", "Advanced settings": u"الإعدادات المتقدمة", "Advanced": u"متقدمة",
    "Quick position": u"موضع سريع", "Look": u"المظهر", "Appearance": u"الوضع", "Accent colour": u"لون التمييز",
    "Size": u"الحجم", "Matches at once": u"عدد المباريات معاً", "Which matches": u"أي مباريات",
    "Goal animations": u"رسوم الأهداف المتحركة", "Match timeline": u"الخط الزمني للمباراة",
    "Recommended settings": u"الإعدادات المقترحة", "Custom (Advanced settings)": u"مخصص (الإعدادات المتقدمة)",
    "Liquid Glass": u"زجاج سائل", "Clear Glass": u"زجاج شفاف", "Tinted Glass": u"زجاج ملوّن",
    "Solid (no glass)": u"مصمت (بلا زجاج)", "TV scoreboard": u"لوحة نتائج تلفزيونية",
    "SimplySports purple": u"بنفسجي SimplySports", "Surprise me (changes)": u"فاجئني (يتغيّر)",
    "Dark": u"داكن", "Light": u"فاتح", "Automatic (light by day)": u"تلقائي (فاتح نهاراً)",
    "Multicolour": u"متعدد الألوان", "Blue": u"أزرق", "Indigo": u"نيلي", "Purple": u"بنفسجي", "Pink": u"وردي",
    "Red": u"أحمر", "Orange": u"برتقالي", "Yellow": u"أصفر", "Green": u"أخضر", "Mint": u"نعناعي",
    "Graphite": u"غرافيت",
    "Small": u"صغير", "Medium": u"متوسط", "Large": u"كبير", "Extra large": u"كبير جداً",
    "Top left corner": u"الزاوية العلوية اليسرى", "Top right corner": u"الزاوية العلوية اليمنى",
    "Bottom left corner": u"الزاوية السفلية اليسرى", "Bottom right corner": u"الزاوية السفلية اليمنى",
    "Left side (vertical)": u"الجانب الأيسر (عمودي)", "Right side (vertical)": u"الجانب الأيمن (عمودي)",
    "Everything today": u"كل مباريات اليوم", "Live and coming up": u"المباشرة والقادمة",
    "Live only": u"المباشرة فقط", "My teams only": u"فرقي فقط",
    "Every moment": u"كل اللحظات", "Goals only": u"الأهداف فقط", "On": u"تشغيل", "Off": u"إيقاف",
    "Line only (no icons)": u"الخط فقط (بلا أيقونات)", "Vertical (down the side)": u"عمودي (على جانب الشاشة)",
    "From Simple settings": u"من الإعدادات البسيطة",
    "Starts in %s": u"تبدأ بعد %s", "%d h %d min": u"%d س و%d د", "%d h": u"%d ساعة", "Starting soon": u"تبدأ قريباً",
    "Tip: press MENU while the bar is on screen for Simple settings and more.":
        u"نصيحة: اضغط MENU والشريط ظاهر لفتح الإعدادات البسيطة وغيرها.",
    "D_simple": u"إعدادات قليلة وواضحة لمن يريد البدء بسرعة: المظهر والألوان والحجم والموضع وما يُعرض.",
    "D_advanced": u"كل خيارات الشريط، لمن يريد التحكم في كل التفاصيل.",
    "D_s_look": u"المظهر الكامل بضغطة: الشكل والخلفية والمربعات والشارات. أنماط آبل: زجاج سائل، شفاف، ملوّن، ومصمت. فاجئني: يتغيّر المظهر كل بضع دقائق.",
    "D_s_appearance": u"داكن أو فاتح، كما في أجهزة آبل. تلقائي: فاتح من 7 صباحاً إلى 7 مساءً وداكن بعدها.",
    "D_s_accent": u"لون واحد للتمييز يظهر في الخط الزمني والخطوط الجانبية ووميض الهدف. متعدد الألوان: أزرق، والأهداف بالأصفر.",
    "D_s_size": u"حجم الشريط ونصوصه.",
    "D_s_position": u"مكان الشريط على الشاشة. الجانبان الأيسر والأيمن يعرضان المباريات بطاقات بعضها تحت بعض.",
    "D_s_slots": u"عدد المباريات الظاهرة معاً. تتناوب البقية صفحة بعد صفحة.",
    "D_s_matches": u"المباريات التي تظهر في الشريط. فرقي: الفرق المفضلة في SimplySports.",
    "D_s_leagues": u"اضغط OK لاختيار الدوريات.",
    "D_s_fx": u"رسوم متحركة بجانب الشريط: كل اللحظات (الأهداف وVAR والبطاقات الحمراء والصافرات) أو الأهداف فقط.",
    "D_s_timeline": u"خط تحت كل مباراة يمتلئ مع تقدم الوقت، عليه الأهداف والبطاقات في دقائقها: الفريق المضيف فوق الخط والضيف تحته.",
    "D_s_recommended": u"اضغط OK لاستعادة الإعدادات المقترحة (يمكنك الإلغاء بالأحمر).",
    "D_timeline": u"خط تحت كل مباراة بطول جزئها من الشريط، يمتلئ مع تقدم المباراة ويُقسَم إلى أشواطها أو أرباعها، وعليه الأهداف والبطاقات في دقائقها.",
    # 1.3.1: scores and ID shared with SimplySports
    "Use SimplySports' scores": u"استخدام نتائج SimplySports",
    "D_share_ss": u"عندما يتابع SimplySports النتائج بنفسه (تنبيه الأهداف مفعّل أو شاشته مفتوحة)، يأخذ الشريط النتائج نفسها منه بدلاً من طلبها من ESPN مرة أخرى، ويتابع بنفسه ما لا يعرضه SimplySports.",
    "Receiver": u"جهاز الاستقبال", "Receiver ID": u"رقم الجهاز",
    "Register this receiver": u"تسجيل هذا الجهاز",
    "D_register": u"مرة يومياً يسجّل الشريط لدى المطوّر أنه قيد الاستخدام: رقم الجهاز والإصدار والتاريخ، وهل SimplySports مثبّت. لا يُرسَل أي اسم ولا عنوان الشبكة نفسه.",
    "D_receiver_id": u"رمز هذا الجهاز، وهو نفسه في SimplySports. أرسله إلى المطوّر عند الطلب. يُشتق من عنوان الشبكة (MAC) لكنه ليس العنوان نفسه.",
    "D_receiver_id_unstable": u"لم يتمكن الجهاز من قراءة عنوان الشبكة، لذا قد يتغير هذا الرمز بعد إعادة التشغيل.",
}

DESC_EN = {
    "D_leagues": "The leagues chosen in SimplySports, or a list just for the bar.",
    "D_choose": "Press OK or BLUE to choose the bar's leagues.",
    "D_window": "Upcoming and finished matches from this period. Live matches always show.",
    "D_fav": "Favourite teams as saved in SimplySports.",
    "D_order": "The order of matches in the bar.",
    "D_max": "The most matches the bar cycles through.",
    "D_empty": "With no matches: show a short message, or hide the bar until a match starts.",
    "D_layout": "Compact: one line. Classic: league name on top (needs height 70 or more). Scoreboard: team shirt "
                "colours. Vertical: match cards one under another down the side (the height sets the card size).",
    "D_slots": "Matches side by side. Fewer are shown if the bar is too narrow.",
    "D_rotate": "How long each page shows before the next one.",
    "D_names": "Fit to space picks the longest name that fits.",
    "D_flash": "The score box flashes and GOAL shows when a soccer or hockey goal is scored.",
    "D_pager": "Shows the current page and the number of pages.",
    "D_nav": "The arrows stay free for zapping. Close the bar, or hide it and bring it back.",
    "D_exit": "EXIT closes the bar while it shows over TV.",
    "D_banner": "The bar steps aside while the channel info banner shows.",
    "D_over": "Normally the bar hides when menus, the guide or the channel list open.",
    "D_autostart": "Starts the bar automatically after the receiver starts.",
    "D_refresh": "While matches are live. Otherwise scores are checked every 5 minutes.",
    "D_clock": "How kick-off times are shown.",
    "D_position": "Pick a preset, or use Move and resize (YELLOW).",
    "D_margin": "Gap between the bar and the screen edge for the presets.",
    "D_size": "In 1920x1080 units; adapts to your receiver's resolution.",
    "D_move": "Press OK or YELLOW to move and resize the bar with the remote.",
    "D_shape": "The outline of the bar.",
    "D_radius": "How round the corners are, or how far the slanted shape leans.",
    "D_bg": "Gradient: top colour to bottom colour. Glass: gradient with a shine.",
    "D_opacity": "100% is solid. Lower values let the picture show through.",
    "D_stripes": "Coloured stripes along the edges of the bar.",
    "D_seps": "Thin lines between matches shown side by side.",
    "D_parts": "Shape of the score box and of the time/status badge.",
    "D_plate": "A light backing behind logos so dark logos stay visible.",
    "D_theme": "A theme fills in all colours. Changing any colour switches to Custom.",
    "D_colour": "Changing this colour switches the theme to Custom.",
    "D_font": "Fonts installed on the receiver (/usr/share/fonts). Missing letters come from the skin font.",
    "D_size_text": "Makes all text in the bar larger or smaller.",
    "D_language": "Automatic: SimplySports' language, or the receiver's.",
    "D_fx": "Short animations beside the bar for goals, red cards, VAR and the referee's whistle. They play in the "
            "space next to the bar and follow its length, height and shape.",
    "D_fx_goal": "The ball runs from the scoring team's side into the net at the other end, with confetti in the "
                 "team's colours.",
    "D_fx_var": "When a goal is taken back: the referee's TV screen, a red X over the goal and the ball rolling back.",
    "D_fx_red": "A red card pops out of the bar at the team's side.",
    "D_fx_whistle": "Kick-off and second half: one blast. Half-time: two. Full-time: three, and the ball rolls to "
                    "the winner.",
    "D_fx_speed": "How fast the animations play.",
    "D_fx_path": "The ball's path: the part of the bar that shows the match, or the whole length of the bar.",
    "D_fx_side": "Automatic: under a bar in the top half of the screen, above a bar in the bottom half.",
    "D_fx_text": "Shows who scored or was sent off, and the minute, when the score feed has them.",
    "D_fx_confetti": "Confetti in the team's colours after goals and at full-time.",
    "D_fx_demo": "Press OK to watch every animation on the bar as it is set now.",
    "D_splash": "A short start screen when you open the bar from the plugin list, so you know it has started.",
    "D_to_tv": "After starting from the plugin list, the list closes and you are back on TV, so you see the bar "
               "straight away.",
    "D_auto_random": "Changes the whole look at random: colours, layout, shapes, background, stripes and corners.",
    "D_auto_every": "How often the settings set to Auto (or the random look) change.",
    "D_auto_order": "In turn: one choice after another. At random: any other choice each time.",
    "D_auto_next": "Press OK to change to the next look now.",
    "D_apple": "One press: squircle bar, Liquid Glass background, capsule badges and Apple's dark-mode system colours.",
    "D_update_check": "Looks for a new version on GitHub when the bar starts (once a day) and tells you when one is "
                      "available.",
    "D_update_now": "Press OK to look for a new version now and install it.",
    # 1.3.1
    "D_share_ss": "When SimplySports is checking scores itself (Goal Alert on, or its screen open), the bar takes "
                  "the same scores from it instead of asking ESPN again, and checks by itself only what "
                  "SimplySports is not showing.",
    "D_register": "Once a day the bar tells the developer that it is in use: the receiver ID, the version, the "
                  "date, and whether SimplySports is installed. No name and not the network address itself.",
    "D_receiver_id": "This receiver's code, the same as in SimplySports. Send it to the developer when asked. It "
                     "is made from the network (MAC) address but is not the address itself.",
    "D_receiver_id_unstable": "The receiver's network address could not be read, so this code may change after a "
                              "restart.",
    # 1.3.0
    "D_simple": "A few clear choices to get going quickly: look, colours, size, position and what to show.",
    "D_advanced": "Every option of the bar, for full control over each detail.",
    "D_s_look": "The whole look in one press: shape, background, boxes and badges. Apple styles: Liquid Glass, "
                "Clear, Tinted and Solid. Surprise me: the look changes every few minutes.",
    "D_s_appearance": "Dark or light, as on Apple devices. Automatic: light from 07:00 to 19:00, dark after that.",
    "D_s_accent": "One accent colour for the timeline, the stripes and the goal flash. Multicolour: blue, with "
                  "goals in yellow.",
    "D_s_size": "How big the bar and its text are.",
    "D_s_position": "Where the bar sits. Left and right side show the matches as cards, one under another.",
    "D_s_slots": "How many matches show at once. The rest take turns, page after page.",
    "D_s_matches": "Which matches the bar shows. My teams: the favourite teams from SimplySports.",
    "D_s_leagues": "Press OK to choose the leagues.",
    "D_s_fx": "Animations beside the bar: every moment (goals, VAR, red cards, whistles) or goals only.",
    "D_s_timeline": "A line under each match that fills as the match goes on, with goals and cards at their "
                    "minutes: the home team above the line, the away team below.",
    "D_s_recommended": "Press OK to go back to the recommended settings (RED cancels).",
    "D_timeline": "A line under each match, as long as its part of the bar. It fills as the match goes on, is "
                  "split into halves or quarters, and shows goals and cards at their minutes.",
}

# the "Auto" choice of these settings changes on its own
for _k in ("D_layout", "D_shape", "D_bg", "D_stripes", "D_parts", "D_plate", "D_theme"):
    DESC_EN[_k] = DESC_EN[_k] + " Auto: changes on its own (see Auto style)."
    AR[_k] = AR[_k] + u" تلقائي: يتغيّر وحده (انظر المظهر التلقائي)."


def _(text):
    if LANG == "ar":
        return AR.get(text, text)
    if text.startswith("D_"):
        return DESC_EN.get(text, "")
    return text


def native(text):
    """Text for Enigma2 widgets: UTF-8 bytes on Python 2, str on Python 3."""
    if text is None:
        return ""
    if PY2:
        if isinstance(text, unicode):  # noqa: F821 (Python 2 only)
            return text.encode("utf-8")
        return text
    if isinstance(text, bytes):
        return text.decode("utf-8", "ignore")
    return text


def T(text):
    return native(_(text))


# ---------------------------------------------------------------------------
# Palette and themes
# ---------------------------------------------------------------------------
PALETTE = [
    ("FFFFFF", "White", u"أبيض"), ("F4F6FA", "Snow", u"ثلجي"), ("E8ECF5", "Mist", u"ضبابي"),
    ("DDE3EC", "Light grey", u"رمادي فاتح"), ("C8D0D8", "Silver", u"فضي"), ("8A93A0", "Grey", u"رمادي"),
    ("4A4F5C", "Slate", u"أردوازي"), ("3A3F4B", "Graphite", u"جرافيت"), ("26324D", "Dusk blue", u"أزرق غسقي"),
    ("2A2F45", "Night blue", u"أزرق ليلي"), ("1A1A1A", "Charcoal", u"فحمي"), ("111111", "Jet", u"أسود فاحم"),
    ("0E0E0E", "Near black", u"شبه أسود"), ("000000", "Black", u"أسود"), ("111827", "Ink blue", u"أزرق حبري"),
    ("0B1020", "Midnight", u"منتصف الليل"), ("05070D", "Deep ink", u"حبري داكن"),
    ("FFD700", "Gold", u"ذهبي"), ("C9A020", "Old gold", u"ذهبي عتيق"), ("F2B530", "Amber", u"كهرماني"),
    ("FF8A00", "Orange", u"برتقالي"), ("FF4B4B", "Coral", u"مرجاني"), ("E53935", "Red", u"أحمر"),
    ("D32F2F", "Signal red", u"أحمر إشارة"),
    ("D3010C", "Bundesliga red", u"أحمر البوندسليغا"), ("B0122C", "Crimson", u"قرمزي"),
    ("E90052", "PL pink", u"وردي الدوري الإنجليزي"), ("C2185B", "Magenta", u"أرجواني"),
    ("7B1FA2", "Purple", u"بنفسجي"), ("38003C", "PL purple", u"بنفسجي الدوري الإنجليزي"),
    ("1E0021", "Deep purple", u"بنفسجي داكن"), ("0A1449", "UCL navy", u"كحلي دوري الأبطال"),
    ("050A26", "Deep navy", u"كحلي داكن"), ("02055A", "Serie A navy", u"كحلي الدوري الإيطالي"),
    ("010334", "Abyss", u"أزرق سحيق"), ("0057AE", "Strong blue", u"أزرق قوي"), ("1E63D0", "Royal blue", u"أزرق ملكي"),
    ("0A3D91", "Sky navy", u"كحلي سماوي"), ("062A66", "Ocean", u"محيطي"), ("00B4FF", "Sky blue", u"أزرق سماوي"),
    ("03A9F4", "Light blue", u"أزرق فاتح"), ("00E5FF", "Cyan", u"سماوي فاقع"), ("00FFF5", "Aqua", u"مائي"),
    ("8FB4FF", "Periwinkle", u"أزرق بنفسجي فاتح"), ("00897B", "Teal", u"أخضر مزرق"), ("2E7D32", "Green", u"أخضر"),
    ("00FF85", "PL green", u"أخضر الدوري الإنجليزي"), ("7DC900", "Lime green", u"أخضر ليموني"),
    ("DBF000", "Ligue 1 lime", u"ليموني الدوري الفرنسي"), ("091C3E", "Ligue 1 navy", u"كحلي الدوري الفرنسي"),
    ("050F22", "Deep Ligue navy", u"كحلي فرنسي داكن"),
    # Apple system colours (Human Interface Guidelines; dark appearance unless noted)
    ("FF4245", "Apple red", u"أحمر آبل"), ("E9152D", "Apple red (high contrast)", u"أحمر آبل عالي التباين"),
    ("FF9230", "Apple orange", u"برتقالي آبل"), ("FFD600", "Apple yellow", u"أصفر آبل"),
    ("30D158", "Apple green", u"أخضر آبل"), ("00DAC3", "Apple mint", u"نعناعي آبل"),
    ("0091FF", "Apple blue", u"أزرق آبل"), ("6D7CFF", "Apple indigo", u"نيلي آبل"),
    ("DB34F2", "Apple purple", u"بنفسجي آبل"), ("FF375F", "Apple pink", u"وردي آبل"),
    ("1C1C1E", "Apple gray 6 (dark)", u"رمادي آبل 6 (داكن)"), ("2C2C2E", "Apple gray 5 (dark)", u"رمادي آبل 5 (داكن)"),
    ("3A3A3C", "Apple gray 4 (dark)", u"رمادي آبل 4 (داكن)"), ("48484A", "Apple gray 3 (dark)", u"رمادي آبل 3 (داكن)"),
    ("636366", "Apple gray 2 (dark)", u"رمادي آبل 2 (داكن)"), ("8E8E93", "Apple gray", u"رمادي آبل"),
    ("AEAEB2", "Apple gray 2 (light)", u"رمادي آبل 2 (فاتح)"), ("E5E5EA", "Apple gray 5 (light)", u"رمادي آبل 5 (فاتح)"),
    ("F2F2F7", "Apple gray 6 (light)", u"رمادي آبل 6 (فاتح)"),
    # 1.3.0: the light-mode system colours too
    ("FF383C", "Apple red (light)", u"أحمر آبل (فاتح)"), ("FF8D28", "Apple orange (light)", u"برتقالي آبل (فاتح)"),
    ("FFCC00", "Apple yellow (light)", u"أصفر آبل (فاتح)"), ("34C759", "Apple green (light)", u"أخضر آبل (فاتح)"),
    ("00C8B3", "Apple mint (light)", u"نعناعي آبل (فاتح)"), ("0088FF", "Apple blue (light)", u"أزرق آبل (فاتح)"),
    ("6155F5", "Apple indigo (light)", u"نيلي آبل (فاتح)"), ("CB30E0", "Apple purple (light)", u"بنفسجي آبل (فاتح)"),
    ("FF2D55", "Apple pink (light)", u"وردي آبل (فاتح)"), ("C7C7CC", "Apple gray 3 (light)", u"رمادي آبل 3 (فاتح)"),
    ("D1D1D6", "Apple gray 4 (light)", u"رمادي آبل 4 (فاتح)"),
]
PALETTE_HEX = [p[0] for p in PALETTE]

ROLES = ["bg1", "bg2", "border", "accent1", "accent2", "text", "league", "box", "box_text",
         "live", "live_text", "pre", "pre_text", "post", "post_text", "goal", "plate"]
ROLE_LABELS = {
    "bg1": "Background top", "bg2": "Background bottom", "border": "Border colour",
    "accent1": "Stripe colour (left/top)", "accent2": "Stripe colour (right/bottom)",
    "text": "Team names colour", "league": "League name colour", "box": "Score box", "box_text": "Score text",
    "live": "Live badge", "live_text": "Live badge text", "pre": "Upcoming badge", "pre_text": "Upcoming badge text",
    "post": "Finished badge", "post_text": "Finished badge text", "goal": "Goal flash colour",
    "plate": "Logo backing colour",
}


def _theme(*vals):
    return dict(zip(ROLES, vals))


THEMES = [
    ("ss_purple", "SimplySports Purple", _theme("38003C", "1E0021", "C8D0D8", "E90052", "00FF85", "FFFFFF", "00FF85",
                                                "FFFFFF", "38003C", "E90052", "FFFFFF", "2A2F45", "FFFFFF", "4A4F5C", "FFFFFF", "FFD700", "FFFFFF")),
    ("midnight", "Midnight Glass", _theme("0B1020", "05070D", "26324D", "8FB4FF", "8FB4FF", "FFFFFF", "8FB4FF",
                                          "E8ECF5", "0B1020", "D32F2F", "FFFFFF", "26324D", "E8ECF5", "3A3F4B", "E8ECF5", "F2B530", "E8ECF5")),
    ("ucl", "Champions Night", _theme("0A1449", "050A26", "C8D0D8", "00E5FF", "C8D0D8", "FFFFFF", "C8D0D8",
                                      "FFFFFF", "0A1449", "00E5FF", "0A1449", "1E63D0", "FFFFFF", "26324D", "FFFFFF", "FFD700", "FFFFFF")),
    ("laliga", "LaLiga Coral", _theme("1A1A1A", "0E0E0E", "FF4B4B", "FF4B4B", "FF4B4B", "FFFFFF", "FF4B4B",
                                      "FF4B4B", "111111", "FF4B4B", "111111", "3A3F4B", "FFFFFF", "4A4F5C", "FFFFFF", "FFD700", "FFFFFF")),
    ("seriea", "Serie A Navy", _theme("02055A", "010334", "0057AE", "0057AE", "00FFF5", "FFFFFF", "00FFF5",
                                      "00FFF5", "02055A", "00FFF5", "02055A", "0057AE", "FFFFFF", "26324D", "FFFFFF", "FFD700", "FFFFFF")),
    ("ligue1", "Ligue 1 Lime", _theme("091C3E", "050F22", "DBF000", "DBF000", "FFFFFF", "FFFFFF", "DBF000",
                                      "DBF000", "091C3E", "DBF000", "091C3E", "26324D", "FFFFFF", "3A3F4B", "FFFFFF", "FF8A00", "FFFFFF")),
    ("bundes", "Bundesliga Red", _theme("1A1A1A", "000000", "D3010C", "D3010C", "FFFFFF", "FFFFFF", "C8D0D8",
                                        "FFFFFF", "D3010C", "D3010C", "FFFFFF", "3A3F4B", "FFFFFF", "4A4F5C", "FFFFFF", "FFD700", "FFFFFF")),
    ("sky", "Sky Blue", _theme("0A3D91", "062A66", "00B4FF", "00B4FF", "00B4FF", "FFFFFF", "00E5FF",
                               "FFFFFF", "0A3D91", "D32F2F", "FFFFFF", "1E63D0", "FFFFFF", "26324D", "FFFFFF", "FFD700", "FFFFFF")),
    ("light", "Clean Light", _theme("F4F6FA", "DDE3EC", "C8D0D8", "E53935", "1E63D0", "111827", "0057AE",
                                    "111827", "FFFFFF", "D32F2F", "FFFFFF", "DDE3EC", "111827", "C8D0D8", "111827", "F2B530", "FFFFFF")),
    ("gold", "Black and Gold", _theme("111111", "000000", "C9A020", "C9A020", "C9A020", "FFFFFF", "C9A020",
                                      "C9A020", "111111", "C9A020", "111111", "3A3F4B", "FFFFFF", "4A4F5C", "FFFFFF", "FFD700", "FFFFFF")),
    # Apple: monochrome glass, colour only where it means something (live, goal, accents)
    ("liquid_dark", "Liquid Glass Dark (Apple)", _theme("3A3A3C", "1C1C1E", "8E8E93", "0091FF", "30D158", "FFFFFF", "AEAEB2",
                                                        "48484A", "FFFFFF", "E9152D", "FFFFFF", "2C2C2E", "FFFFFF", "3A3A3C", "FFFFFF", "FFD600", "F2F2F7")),
    ("liquid_light", "Liquid Glass Light (Apple)", _theme("F2F2F7", "E5E5EA", "AEAEB2", "0091FF", "30D158", "1C1C1E", "636366",
                                                          "FFFFFF", "1C1C1E", "E9152D", "FFFFFF", "E5E5EA", "1C1C1E", "AEAEB2", "1C1C1E", "FFD600", "FFFFFF")),
    ("graphite", "Graphite (Apple)", _theme("2C2C2E", "1C1C1E", "48484A", "FF9230", "FF9230", "FFFFFF", "FF9230",
                                          "FF9230", "1C1C1E", "E9152D", "FFFFFF", "3A3A3C", "FFFFFF", "48484A", "FFFFFF", "FFD600", "F2F2F7")),
]
THEME_BY_KEY = dict((k, v) for k, _n, v in THEMES)
DEFAULT_THEME = "ss_purple"

POSITIONS = [("top_left", "Top left"), ("top_center", "Top centre"), ("top_right", "Top right"),
             ("bottom_left", "Bottom left"), ("bottom_center", "Bottom centre"), ("bottom_right", "Bottom right"),
             ("middle_left", "Middle left"), ("middle_right", "Middle right"), ("custom", "Custom")]

# ---------------------------------------------------------------------------
# Simple settings: a few choices, each one setting many of the expert options
# ---------------------------------------------------------------------------
# looks: (key, label, shape options, horizontal layout, colour theme)
LOOK_KEYS = ("shape", "radius", "bg_style", "opacity", "stripes", "box_shape", "badge_shape", "border", "logo_plate")
SIMPLE_LOOKS = [
    ("liquid", "Liquid Glass", {"shape": "squircle", "radius": "24", "bg_style": "liquid", "opacity": "80",
                                "stripes": "none", "box_shape": "squircle", "badge_shape": "pill"}, "compact", "simple"),
    ("clear", "Clear Glass", {"shape": "squircle", "radius": "24", "bg_style": "liquid", "opacity": "55",
                              "stripes": "none", "box_shape": "squircle", "badge_shape": "pill"}, "compact", "simple"),
    ("tinted", "Tinted Glass", {"shape": "squircle", "radius": "24", "bg_style": "liquid", "opacity": "85",
                                "stripes": "none", "box_shape": "squircle", "badge_shape": "pill"}, "compact", "simple"),
    ("solid", "Solid (no glass)", {"shape": "round", "radius": "16", "bg_style": "solid", "opacity": "100",
                        "stripes": "none", "box_shape": "round", "badge_shape": "pill"}, "compact", "simple"),
    ("broadcast", "TV scoreboard", {"shape": "round", "radius": "10", "bg_style": "gradient", "opacity": "95",
                                    "stripes": "none", "box_shape": "rect", "badge_shape": "round"}, "scoreboard",
     "simple"),
    ("simplysports", "SimplySports purple", {"shape": "round", "radius": "16", "bg_style": "glass", "opacity": "90",
                                             "stripes": "both", "box_shape": "round", "badge_shape": "pill"},
     "compact", "ss_purple"),
]
LOOK_COMMON = {"border": "0", "logo_plate": "none"}
SIMPLE_APPEARANCE = [("dark", "Dark"), ("light", "Light"), ("auto", "Automatic (light by day)")]
SIMPLE_ACCENTS = [("multi", "Multicolour"), ("blue", "Blue"), ("indigo", "Indigo"), ("purple", "Purple"),
                  ("pink", "Pink"), ("red", "Red"), ("orange", "Orange"), ("yellow", "Yellow"), ("green", "Green"),
                  ("mint", "Mint"), ("graphite", "Graphite")]
# Apple system colours (Human Interface Guidelines): (light appearance, dark appearance)
ACCENT_HEX = {"blue": ("0088FF", "0091FF"), "indigo": ("6155F5", "6D7CFF"), "purple": ("CB30E0", "DB34F2"),
              "pink": ("FF2D55", "FF375F"), "red": ("FF383C", "FF4245"), "orange": ("FF8D28", "FF9230"),
              "yellow": ("FFCC00", "FFD600"), "green": ("34C759", "30D158"), "mint": ("00C8B3", "00DAC3"),
              "graphite": ("8E8E93", "8E8E93")}
SIMPLE_SIZES = [("small", "Small", 48), ("medium", "Medium", 60), ("large", "Large", 76), ("xlarge", "Extra large", 96)]
# position: (key, label, position, vertical)
SIMPLE_POSITIONS = [("top", "Top", "top_center", False), ("bottom", "Bottom", "bottom_center", False),
                    ("top_left", "Top left corner", "top_left", False),
                    ("top_right", "Top right corner", "top_right", False),
                    ("bottom_left", "Bottom left corner", "bottom_left", False),
                    ("bottom_right", "Bottom right corner", "bottom_right", False),
                    ("left", "Left side (vertical)", "middle_left", True),
                    ("right", "Right side (vertical)", "middle_right", True)]
# which matches: (show live, upcoming, finished, period, favourites)
SIMPLE_MATCHES = [("all", "Everything today", (True, True, True, "today", "first")),
                  ("live_next", "Live and coming up", (True, True, False, "today", "first")),
                  ("live", "Live only", (True, False, False, "today", "first")),
                  ("mine", "My teams only", (True, True, True, "24h", "only")),
                  ("two_days", "24 hours either side", (True, True, True, "24h", "first"))]
SIMPLE_FX = [("all", "Every moment"), ("goals", "Goals only"), ("off", "Off")]
SIMPLE_TIMELINE = [("on", "On"), ("off", "Off")]
SIMPLE_RECOMMENDED = [("look", "liquid"), ("appearance", "dark"), ("accent", "multi"), ("size", "medium"),
                      ("position", "top"), ("slots", "2"), ("matches", "all"), ("fx", "all"), ("timeline", "on")]
DAY_HOURS = (7, 19)          # Automatic appearance: light from 07:00 to 19:00


def scan_fonts(dirs=("/usr/share/fonts",), limit=60):
    import os
    out = []
    for d in dirs:
        for root, subdirs, files in os.walk(d):
            if root.count(os.sep) - d.count(os.sep) > 2:
                del subdirs[:]
                continue
            for f in sorted(files):
                if f.lower().endswith((".ttf", ".otf")):
                    out.append(os.path.join(root, f))
    out.sort(key=lambda p: os.path.basename(p).lower())
    return out[:limit]


# ---------------------------------------------------------------------------
# Config elements (choice text is rebuilt when the language changes)
# ---------------------------------------------------------------------------
config.plugins.SimplySportsBar = ConfigSubsection()
cfg = config.plugins.SimplySportsBar
_BUILDERS = []   # (element, function returning choices)


def _sel(name, builder, default):
    el = ConfigSelection(choices=builder(), default=default)
    setattr(cfg, name, el)
    _BUILDERS.append((el, builder))
    return el


def _nums(values, fmt):
    return lambda: [("%d" % v, native(_(fmt) % v if "%" in _(fmt) else _(fmt))) for v in values]


def _secs(values):
    return lambda: [("%d" % v, native(_("%d seconds") % v)) for v in values]


cfg.language = ConfigSelection(choices=[("auto", "Automatic"), ("en", "English"), ("ar", native(u"العربية"))], default="auto")


def resolve_lang(value=None, ss_path=None):
    v = value if value is not None else cfg.language.value
    if v in ("en", "ar"):
        return v
    ss = ssb_data.simplysports_language(ss_path)
    if ss in ("en", "ar"):
        return ss
    try:
        osd = config.osd.language.value
    except Exception:
        osd = ""
    return "ar" if str(osd).startswith("ar") else "en"


def set_lang(lang):
    global LANG
    LANG = lang if lang in ("en", "ar") else "en"


set_lang(resolve_lang())

# Matches
_sel("league_source", lambda: [("simplysports", T("Same as SimplySports")), ("own", T("My own list"))], "simplysports")
cfg.leagues = ConfigText(default=",".join(STARTER_LEAGUE_SLUGS), fixed_size=False)
cfg.share_ss = ConfigYesNo(default=True)          # take scores SimplySports already has
cfg.show_live = ConfigYesNo(default=True)
cfg.show_upcoming = ConfigYesNo(default=True)
cfg.show_finished = ConfigYesNo(default=True)
_sel("window", lambda: [("today", T("Today")), ("12h", T("12 hours either side")), ("24h", T("24 hours either side"))], "today")
_sel("favourites", lambda: [("all", T("All teams")), ("first", T("Favourites first")), ("only", T("Favourites only"))], "first")
_sel("order", lambda: [("status", T("Live, then upcoming, then results")), ("time", T("By kick-off time")),
                       ("league", T("By league"))], "status")
_sel("max_matches", lambda: [("%d" % v, "%d" % v) for v in (5, 10, 15, 20, 30, 40, 60)], "30")
_sel("empty", lambda: [("message", T("Show a message")), ("hide", T("Hide the bar"))], "message")

# Behaviour
_sel("layout", lambda: [("compact", T("Compact (one line)")), ("classic", T("Classic (league on top)")),
                        ("scoreboard", T("Scoreboard (team colours)")), ("vertical", T("Vertical (down the side)")),
                        ("auto", T("Auto (changes)"))], "compact")
_sel("slots", lambda: [("%d" % v, "%d" % v) for v in (1, 2, 3, 4, 5, 6)], "2")
_sel("timeline", lambda: [("on", T("On")), ("line", T("Line only (no icons)")), ("off", T("Off"))], "on")
_sel("rotate", _secs((4, 6, 8, 10, 12, 15, 20, 30)), "8")
_sel("names", lambda: [("auto", T("Fit to space")), ("short", T("Short (MCI)")), ("medium", T("Medium (Man City)")),
                       ("full", T("Full (Manchester City)"))], "auto")
cfg.show_logos = ConfigYesNo(default=True)
cfg.show_league = ConfigYesNo(default=True)
cfg.show_cards = ConfigYesNo(default=True)
cfg.goal_flash = ConfigYesNo(default=True)
cfg.show_pager = ConfigYesNo(default=False)
_sel("nav_keys", lambda: [("close", T("Close the bar"))] + [("%d" % s, native(_("Hide for %d seconds") % s)) for s in (5, 10, 30, 60)], "close")
cfg.exit_closes = ConfigYesNo(default=True)
cfg.hide_banner = ConfigYesNo(default=True)
cfg.over_screens = ConfigYesNo(default=False)
cfg.autostart = ConfigYesNo(default=False)
_sel("refresh", _secs((30, 45, 60, 90, 120, 180)), "60")
_sel("clock", lambda: [("24", T("24-hour")), ("12", T("12-hour"))], "24")

# Position and size (1920x1080 units)
_sel("position", lambda: [(k, T(n)) for k, n in POSITIONS], "top_center")
cfg.pos_x = ConfigInteger(default=240, limits=(0, 1920))
cfg.pos_y = ConfigInteger(default=24, limits=(0, 1080))
_sel("margin", lambda: [("%d" % v, "%d px" % v) for v in range(0, 124, 4)], "24")
_sel("width", lambda: [("%d" % v, "%d px" % v) for v in range(300, 1940, 20)], "1440")
_sel("height", lambda: [("%d" % v, "%d px" % v) for v in range(34, 162, 2)], "60")

# Shape
_sel("shape", lambda: [("rect", T("Rectangle")), ("round", T("Rounded")), ("pill", T("Pill")), ("slant", T("Slanted")),
                       ("tab", T("Tab (rounded top)")), ("leaf", T("Leaf")), ("squircle", T("Squircle (Apple)")),
                       ("auto", T("Auto (changes)"))], "round")
_sel("radius", lambda: [("%d" % v, "%d px" % v) for v in range(0, 62, 2)], "16")
_sel("border", lambda: [("0", T("None"))] + [("%d" % v, "%d px" % v) for v in (1, 2, 3, 4)], "0")
_sel("bg_style", lambda: [("solid", T("Solid")), ("gradient", T("Gradient")), ("glass", T("Glass")),
                          ("liquid", T("Liquid Glass (Apple)")), ("auto", T("Auto (changes)"))], "glass")
_sel("opacity", lambda: [("%d" % v, "%d%%" % v) for v in range(30, 105, 5)], "90")
_sel("stripes", lambda: [("none", T("None")), ("left", T("Left")), ("right", T("Right")), ("both", T("Both sides")),
                         ("top", T("Top")), ("bottom", T("Bottom")), ("auto", T("Auto (changes)"))], "both")
_sel("stripe_w", lambda: [("%d" % v, "%d px" % v) for v in range(2, 17)], "6")
cfg.separators = ConfigYesNo(default=True)
_sel("box_shape", lambda: [("rect", T("Rectangle")), ("round", T("Rounded")), ("pill", T("Pill")),
                           ("squircle", T("Squircle (Apple)")), ("none", T("None")), ("auto", T("Auto (changes)"))], "round")
_sel("badge_shape", lambda: [("rect", T("Rectangle")), ("round", T("Rounded")), ("pill", T("Pill")),
                             ("squircle", T("Squircle (Apple)")), ("none", T("None")), ("auto", T("Auto (changes)"))], "pill")
_sel("logo_plate", lambda: [("none", T("None")), ("circle", T("Circle")), ("round", T("Rounded square")), ("auto", T("Auto (changes)"))], "none")

# Colours
_sel("theme", lambda: [(k, T(n)) for k, n, _v in THEMES] + [("simple", T("From Simple settings")),
                                                        ("auto", T("Auto (changes)")), ("custom", T("Custom"))],
     DEFAULT_THEME)


def _palette_choices():
    return [(h, native(ar if LANG == "ar" else en)) for h, en, ar in PALETTE]


for _role in ROLES:
    _sel("c_" + _role, _palette_choices, THEME_BY_KEY[DEFAULT_THEME][_role])

# Auto style: settings set to "auto" (or everything, with the random look) change on their own
cfg.auto_random = ConfigYesNo(default=False)
_sel("auto_every", lambda: [("%d" % v, native(_("%d min") % v)) for v in (1, 2, 5, 10, 15, 30, 60)], "5")
_sel("auto_order", lambda: [("turn", T("In turn")), ("random", T("At random"))], "turn")

# What changes: setting -> its choices (the order used "in turn")
AUTO_KEYS = [
    ("theme", [k for k, _n, _v in THEMES]),
    ("layout", ["compact", "classic", "scoreboard"]),
    ("shape", ["round", "squircle", "pill", "slant", "tab", "leaf", "rect"]),
    ("bg_style", ["glass", "liquid", "gradient", "solid"]),
    ("stripes", ["both", "left", "none", "bottom", "right", "top"]),
    ("box_shape", ["round", "squircle", "pill", "rect"]),
    ("badge_shape", ["pill", "squircle", "round", "rect"]),
    ("logo_plate", ["none", "circle", "round"]),
]
# the random look also changes these
RANDOM_EXTRA = [("radius", ["10", "14", "16", "20", "24", "28"]), ("border", ["0", "0", "1", "2"]),
                ("separators", [True, False])]

# Start (from the plugin list)
cfg.splash = ConfigYesNo(default=True)
cfg.to_tv = ConfigYesNo(default=True)
cfg.tip_shown = ConfigYesNo(default=False)       # the one-time "press MENU" tip

# Simple settings: the colours of the Apple looks (theme "From Simple settings")
_sel("simple_appearance", lambda: [(k, T(n)) for k, n in SIMPLE_APPEARANCE], "dark")
_sel("simple_accent", lambda: [(k, T(n)) for k, n in SIMPLE_ACCENTS], "multi")

# Updates (GitHub)
cfg.update_check = ConfigYesNo(default=True)

# Receiver (shared with SimplySports): daily registration in SimplySports' Firebase
cfg.register = ConfigYesNo(default=True)
cfg.reg_uid = ConfigText(default="", fixed_size=False)      # the account the last record was written for
cfg.reg_day = ConfigText(default="", fixed_size=False)      # YYYY-MM-DD of the last record

# Animations
cfg.fx = ConfigYesNo(default=True)
cfg.fx_goal = ConfigYesNo(default=True)
cfg.fx_var = ConfigYesNo(default=True)
cfg.fx_red = ConfigYesNo(default=True)
cfg.fx_whistle = ConfigYesNo(default=True)
_sel("fx_speed", lambda: [("slow", T("Slow")), ("normal", T("Normal")), ("fast", T("Fast"))], "normal")
_sel("fx_path", lambda: [("match", T("The match's part of the bar")), ("bar", T("The whole bar"))], "match")
_sel("fx_side", lambda: [("auto", T("Away from the screen edge")), ("below", T("Below the bar")),
                         ("above", T("Above the bar"))], "auto")
cfg.fx_text = ConfigYesNo(default=True)
cfg.fx_confetti = ConfigYesNo(default=True)

# Text
_FONTS = scan_fonts()


def _font_choices():
    import os
    return [("skin", T("Skin font"))] + [(p, native(os.path.splitext(os.path.basename(p))[0])) for p in _FONTS]


_sel("font", _font_choices, "skin")
_sel("text_size", lambda: [("%d" % v, "%d%%" % v) for v in range(70, 165, 5)], "100")
_BUILDERS.append((cfg.language, lambda: [("auto", T("Automatic")), ("en", "English"), ("ar", u"العربية" if not PY2 else u"العربية".encode("utf-8"))]))


def refresh_labels():
    """Rebuild the text of every choice after a language change."""
    set_lang(resolve_lang())
    for el, builder in _BUILDERS:
        try:
            v = el.value
            el.setChoices(builder(), default=el.default)
            el.value = v
        except Exception:
            pass


def apply_theme(key):
    vals = THEME_BY_KEY.get(key)
    if not vals:
        return False
    for role in ROLES:
        getattr(cfg, "c_" + role).value = vals[role]
    return True


def matching_theme():
    """Theme whose colours are exactly the current ones, else 'custom'."""
    cur = dict((r, getattr(cfg, "c_" + r).value) for r in ROLES)
    for k, _n, vals in THEMES:
        if vals == cur:
            return k
    return "custom"


def all_elements():
    """Every setting of the bar. Enigma2 keeps a section's settings in content.items, where
    dir() does not see them: saving and cancelling must go through that list."""
    items = getattr(getattr(cfg, "content", None), "items", None)
    if isinstance(items, dict):
        pairs = sorted(items.items())
    else:
        pairs = [(n, getattr(cfg, n, None)) for n in dir(cfg) if not n.startswith("_")]
    return [el for _n, el in pairs if hasattr(el, "value") and hasattr(el, "save")]


def options():
    """Plain snapshot of every setting, for the layout and the controller."""
    c = cfg
    num = lambda el: int(el.value)
    dark = None
    if c.theme.value == "simple":
        dark = simple_is_dark(c.simple_appearance.value)
        colors = simple_colors(look_of(dict((k, getattr(c, k).value) for k in LOOK_KEYS)), dark,
                               c.simple_accent.value)
    else:
        colors = dict((r, getattr(c, "c_" + r).value) for r in ROLES)
    return {
        "league_source": c.league_source.value, "leagues": c.leagues.value,
        "show_live": c.show_live.value, "show_upcoming": c.show_upcoming.value,
        "show_finished": c.show_finished.value, "window": c.window.value,
        "favourites": c.favourites.value, "order": c.order.value, "max": num(c.max_matches),
        "empty": c.empty.value,
        "layout": c.layout.value, "slots": num(c.slots), "rotate": num(c.rotate), "names": c.names.value,
        "show_logos": c.show_logos.value, "show_league": c.show_league.value, "show_cards": c.show_cards.value,
        "goal_flash": c.goal_flash.value, "show_pager": c.show_pager.value,
        "nav_keys": c.nav_keys.value, "exit_closes": c.exit_closes.value, "hide_banner": c.hide_banner.value,
        "over_screens": c.over_screens.value, "autostart": c.autostart.value, "refresh": num(c.refresh),
        "clock": c.clock.value,
        "position": c.position.value, "pos_x": int(c.pos_x.value), "pos_y": int(c.pos_y.value),
        "margin": num(c.margin), "width": num(c.width), "height": num(c.height),
        "shape": c.shape.value, "radius": num(c.radius), "border": num(c.border), "bg_style": c.bg_style.value,
        "opacity": num(c.opacity), "stripes": c.stripes.value, "stripe_w": num(c.stripe_w),
        "separators": c.separators.value, "box_shape": c.box_shape.value, "badge_shape": c.badge_shape.value,
        "logo_plate": c.logo_plate.value,
        "colors": colors, "simple_dark": dark, "timeline": c.timeline.value,
        "font": c.font.value, "text_size": num(c.text_size), "lang": LANG,
        "fx": c.fx.value, "fx_goal": c.fx_goal.value, "fx_var": c.fx_var.value, "fx_red": c.fx_red.value,
        "fx_whistle": c.fx_whistle.value, "fx_speed": c.fx_speed.value, "fx_path": c.fx_path.value,
        "fx_side": c.fx_side.value, "fx_text": c.fx_text.value, "fx_confetti": c.fx_confetti.value,
        "theme": c.theme.value, "auto_random": c.auto_random.value, "auto_every": num(c.auto_every),
        "auto_order": c.auto_order.value, "splash": c.splash.value, "to_tv": c.to_tv.value,
        "update_check": c.update_check.value, "share_ss": c.share_ss.value, "register": c.register.value,
    }


def auto_active(o):
    """Settings that change on their own: [(key, choices)]. A vertical bar keeps its layout."""
    if o.get("auto_random"):
        keys = AUTO_KEYS + RANDOM_EXTRA
        return [kv for kv in keys if kv[0] != "layout"] if o.get("layout") == "vertical" else keys
    return [(k, v) for k, v in AUTO_KEYS if o.get(k) == "auto"]


APPLE_LOOK = {"shape": "squircle", "radius": "24", "bg_style": "liquid", "opacity": "80", "stripes": "none",
              "border": "0", "box_shape": "squircle", "badge_shape": "pill", "logo_plate": "none",
              "theme": "liquid_dark"}


def apply_apple_look():
    """Apple's Liquid Glass look in one go (shape, background, parts and colours)."""
    for k, v in APPLE_LOOK.items():
        getattr(cfg, k).value = v
    cfg.auto_random.value = False
    apply_theme(APPLE_LOOK["theme"])


# ---------------------------------------------------------------------------
# Simple settings
# ---------------------------------------------------------------------------
def _mix(a, b, t):
    """Hex colour between a (t=0) and b (t=1)."""
    ca, cb = DRAW.hex_rgb(a), DRAW.hex_rgb(b)
    return "%02X%02X%02X" % tuple(int(round(x + (y - x) * t)) for x, y in zip(ca, cb))


def simple_is_dark(appearance, hour=None):
    if appearance == "light":
        return False
    if appearance == "auto":
        hour = time.localtime().tm_hour if hour is None else hour
        return not (DAY_HOURS[0] <= hour < DAY_HOURS[1])
    return True


def simple_colors(look, dark, accent):
    """Colours of the Apple looks: system greys, the accent colour only where it means
    something (stripes, the timeline, goals), red for live."""
    light_hex, dark_hex = ACCENT_HEX.get(accent, ACCENT_HEX["blue"])
    acc = dark_hex if dark else light_hex
    goal = ("FFD600" if dark else "FFCC00") if accent in ("multi", "graphite") else acc
    if dark:
        c = {"bg1": "3A3A3C", "bg2": "1C1C1E", "border": "8E8E93", "text": "FFFFFF", "league": "AEAEB2",
             "box": "48484A", "box_text": "FFFFFF", "live": "E9152D", "live_text": "FFFFFF", "pre": "2C2C2E",
             "pre_text": "FFFFFF", "post": "48484A", "post_text": "FFFFFF", "plate": "F2F2F7"}
        if look == "clear":
            c.update(bg1="1C1C1E", bg2="000000")
        elif look == "solid":
            c.update(bg1="1C1C1E", bg2="1C1C1E", pre="3A3A3C")
        elif look == "broadcast":
            c.update(bg1="2C2C2E", bg2="000000", box="FFFFFF", box_text="1C1C1E")
        elif look == "tinted":
            c.update(bg1=_mix(acc, "1C1C1E", 0.58), bg2=_mix(acc, "000000", 0.80), box=_mix(acc, "1C1C1E", 0.56),
                     pre=_mix(acc, "1C1C1E", 0.72), post=_mix(acc, "1C1C1E", 0.62), league="E5E5EA")
    else:
        c = {"bg1": "F2F2F7", "bg2": "E5E5EA", "border": "AEAEB2", "text": "1C1C1E", "league": "636366",
             "box": "FFFFFF", "box_text": "1C1C1E", "live": "E9152D", "live_text": "FFFFFF", "pre": "D1D1D6",
             "pre_text": "1C1C1E", "post": "C7C7CC", "post_text": "1C1C1E", "plate": "FFFFFF"}
        if look == "clear":
            c.update(bg1="FFFFFF", bg2="F2F2F7")
        elif look == "solid":
            c.update(bg1="F2F2F7", bg2="F2F2F7")
        elif look == "broadcast":
            c.update(bg1="FFFFFF", bg2="E5E5EA", box="1C1C1E", box_text="FFFFFF")
        elif look == "tinted":
            c.update(bg1=_mix(acc, "FFFFFF", 0.80), bg2=_mix(acc, "F2F2F7", 0.68), pre=_mix(acc, "FFFFFF", 0.55),
                     post=_mix(acc, "C7C7CC", 0.75), league="3A3A3C")
    for k in ("box_text", "pre_text", "post_text"):
        c[k] = DRAW.text_on(c[k[:-5]], "FFFFFF", "1C1C1E")
    c.update(accent1=acc, accent2=acc, goal=goal)
    return c


def look_of(values):
    """The Simple look these shape options make, or None."""
    for key, _label, params, _layout, _theme in SIMPLE_LOOKS:
        want = dict(LOOK_COMMON, **params)
        if all(("%s" % values.get(k)) == want[k] for k in LOOK_KEYS):
            return key
    return None


def nearest_palette(hx):
    r, g, b = DRAW.hex_rgb(hx)
    return min(PALETTE_HEX, key=lambda p: sum((u - v) ** 2 for u, v in zip(DRAW.hex_rgb(p), (r, g, b))))


def colours_to_custom():
    """Keep what is on screen when leaving the Simple colours for a custom theme."""
    cur = simple_colors(look_of(dict((k, getattr(cfg, k).value) for k in LOOK_KEYS)),
                        simple_is_dark(cfg.simple_appearance.value), cfg.simple_accent.value)
    for r in ROLES:
        getattr(cfg, "c_" + r).value = nearest_palette(cur[r])


def _look_layout(key):
    for k, _l, _p, layout, _t in SIMPLE_LOOKS:
        if k == key:
            return layout
    return "compact"


def simple_state():
    """What Simple settings shows now: key -> choice, "custom" where the advanced settings
    say something else."""
    c = cfg
    vals = dict((k, getattr(c, k).value) for k in LOOK_KEYS)
    st = {}
    look = look_of(vals)
    if c.auto_random.value:
        look = "random"
    elif look is not None:
        theme = [t for k, _l, _p, _lay, t in SIMPLE_LOOKS if k == look][0]
        layout_ok = c.layout.value in (_look_layout(look), "vertical")
        theme_ok = c.theme.value == theme if theme != "simple" else True
        if not (layout_ok and theme_ok):
            look = None
    st["look"] = look or "custom"
    simple = c.theme.value == "simple"
    st["appearance"] = c.simple_appearance.value if simple else "custom"
    st["accent"] = c.simple_accent.value if simple else "custom"
    st["size"] = "custom"
    for k, _l, h in SIMPLE_SIZES:
        if int(c.height.value) == h and c.text_size.value == "100":
            st["size"] = k
    st["position"] = "custom"
    vertical = c.layout.value == "vertical"
    for k, _l, pos, vert in SIMPLE_POSITIONS:
        if c.position.value == pos and vert == vertical:
            st["position"] = k
    st["slots"] = c.slots.value
    m = (c.show_live.value, c.show_upcoming.value, c.show_finished.value, c.window.value, c.favourites.value)
    st["matches"] = "custom"
    for k, _l, want in SIMPLE_MATCHES:
        if m == want:
            st["matches"] = k
    if not c.fx.value:
        st["fx"] = "off"
    elif c.fx_goal.value and c.fx_var.value and c.fx_red.value and c.fx_whistle.value:
        st["fx"] = "all"
    elif c.fx_goal.value and c.fx_var.value and not c.fx_red.value and not c.fx_whistle.value:
        st["fx"] = "goals"
    else:
        st["fx"] = "custom"
    st["timeline"] = {"on": "on", "off": "off"}.get(c.timeline.value, "custom")
    return st


def simple_choices(key, st=None):
    """[(value, label)] for a Simple setting (with "Custom" when that is the current state)."""
    st = st or simple_state()
    if key == "look":
        out = [(k, l) for k, l, _p, _lay, _t in SIMPLE_LOOKS] + [("random", "Surprise me (changes)")]
    elif key == "appearance":
        out = list(SIMPLE_APPEARANCE)
    elif key == "accent":
        out = list(SIMPLE_ACCENTS)
    elif key == "size":
        out = [(k, l) for k, l, _h in SIMPLE_SIZES]
    elif key == "position":
        out = [(k, l) for k, l, _p, _v in SIMPLE_POSITIONS]
    elif key == "slots":
        top = 6 if cfg.layout.value == "vertical" else 4
        out = [("%d" % n, "%d" % n) for n in range(1, max(top, int(cfg.slots.value)) + 1)]
    elif key == "matches":
        out = [(k, l) for k, l, _w in SIMPLE_MATCHES]
    elif key == "fx":
        out = list(SIMPLE_FX)
    else:
        out = list(SIMPLE_TIMELINE)
    labels = [(k, native(_(l)) if key != "slots" else l) for k, l in out]
    if st.get(key) == "custom":
        labels.append(("custom", native(_("Custom (Advanced settings)"))))
    return labels


def _choose_width(height, slots, vertical):
    if vertical:
        w = 7.0 * height
        lo, hi = 300, 720
    else:
        w = max(560, slots * 12 * height)
        lo, hi = 300, 1880
    return "%d" % max(lo, min(hi, int(round(w / 20.0)) * 20))


def simple_geometry(pos=None):
    """Layout, position and width for the Simple position, size and number of matches."""
    c = cfg
    if pos is None:
        pos = simple_state()["position"]
    entry = [e for e in SIMPLE_POSITIONS if e[0] == pos]
    if entry:
        _k, _l, position, vertical = entry[0]
        c.position.value = position
    else:
        vertical = c.layout.value == "vertical"
    if vertical:
        c.layout.value = "vertical"
    elif c.layout.value == "vertical":
        c.layout.value = _look_layout(look_of(dict((k, getattr(c, k).value) for k in LOOK_KEYS)))
    c.width.value = _choose_width(int(c.height.value), int(c.slots.value), vertical)


def simple_set(key, value):
    """Apply one Simple choice to the advanced settings."""
    c = cfg
    if value == "custom":
        return
    if key == "look":
        if value == "random":
            c.auto_random.value = True
            return
        c.auto_random.value = False
        for k, _l, params, layout, theme in SIMPLE_LOOKS:
            if k == value:
                for name, v in dict(LOOK_COMMON, **params).items():
                    getattr(c, name).value = v
                if c.layout.value != "vertical":
                    c.layout.value = layout
                c.theme.value = theme
                if theme != "simple":
                    apply_theme(theme)
    elif key == "appearance":
        c.simple_appearance.value = value
        c.theme.value = "simple"
    elif key == "accent":
        c.simple_accent.value = value
        c.theme.value = "simple"
    elif key == "size":
        for k, _l, h in SIMPLE_SIZES:
            if k == value:
                c.height.value = "%d" % h
                c.text_size.value = "100"
        simple_geometry()
    elif key == "position":
        vertical = [v for k, _l, _p, v in SIMPLE_POSITIONS if k == value]
        if vertical and vertical[0] and c.layout.value != "vertical" and int(c.slots.value) < 3:
            c.slots.value = "4"                       # a list down the side: a few matches
        elif vertical and not vertical[0] and int(c.slots.value) > 4:
            c.slots.value = "2"
        simple_geometry(value)
    elif key == "slots":
        c.slots.value = "%s" % value
        simple_geometry()
    elif key == "matches":
        for k, _l, want in SIMPLE_MATCHES:
            if k == value:
                (c.show_live.value, c.show_upcoming.value, c.show_finished.value, c.window.value,
                 c.favourites.value) = want
    elif key == "fx":
        c.fx.value = value != "off"
        if value == "all":
            c.fx_goal.value = c.fx_var.value = c.fx_red.value = c.fx_whistle.value = True
        elif value == "goals":
            c.fx_goal.value = c.fx_var.value = True
            c.fx_red.value = c.fx_whistle.value = False
    elif key == "timeline":
        c.timeline.value = value


def simple_recommended():
    for key, value in SIMPLE_RECOMMENDED:
        simple_set(key, value)
