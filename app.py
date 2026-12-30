"""متجر الخريصي لمستحضرات التجميل: FastAPI + SQLite. نسخة محلية معزولة للمعاينة، غير منشورة."""
import csv, hashlib, hmac, html, io, json, math, os, re, secrets, smtplib, sqlite3, threading, time, unicodedata, urllib.request
from email.message import EmailMessage
from contextlib import closing
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.middleware.gzip import GZipMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

BASE = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("DB_PATH", BASE / "store.db"))
UPLOAD_DIR = BASE / "static" / "uploads"
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
SECRET_KEY = os.environ.get("SECRET_KEY", "")
if not SECRET_KEY:
    SECRET_KEY = secrets.token_hex(32)  # تطوير فقط؛ في الإنتاج عيّن SECRET_KEY ثابتًا
MAX_IMAGE = 5 * 1024 * 1024
GOVERNORATES = ["القاهرة","الجيزة","الإسكندرية","القليوبية","الدقهلية","الشرقية","الغربية","المنوفية","البحيرة","كفر الشيخ","دمياط","بورسعيد","الإسماعيلية","السويس","الفيوم","بني سويف","المنيا","أسيوط","سوهاج","قنا","الأقصر","أسوان","البحر الأحمر","الوادي الجديد","مطروح","شمال سيناء","جنوب سيناء"]
PAYMENTS = {"cod": "الدفع عند الاستلام", "vodafone": "فودافون كاش", "instapay": "إنستا باي"}
STATUSES = {"new": "جديد", "confirmed": "تم التأكيد", "preparing": "بيتجهز", "shipped": "تم الشحن", "delivered": "تم التسليم", "cancelled": "ملغي"}

# ---------- اللغة (عربي / English) ----------
GOVERNORATES_EN = {"القاهرة":"Cairo","الجيزة":"Giza","الإسكندرية":"Alexandria","القليوبية":"Qalyubia",
"الدقهلية":"Dakahlia","الشرقية":"Sharqia","الغربية":"Gharbia","المنوفية":"Monufia","البحيرة":"Beheira",
"كفر الشيخ":"Kafr El Sheikh","دمياط":"Damietta","بورسعيد":"Port Said","الإسماعيلية":"Ismailia",
"السويس":"Suez","الفيوم":"Faiyum","بني سويف":"Beni Suef","المنيا":"Minya","أسيوط":"Asyut",
"سوهاج":"Sohag","قنا":"Qena","الأقصر":"Luxor","أسوان":"Aswan","البحر الأحمر":"Red Sea",
"الوادي الجديد":"New Valley","مطروح":"Matrouh","شمال سيناء":"North Sinai","جنوب سيناء":"South Sinai"}
PAYMENTS_I18N = {"ar": PAYMENTS, "en": {"cod":"Cash on delivery","vodafone":"Vodafone Cash","instapay":"InstaPay"}}
STATUSES_I18N = {"ar": STATUSES, "en": {"new":"New","confirmed":"Confirmed","preparing":"Preparing","shipped":"Shipped","delivered":"Delivered","cancelled":"Cancelled"}}

T = {
"ar": {
 "home":"الرئيسية","menu":"القائمة","menu_close":"إغلاق القائمة","wishlist":"المفضلة","nav_reviews":"التقييمات","track":"تتبع طلبك","cart":"السلة","login":"تسجيل الدخول",
 "register":"حساب جديد","account":"حسابي","products":"المنتجات","search_ph":"ابحث عن منتج...","search":"بحث",
 "all":"الكل","sort":"الفرز","sort_new":"الأحدث","sort_price_asc":"السعر: من الأقل","sort_price_desc":"السعر: من الأعلى",
 "sort_available":"المتاح أولًا","available_only":"المتاح فقط","no_products":"لا توجد منتجات مطابقة حاليًا.","empty_search_title":"مفيش منتجات مطابقة","empty_search_text":"جرّب بحثًا تاني أو شيل الفلاتر وشوف كل المنتجات.","clear_filters":"شوف كل المنتجات",
 "hero_title":"جمالك يبدأ من روتين بسيط","hero_text":"منتجات عناية بالبشرة والشعر والمكياج والعطور، مختارة بعناية لروتين يومي سهل يناسبك. الدفع عند الاستلام وتتبع طلبك من حسابك.",
 "shop_now":"اتسوق دلوقتي","perk_cod":"دفع عند الاستلام","perk_delivery":"توصيل للمحافظات","perk_track":"تتبع الطلب",
 "add_cart":"أضف للسلة","out_stock":"نفدت الكمية","low_stock":"باقي كمية قليلة","in_stock":"متاح","available_n":"متاح",
 "not_found":"غير موجود","page_not_found":"الصفحة مش موجودة","page_not_found_text":"الرابط ده مش موجود أو اتنقل. ارجع للرئيسية وكمّل تسوق.","skip_to_content":"تخطي للمحتوى","product_gone":"المنتج غير موجود أو غير منشور.","related":"منتجات ذات صلة","qty":"الكمية","decrease_qty":"تقليل الكمية","increase_qty":"زيادة الكمية","view_image":"عرض الصورة",
 "go_cart":"روح للسلة","cod_available":"الدفع عند الاستلام متاح","delivery_all":"توصيل لكل المحافظات","account_saved":"كل عميل بحسابه وطلباته محفوظة",
 "loading":"جاري التحميل...","wish_empty":"المفضلة فاضية.","empty_wish_title":"المفضلة فاضية","empty_wish_text":"دوس على القلب في أي منتج عشان تحفظه هنا وترجعله بسرعة.",
 "product":"المنتج","price":"السعر","status":"الحالة","move_cart":"انقل للسلة","delete":"حذف",
 "cart_title":"سلة الشراء","loading_cart":"جاري تحميل السلة...","checkout":"إتمام الطلب","continue":"كمّل تسوق",
 "cart_empty":"السلة فاضية.","empty_cart_title":"السلة فاضية","empty_cart_text":"لسه ما ضفتش أي منتج. شوف المنتجات وضيف اللي يعجبك.","see_products":"شوف المنتجات","total_before_shipping":"الإجمالي قبل الشحن",
 "full_name":"الاسم بالكامل","mobile":"رقم الموبايل (مصري)","governorate":"المحافظة","choose_gov":"اختر المحافظة",
 "shipping":"الشحن","city":"المدينة / المركز","address":"العنوان بالتفصيل","coupon_opt":"كود الخصم (اختياري)",
 "coupon_ph":"مثال: BEAUTY10","apply":"تطبيق","notes_opt":"ملاحظات (اختياري)","pay_method":"طريقة الدفع",
 "unavailable_now":"غير متاح حاليًا","confirm_order":"تأكيد الطلب","subtotal":"المجموع","coupon_discount":"خصم الكوبون",
 "total":"الإجمالي","back_store":"ارجع للمتجر","coupon_applied":"اتطبق الكوبون ✓ خصم","coupon_bad":"الكوبون غير صحيح",
 "problem":"حصلت مشكلة، راجع البيانات","order_done":"تم استلام طلبك ✅","order_code":"رقم الطلب","order_no_ph":"مثال: 3",
 "keep_code":"احتفظ برقم الطلب، وتابعه من حسابك في أي وقت.","track_title":"تتبع طلبك","mobile_plain":"رقم الموبايل",
 "track_btn":"تتبع","order_not_found":"مش لاقيين طلب بالرقم ده. اتأكد من الرقم وحاول تاني.","order_not_yours":"الطلب ده مش بتاعك. اتأكد من رقم طلبك وحاول تاني، أو شوف طلباتك من صفحة حسابك.",
 "create_account":"اعمل حساب جديد","email":"البريد الإلكتروني","password":"كلمة السر","password_min":"كلمة السر (8 حروف على الأقل)",
 "password_confirm":"تأكيد كلمة السر","have_account":"عندك حساب؟","no_account":"لسه معندكش حساب؟",
 "login_id":"الإيميل أو رقم الموبايل","forgot":"نسيت كلمة السر؟","enter":"دخول",
 "verify_title":"تأكيد الإيميل","verify_text":"بعتنا كود تأكيد من 6 أرقام إلى إيميلك. اكتبه هنا عشان تفعّل حسابك.",
 "code":"كود التأكيد","verify_btn":"تأكيد","resend":"إعادة إرسال الكود","resend_sent":"لو الإيميل مسجل ولسه ما اتأكدش، هيوصلك كود جديد خلال دقائق.",
 "forgot_title":"نسيت كلمة السر","forgot_text":"اكتب إيميل حسابك وهنبعتلك كود من 6 أرقام تعيّن بيه كلمة سر جديدة.",
 "send_code":"ابعت الكود","forgot_sent":"لو الإيميل ده مسجل عندنا، هيوصلك كود خلال دقائق. شيّك على البريد الوارد والسبام.",
 "reset_title":"كلمة سر جديدة","new_password":"كلمة السر الجديدة (8 حروف على الأقل)","save_password":"حفظ كلمة السر",
 "email_not_active":"خدمة الإيميل مش مفعّلة حاليًا، فمش هنقدر نبعت كود. جرّب تاني بعدين أو تواصل مع المتجر.",
 "email_send_failed":"ما قدرناش نبعت الإيميل دلوقتي. جرّب إعادة الإرسال بعد شوية.",
 "my_orders":"طلباتي","your_orders":"طلباتك","your_orders_hint":"دي طلباتك انت بس، دوس على أي طلب عشان تفتح تتبعه على طول من غير ما تكتب الرقم.","order_date":"التاريخ","reorder":"اطلب تاني","no_orders":"لسه ما عملتش أي طلب.","empty_orders_title":"لسه ما عملتش أي طلب","empty_orders_text":"أول طلب ليك هيظهر هنا برقمه وحالته خطوة بخطوة.",
 "saved_address":"عنوان التوصيل المحفوظ","save_address":"حفظ العنوان","change_password":"تغيير كلمة السر",
 "current_password":"كلمة السر الحالية","logout":"تسجيل الخروج","show_password":"إظهار كلمة السر","hide_password":"إخفاء كلمة السر","back_account":"رجوع لحسابي","order":"طلب",
 "address_label":"العنوان","payment_label":"الدفع","name_label":"الاسم",
 "email_section":"البريد الإلكتروني","email_verified":"الإيميل مؤكد ✓","email_unverified":"الإيميل لسه ما اتأكدش",
 "add_email":"ضيف إيميلك عشان توصلك تأكيدات الطلبات وتقدر تسترجع كلمة السر",
 "save_email":"حفظ وإرسال كود التأكيد","change_email":"تغيير الإيميل",
 "footer_about":"عناية وجمال وعطور — روتين يومي بسيط يناسب بشرتك وشعرك.",
 "quick_links":"روابط سريعة","pay_delivery":"الدفع والتوصيل",
  "contact":"تواصل معانا","whatsapp":"واتساب","contact_fallback":"من خلال حسابك ومتابعة طلبك في الموقع.",
 "rights":"كل الحقوق محفوظة","see_cart_order":"شوف السلة واطلب","cart_items":"منتج",
 "toast_added":"اتضاف للسلة ✓","toast_max_qty":"دي كل الكمية المتاحة من المنتج ده",
 "toast_wish_add":"اتضاف للمفضلة ♥","toast_wish_remove":"اتشال من المفضلة","toast_coupon":"اتطبق كود الخصم ✓",
 "toast_reorder":"رجعنا منتجات طلبك للسلة ✓","reorder_unavailable":"منتجات الطلب ده مش متاحة حاليًا",
 "tl_new":"تم استلام الطلب","tl_confirmed":"تم التأكيد","tl_preparing":"بيتجهز","tl_shipped":"تم الشحن","tl_delivered":"تم التسليم","tl_cancelled":"تم إلغاء الطلب",
 "desc_default":"مستحضرات تجميل وعناية بالبشرة والشعر ومكياج وعطور، والدفع عند الاستلام متاح.",
 # أخطاء
 "err_name":"اكتب الاسم بالكامل","err_phone":"رقم الموبايل المصري غير صحيح","err_email":"اكتب إيميل صحيح",
 "err_password_len":"كلمة السر لازم تكون 8 حروف على الأقل","err_password_match":"كلمتا السر مش زي بعض",
 "err_phone_taken":"الرقم ده مسجل قبل كده، سجّل دخولك","err_email_taken":"الإيميل ده مسجل قبل كده، سجّل دخولك",
 "err_login":"الإيميل/الموبايل أو كلمة السر غلط","err_attempts":"محاولات كتيرة، حاول بعد 10 دقائق",
 "err_code":"الكود غلط أو انتهت صلاحيته، اطلب كود جديد","err_code_attempts":"محاولات كتيرة على الكود ده، اطلب كود جديد",
 "err_resend_wait":"استنى دقيقة قبل ما تطلب كود جديد","err_code_limit":"طلبت أكواد كتير، حاول بعد ساعة",
 "err_current_password":"كلمة السر الحالية غلط","msg_password_changed":"اتغيرت كلمة السر بنجاح",
 "msg_address_saved":"اتحفظ العنوان بنجاح","msg_email_verified":"اتأكد إيميلك بنجاح ✓",
 "err_login_first":"سجّل دخولك أو اعمل حساب الأول عشان تطلب","err_login_first_short":"سجّل دخولك الأول",
 "err_bad_data":"بيانات غير صالحة","err_address":"اكتب المحافظة والمدينة والعنوان بالتفصيل",
 "err_payment":"طريقة دفع غير صالحة","err_vodafone_off":"فودافون كاش غير متاح حاليًا، اختر الدفع عند الاستلام",
 "err_instapay_off":"إنستا باي غير متاح حاليًا، اختر الدفع عند الاستلام","err_cart_empty":"السلة فاضية",
 "err_cart_bad":"بيانات سلة غير صالحة","err_qty":"كمية غير صالحة","err_gov":"المحافظة غير متاحة للتوصيل حاليًا",
 "err_product_unavailable":"منتج غير متاح في السلة","err_stock":"الكمية المتاحة من «{name}» لا تكفي",
 "err_coupon_used":"كود الخصم وصل لحد الاستخدام","err_order_code":"تعذر إنشاء الطلب، حاول مرة أخرى",
 "err_track_data":"اكتب رقم الطلب","err_coupon_write":"اكتب كود الخصم",
 "err_coupon_bad":"كود الخصم غير صحيح أو موقوف","err_coupon_expired":"كود الخصم انتهت صلاحيته",
 "err_coupon_min":"الكوبون يشتغل على طلبات من {amount} فأكثر",
 "transfer_vodafone":"حوّل على فودافون كاش:","transfer_instapay":"حوّل على إنستا باي:","then_confirm":"ثم أكّد الطلب.",
 "verify_first":"أكّد إيميلك الأول عشان تقدر تدخل وتطلب",
 "reviews":"تقييمات العملاء","rating":"التقييم","write_review":"قيّم المنتج","review_comment":"تعليقك (اختياري)",
 "submit_review":"إرسال التقييم","verified_purchase":"شراء موثّق","no_reviews":"لسه مفيش تقييمات للمنتج ده. التقييم متاح بس للي اشترى واستلم فعلًا.",
 "review_done":"شكرًا! اتسجل تقييمك ✓","review_not_eligible":"التقييم متاح بس بعد ما تستلم طلب فيه المنتج ده.",
 "reviews_empty_title":"لسه مفيش تقييمات","reviews_empty_text":"أول تقييم هيظهر هنا بعد ما عميل يستلم طلبه ويقيّم المنتج. التقييمات عندنا من مشتريات حقيقية ومتسلمة بس.",
 "all_reviews_empty_title":"لسه مفيش تقييمات في المتجر","all_reviews_empty_text":"لما عميل يستلم طلبه ويقيّم منتج، تقييمه هيظهر هنا بشارة «شراء موثّق». مفيش تقييمات مخترعة.",
 "rate_purchases":"قيّم مشترياتك","rate_purchases_text":"المنتجات دي من طلبات اتسلمت ليك ولسه ما قيّمتهاش. دوس على المنتج وقيّمه من صفحته.",
 "rate_purchases_none":"مفيش منتجات مستنية تقييمك دلوقتي. التقييم بيفتح بعد ما طلبك يتسلّم، وهتلاقي المنتجات القابلة للتقييم هنا.",
 "login_to_review":"سجّل دخولك عشان تقيّم مشترياتك","go_my_account":"روح لحسابي","all_reviews":"كل التقييمات",
 "reviews_intro":"تقييمات حقيقية من عملاء استلموا طلباتهم فعلًا، مرتبة بالأحدث.",
 "notify_me":"علّمني لما يتوفر","notify_done":"تمام، هنبعتلك إيميل أول ما يتوفر ✓","notify_login":"سجّل دخولك عشان نعلّمك لما يتوفر",
 "invoice":"الفاتورة","print":"طباعة","recent_viewed":"شوفت ده قبل كده",
 "my_addresses":"عناويني","add_address":"إضافة عنوان","address_name":"اسم العنوان (بيت / شغل)","choose_address":"اختر عنوانًا محفوظًا",
 "new_address":"عنوان جديد","save_this_address":"احفظ العنوان ده في عناويني","default_address":"العنوان الأساسي",
 "returns":"الاسترجاع والاستبدال","return_request":"طلب استرجاع / استبدال","return_kind":"النوع","kind_return":"استرجاع",
 "kind_exchange":"استبدال","return_reason":"سبب الطلب","send_request":"إرسال الطلب","return_sent":"وصلنا طلبك، وهنراجعه ونرد عليك بالإيميل.",
 "return_status":"حالة طلب الاسترجاع","install_app":"تثبيت المتجر كتطبيق",
 "offline_title":"مفيش اتصال بالإنترنت","offline_text":"شكلك أوفلاين دلوقتي. اتأكد من الاتصال وحاول تاني، وسلتك محفوظة على جهازك.",
 "err_coupon_per_customer":"استخدمت كود الخصم ده قبل كده ووصلت لحدك الشخصي",
 "pages_about":"من نحن","pages_shipping":"الشحن والتوصيل","pages_returns":"الاسترجاع والاستبدال",
 "pages_privacy":"سياسة الخصوصية","pages_terms":"الشروط والأحكام","pages_faq":"أسئلة شائعة",
},
"en": {
 "home":"Home","menu":"Menu","menu_close":"Close menu","wishlist":"Wishlist","nav_reviews":"Reviews","track":"Track order","cart":"Cart","login":"Sign in",
 "register":"Create account","account":"My account","products":"Products","search_ph":"Search products...","search":"Search",
 "all":"All","sort":"Sort","sort_new":"Newest","sort_price_asc":"Price: low to high","sort_price_desc":"Price: high to low",
 "sort_available":"Available first","available_only":"Available only","no_products":"No matching products right now.","empty_search_title":"No matching products","empty_search_text":"Try another search, or clear the filters and browse everything.","clear_filters":"Browse all products",
 "hero_title":"Beauty starts with a simple routine","hero_text":"Skincare, hair care, makeup and perfume picked for an easy daily routine. Cash on delivery and order tracking from your account.",
 "shop_now":"Shop now","perk_cod":"Cash on delivery","perk_delivery":"Delivery across Egypt","perk_track":"Order tracking",
 "add_cart":"Add to cart","out_stock":"Out of stock","low_stock":"Only a few left","in_stock":"In stock","available_n":"Available",
 "not_found":"Not found","page_not_found":"Page not found","page_not_found_text":"This link does not exist or has moved. Head back home and keep shopping.","skip_to_content":"Skip to content","product_gone":"This product does not exist or is not published.","related":"Related products","qty":"Quantity","decrease_qty":"Decrease quantity","increase_qty":"Increase quantity","view_image":"View image",
 "go_cart":"Go to cart","cod_available":"Cash on delivery available","delivery_all":"Delivery to all governorates","account_saved":"Every customer has an account with saved orders",
 "loading":"Loading...","wish_empty":"Your wishlist is empty.","empty_wish_title":"Your wishlist is empty","empty_wish_text":"Tap the heart on any product to save it here for later.",
 "product":"Product","price":"Price","status":"Status","move_cart":"Move to cart","delete":"Remove",
 "cart_title":"Shopping cart","loading_cart":"Loading your cart...","checkout":"Checkout","continue":"Continue shopping",
 "cart_empty":"Your cart is empty.","empty_cart_title":"Your cart is empty","empty_cart_text":"You have not added anything yet. Browse the products and add what you like.","see_products":"Browse products","total_before_shipping":"Total before shipping",
 "full_name":"Full name","mobile":"Mobile number (Egypt)","governorate":"Governorate","choose_gov":"Choose governorate",
 "shipping":"Shipping","city":"City / district","address":"Detailed address","coupon_opt":"Discount code (optional)",
 "coupon_ph":"e.g. BEAUTY10","apply":"Apply","notes_opt":"Notes (optional)","pay_method":"Payment method",
 "unavailable_now":"currently unavailable","confirm_order":"Confirm order","subtotal":"Subtotal","coupon_discount":"Coupon discount",
 "total":"Total","back_store":"Back to store","coupon_applied":"Coupon applied ✓ discount","coupon_bad":"Invalid coupon",
 "problem":"Something went wrong, please check your details","order_done":"Order received ✅","order_code":"Order number","order_no_ph":"e.g. 3",
 "keep_code":"Keep this order number and track it from your account anytime.","track_title":"Track your order","mobile_plain":"Mobile number",
 "track_btn":"Track","order_not_found":"We could not find an order with this number. Check the number and try again.","order_not_yours":"This order is not yours. Check your order number and try again, or see your orders on your account page.",
 "create_account":"Create a new account","email":"Email address","password":"Password","password_min":"Password (at least 8 characters)",
 "password_confirm":"Confirm password","have_account":"Already have an account?","no_account":"New here?",
 "login_id":"Email or mobile number","forgot":"Forgot your password?","enter":"Sign in",
 "verify_title":"Verify your email","verify_text":"We sent a 6-digit verification code to your email. Enter it here to activate your account.",
 "code":"Verification code","verify_btn":"Verify","resend":"Resend code","resend_sent":"If this email is registered and not yet verified, a new code will arrive within minutes.",
 "forgot_title":"Forgot password","forgot_text":"Enter your account email and we will send a 6-digit code to set a new password.",
 "send_code":"Send code","forgot_sent":"If this email is registered with us, a code will arrive within minutes. Check your inbox and spam folder.",
 "reset_title":"New password","new_password":"New password (at least 8 characters)","save_password":"Save password",
 "email_not_active":"Email sending is not activated yet, so we cannot send a code. Please try again later or contact the store.",
 "email_send_failed":"We could not send the email right now. Please try resending in a little while.",
 "my_orders":"My orders","your_orders":"Your orders","your_orders_hint":"These are your orders only. Tap any order to open its tracking right away, no number to type.","order_date":"Date","reorder":"Order again","no_orders":"You have not placed any orders yet.","empty_orders_title":"No orders yet","empty_orders_text":"Your first order will appear here with its number and status, step by step.",
 "saved_address":"Saved delivery address","save_address":"Save address","change_password":"Change password",
 "current_password":"Current password","logout":"Sign out","show_password":"Show password","hide_password":"Hide password","back_account":"Back to my account","order":"Order",
 "address_label":"Address","payment_label":"Payment","name_label":"Name",
 "email_section":"Email address","email_verified":"Email verified ✓","email_unverified":"Email not verified yet",
 "add_email":"Add your email to receive order confirmations and recover your password",
 "save_email":"Save and send verification code","change_email":"Change email",
 "footer_about":"Care, beauty and perfume — a simple daily routine for your skin and hair.",
 "quick_links":"Quick links","pay_delivery":"Payment & delivery",
  "contact":"Contact us","whatsapp":"WhatsApp","contact_fallback":"Through your account and order tracking on this site.",
 "rights":"All rights reserved","see_cart_order":"View cart & order","cart_items":"items",
 "toast_added":"Added to cart ✓","toast_max_qty":"That is all the available stock of this product",
 "toast_wish_add":"Added to wishlist ♥","toast_wish_remove":"Removed from wishlist","toast_coupon":"Discount code applied ✓",
 "toast_reorder":"Your previous order is back in the cart ✓","reorder_unavailable":"Those products are not available right now",
 "tl_new":"Order received","tl_confirmed":"Confirmed","tl_preparing":"Preparing","tl_shipped":"Shipped","tl_delivered":"Delivered","tl_cancelled":"Order cancelled",
 "desc_default":"Cosmetics, skincare, hair care, makeup and perfume, with cash on delivery available.",
 "err_name":"Please enter your full name","err_phone":"Invalid Egyptian mobile number","err_email":"Please enter a valid email",
 "err_password_len":"Password must be at least 8 characters","err_password_match":"Passwords do not match",
 "err_phone_taken":"This mobile is already registered, please sign in","err_email_taken":"This email is already registered, please sign in",
 "err_login":"Wrong email/mobile or password","err_attempts":"Too many attempts, try again in 10 minutes",
 "err_code":"Wrong or expired code, please request a new one","err_code_attempts":"Too many attempts on this code, please request a new one",
 "err_resend_wait":"Please wait a minute before requesting a new code","err_code_limit":"Too many codes requested, try again in an hour",
 "err_current_password":"Current password is wrong","msg_password_changed":"Password changed successfully",
 "msg_address_saved":"Address saved successfully","msg_email_verified":"Your email is verified ✓",
 "err_login_first":"Sign in or create an account first to place an order","err_login_first_short":"Sign in first",
 "err_bad_data":"Invalid data","err_address":"Please enter governorate, city and detailed address",
 "err_payment":"Invalid payment method","err_vodafone_off":"Vodafone Cash is currently unavailable, choose cash on delivery",
 "err_instapay_off":"InstaPay is currently unavailable, choose cash on delivery","err_cart_empty":"Your cart is empty",
 "err_cart_bad":"Invalid cart data","err_qty":"Invalid quantity","err_gov":"Delivery to this governorate is currently unavailable",
 "err_product_unavailable":"A product in your cart is unavailable","err_stock":"Not enough stock of “{name}”",
 "err_coupon_used":"This discount code has reached its usage limit","err_order_code":"Could not create the order, please try again",
 "err_track_data":"Enter the order number","err_coupon_write":"Enter the discount code",
 "err_coupon_bad":"Invalid or disabled discount code","err_coupon_expired":"This discount code has expired",
 "err_coupon_min":"This coupon works on orders of {amount} or more",
 "transfer_vodafone":"Transfer via Vodafone Cash:","transfer_instapay":"Transfer via InstaPay:","then_confirm":"then confirm your order.",
 "verify_first":"Verify your email first so you can sign in and order",
 "reviews":"Customer reviews","rating":"Rating","write_review":"Review this product","review_comment":"Your comment (optional)",
 "submit_review":"Submit review","verified_purchase":"Verified purchase","no_reviews":"No reviews yet. Reviews are only open to customers who bought and received this product.",
 "review_done":"Thank you! Your review was saved ✓","review_not_eligible":"Reviews open after you receive an order containing this product.",
 "reviews_empty_title":"No reviews yet","reviews_empty_text":"The first review will appear here after a customer receives their order and reviews this product. Reviews here come only from real, delivered purchases.",
 "all_reviews_empty_title":"No reviews in the store yet","all_reviews_empty_text":"When a customer receives an order and reviews a product, their review will appear here with a Verified purchase badge. No invented reviews.",
 "rate_purchases":"Review your purchases","rate_purchases_text":"These products are from orders delivered to you that you have not reviewed yet. Tap a product to review it on its page.",
 "rate_purchases_none":"Nothing is waiting for your review right now. Reviews open after your order is delivered, and reviewable products will appear here.",
 "login_to_review":"Sign in to review your purchases","go_my_account":"Go to my account","all_reviews":"All reviews",
 "reviews_intro":"Real reviews from customers who actually received their orders, newest first.",
 "notify_me":"Notify me when available","notify_done":"Done, we will email you when it is back ✓","notify_login":"Sign in so we can notify you",
 "invoice":"Invoice","print":"Print","recent_viewed":"Recently viewed",
 "my_addresses":"My addresses","add_address":"Add address","address_name":"Address name (home / work)","choose_address":"Choose a saved address",
 "new_address":"New address","save_this_address":"Save this address to my address book","default_address":"Default address",
 "returns":"Returns & exchanges","return_request":"Request a return / exchange","return_kind":"Type","kind_return":"Return",
 "kind_exchange":"Exchange","return_reason":"Reason","send_request":"Send request","return_sent":"We received your request and will reply by email.",
 "return_status":"Return request status","install_app":"Install the store app",
 "offline_title":"No internet connection","offline_text":"You appear to be offline. Check your connection and try again; your cart is saved on this device.",
 "err_coupon_per_customer":"You have already used this code up to your personal limit",
 "pages_about":"About us","pages_shipping":"Shipping & delivery","pages_returns":"Returns & exchanges",
 "pages_privacy":"Privacy policy","pages_terms":"Terms & conditions","pages_faq":"FAQ",
}}

def lang_of(request):
    try:
        q = request.query_params.get("lang", "")
        if q in ("ar", "en"):
            return q
        v = request.cookies.get("lang", "ar")
    except Exception:
        v = "ar"
    return v if v in ("ar", "en") else "ar"

def t(lang, key, **kw):
    s = T.get(lang, T["ar"]).get(key) or T["ar"].get(key, key)
    return s.format(**kw) if kw else s

def gov_label(name, lang):
    return GOVERNORATES_EN.get(name, name) if lang == "en" else name

def pay_label(method, lang):
    return PAYMENTS_I18N.get(lang, PAYMENTS).get(method, method)

def status_label(status, lang):
    return STATUSES_I18N.get(lang, STATUSES).get(status, status)

def order_label(order_no):
    """رقم الطلب العام المتسلسل كما يظهر للعميل: #1، #2، ..."""
    try:
        n = int(order_no)
    except (TypeError, ValueError):
        return str(order_no or "")
    return f"#{n}" if n > 0 else ""

def parse_order_ref(raw):
    """يقبل رقم الطلب (3 أو #3 أو أرقام عربية) أو الكود الطويل القديم ORD-... للتوافق.
    يرجع ('no', int) أو ('code', str) أو (None, None)."""
    if isinstance(raw, bool):
        return None, None
    if isinstance(raw, int):
        return ("no", raw) if raw > 0 else (None, None)
    s = str(raw or "").strip().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    s = re.sub(r"\s+", "", s)
    if s.startswith("#"):
        s = s[1:]
    if s.isdigit():
        n = int(s)
        return ("no", n) if n > 0 else (None, None)
    code = s.upper()
    if re.fullmatch(r"ORD-[A-Z0-9-]{3,35}", code):
        return "code", code
    return None, None

SITE_URL = os.environ.get("SITE_URL", "http://127.0.0.1:8010").rstrip("/")

# ---------- الإيميل (SMTP من متغيرات البيئة) ----------
def smtp_configured():
    return bool(os.environ.get("SMTP_HOST") and os.environ.get("SMTP_FROM"))

def send_email(to, subject, text, html_body=""):
    """يرسل إيميلًا عبر SMTP المضبوط في البيئة. يرجع True/False دون كشف أسرار."""
    if not smtp_configured() or not to:
        print("email not sent: SMTP not configured", flush=True)
        return False
    host = os.environ["SMTP_HOST"]; port = int(os.environ.get("SMTP_PORT", "587"))
    user = os.environ.get("SMTP_USER", ""); password = os.environ.get("SMTP_PASSWORD", "")
    sender = os.environ["SMTP_FROM"]; mode = os.environ.get("SMTP_TLS", "starttls").lower()
    msg = EmailMessage()
    msg["From"] = sender; msg["To"] = to; msg["Subject"] = subject
    msg.set_content(text)
    if html_body:
        msg.add_alternative(html_body, subtype="html")
    try:
        if mode == "ssl":
            server = smtplib.SMTP_SSL(host, port, timeout=15)
        else:
            server = smtplib.SMTP(host, port, timeout=15)
        with server:
            if mode == "starttls":
                server.starttls()
            if user:
                server.login(user, password)
            server.send_message(msg)
        return True
    except Exception as e:
        print(f"email send failed: {type(e).__name__}", flush=True)
        return False

def send_email_async(to, subject, text, html_body=""):
    threading.Thread(target=send_email, args=(to, subject, text, html_body), daemon=True).start()

def normalize_email(raw):
    s = str(raw or "").strip().lower()
    return s if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]{2,}", s) and len(s) <= 254 else None

def _code_hash(user_id, purpose, code):
    return sign_value(f"emailcode:{user_id}:{purpose}:{code}")

DEV_CODES = {}
def dev_code_enabled():
    """وضع تطوير محلي فقط: DEV_EMAIL_CODE=1 يعرض الكود بدل الإيميل. لا تفعّله عند النشر."""
    return os.environ.get("DEV_EMAIL_CODE", "") == "1" and not smtp_configured()

def create_and_send_code(user_id, email, purpose, lang):
    """ينشئ كودًا جديدًا (يبطل القديم) ويرسله. يرجع (ok, error_key)."""
    if not smtp_configured() and not dev_code_enabled():
        return False, "email_not_active"
    now = datetime.now(timezone.utc)
    with closing(db()) as c:
        c.execute("BEGIN IMMEDIATE")
        last = c.execute("""SELECT created_at FROM email_codes WHERE user_id=? AND purpose=?
                            ORDER BY id DESC LIMIT 1""", (user_id, purpose)).fetchone()
        if last:
            age = (now - datetime.fromisoformat(last["created_at"])).total_seconds()
            if age < 60:
                c.rollback(); return False, "err_resend_wait"
        hour_ago = (now - timedelta(hours=1)).isoformat()
        n = c.execute("""SELECT COUNT(*) FROM email_codes WHERE user_id=? AND created_at>?""",
                      (user_id, hour_ago)).fetchone()[0]
        if n >= 5:
            c.rollback(); return False, "err_code_limit"
        code = f"{secrets.randbelow(1000000):06d}"
        c.execute("DELETE FROM email_codes WHERE user_id=? AND purpose=?", (user_id, purpose))
        c.execute("""INSERT INTO email_codes(user_id,purpose,code_hash,expires_at,attempts,created_at)
                     VALUES(?,?,?,?,0,?)""",
                  (user_id, purpose, _code_hash(user_id, purpose, code),
                   (now + timedelta(minutes=10)).isoformat(), now.isoformat()))
        c.commit()
    if purpose == "verify":
        subject = "كود تأكيد إيميلك في الخريصي" if lang == "ar" else "Your الخريصي email verification code"
        intro = "كود تأكيد حسابك في الخريصي هو:" if lang == "ar" else "Your الخريصي verification code is:"
    else:
        subject = "كود إعادة تعيين كلمة السر في الخريصي" if lang == "ar" else "Your الخريصي password reset code"
        intro = "كود إعادة تعيين كلمة السر في الخريصي هو:" if lang == "ar" else "Your الخريصي password reset code is:"
    note = ("الكود صالح لمدة 10 دقائق. لو ما طلبتش الكود ده تجاهل الرسالة."
            if lang == "ar" else "The code is valid for 10 minutes. If you did not request it, ignore this email.")
    text = f"{intro}\n\n{code}\n\n{note}\n{SITE_URL}"
    inner = (f'<p style="margin:0 0 14px">{esc(intro)}</p>'
             f'<div style="background:#fff5f6;border:1px solid #f3d7dd;border-radius:14px;padding:18px;text-align:center;'
             f'font-size:34px;font-weight:900;letter-spacing:8px;color:#5b2333" dir="ltr">{code}</div>'
             f'<p style="color:#5b6472;margin:14px 0 0">{esc(note)}</p>')
    html_body = email_shell(lang, inner, "الخريصي", SITE_URL)
    if dev_code_enabled():
        DEV_CODES[(email, purpose)] = code
        print(f"[DEV] verification code for {email}: {code}", flush=True)
        return True, ""
    if not send_email(email, subject, text, html_body):
        return False, "email_send_failed"
    return True, ""

def verify_email_code(user_id, purpose, code):
    """يتحقق من الكود؛ يرجع (ok, error_key). النجاح يستهلك الكود."""
    code = str(code or "").strip().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    with closing(db()) as c:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute("""SELECT * FROM email_codes WHERE user_id=? AND purpose=?
                           ORDER BY id DESC LIMIT 1""", (user_id, purpose)).fetchone()
        if not row:
            c.rollback(); return False, "err_code"
        if datetime.fromisoformat(row["expires_at"]) < datetime.now(timezone.utc):
            c.execute("DELETE FROM email_codes WHERE id=?", (row["id"],)); c.commit()
            return False, "err_code"
        if row["attempts"] >= 5:
            c.rollback(); return False, "err_code_attempts"
        if not hmac.compare_digest(_code_hash(user_id, purpose, code), row["code_hash"]):
            c.execute("UPDATE email_codes SET attempts=attempts+1 WHERE id=?", (row["id"],)); c.commit()
            return False, "err_code"
        cur = c.execute("DELETE FROM email_codes WHERE id=?", (row["id"],))
        if cur.rowcount != 1:
            c.rollback(); return False, "err_code"
        c.execute("DELETE FROM email_codes WHERE user_id=? AND purpose=?", (user_id, purpose))
        c.commit()
    return True, ""

def email_shell(lang, inner_html, cta_label="", cta_url=""):
    """قالب إيميل واحد بهوية المتجر: شريط كحلي، زر ذهبي، فوتر هادي. جداول وinline styles لتوافق عملاء الإيميل."""
    direction = "rtl" if lang == "ar" else "ltr"
    align = "right" if lang == "ar" else "left"
    cta = ""
    if cta_label and cta_url:
        cta = (f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin:22px auto 4px"><tr>'
               f'<td style="background:linear-gradient(135deg,#e2607f,#c94f6d);border-radius:12px">'
               f'<a href="{esc(cta_url)}" style="display:inline-block;padding:13px 30px;color:#3d1a26;'
               f'font-weight:800;font-size:16px;text-decoration:none">{esc(cta_label)}</a></td></tr></table>')
    foot = ("الخريصي — توصيل لكل محافظات مصر، والدفع عند الاستلام متاح." if lang == "ar"
            else "الخريصي — delivery across Egypt, cash on delivery available.")
    return (f'<!doctype html><html lang="{lang}" dir="{direction}"><body style="margin:0;background:#fff5f6;'
            f'font-family:Cairo,Tahoma,Arial,sans-serif;color:#3d1a26">'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#fff5f6;padding:24px 12px"><tr><td align="center">'
            f'<table role="presentation" width="560" cellpadding="0" cellspacing="0" style="max-width:560px;width:100%;background:#ffffff;border:1px solid #f3d7dd;border-radius:18px;overflow:hidden">'
            f'<tr><td style="background:linear-gradient(120deg,#5b2333,#7a3049);border-bottom:3px solid #e2607f;padding:20px 26px;text-align:{align}">'
            f'<img src="{SITE_URL}/static/brand/logo-192.png" width="44" height="44" alt="الخريصي" '
            f'style="vertical-align:middle;border-radius:10px"> '
            f'<span style="color:#ffffff;font-size:23px;font-weight:900;vertical-align:middle">الخريصي</span></td></tr>'
            f'<tr><td style="padding:26px;text-align:{align};font-size:16px;line-height:1.75">{inner_html}{cta}</td></tr>'
            f'<tr><td style="background:#5b2333;color:#f6d9df;padding:16px 26px;text-align:center;font-size:13px;line-height:1.7">{esc(foot)}<br>'
            f'<a href="{SITE_URL}" style="color:#e2607f;text-decoration:none" dir="ltr">{SITE_URL.replace("https://","")}</a></td></tr>'
            f'</table></td></tr></table></body></html>')


def order_email_content(lang, order_no, name, gov, city, address, payment, lines,
                        subtotal, discount, coupon_code, shipping, total, status=None):
    """يبني (subject, text, html) لإيميل طلب جديد أو تغيير حالة."""
    items_txt = "\n".join(f"• {n} × {q} = {money(price*q, lang)}" for _, n, price, q in lines)
    td = 'style="padding:10px 12px;border-bottom:1px solid #eee7d5"'
    items_html = "".join(
        f'<tr><td {td}><b>{esc(n)}</b></td><td {td}>{q}</td>'
        f'<td {td}>{money(price, lang)}</td><td {td}><b>{money(price*q, lang)}</b></td></tr>'
        for _, n, price, q in lines)
    ref = order_label(order_no)
    if status:
        subject = (f"تحديث حالة طلبك {ref} — {status_label(status, lang)}" if lang == "ar"
                   else f"Your order {ref} update — {status_label(status, lang)}")
        head = (f"حالة طلبك {ref} بقت: {status_label(status, lang)}" if lang == "ar"
                else f"Your order {ref} is now: {status_label(status, lang)}")
    else:
        subject = f"تأكيد طلبك {ref} في الخريصي" if lang == "ar" else f"Your الخريصي order {ref} is confirmed"
        head = f"شكرًا {name}، استلمنا طلبك {ref} ✅" if lang == "ar" else f"Thank you {name}, we received your order {ref} ✅"
    disc_txt = (f"\n{t(lang,'coupon_discount')} ({coupon_code}): −{money(discount, lang)}" if discount else "")
    text = (f"{head}\n\n{t(lang,'products')}:\n{items_txt}\n\n"
            f"{t(lang,'subtotal')}: {money(subtotal, lang)}{disc_txt}\n"
            f"{t(lang,'shipping')}: {money(shipping, lang)}\n"
            f"{t(lang,'total')}: {money(total, lang)}\n"
            f"{t(lang,'payment_label')}: {pay_label(payment, lang)}\n"
            f"{t(lang,'address_label')}: {gov_label(gov, lang)} — {city} — {address}\n\n"
            f"{t(lang,'track')}: {SITE_URL}/track\n{t(lang,'account')}: {SITE_URL}/account")
    disc_html = (f'<tr><td style="padding:5px 0;color:#5b6472">{t(lang,"coupon_discount")} ({esc(coupon_code)})</td>'
                 f'<td style="padding:5px 0;text-align:end">−{money(discount, lang)}</td></tr>' if discount else "")
    th = 'style="text-align:start;padding:11px 12px;color:#e2607f;font-size:14px"'
    inner = (f'<h2 style="margin:0 0 6px;font-size:21px;color:#5b2333">{esc(head)}</h2>'
             f'<p style="margin:0 0 18px;color:#5b6472">{t(lang,"order_code")}: <b dir="ltr" style="color:#a83a56">{esc(ref)}</b></p>'
             f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border:1px solid #f3d7dd;border-radius:14px;overflow:hidden;border-collapse:separate">'
             f'<tr style="background:#5b2333"><th {th}>{t(lang,"product")}</th><th {th}>{t(lang,"qty")}</th>'
             f'<th {th}>{t(lang,"price")}</th><th {th}>{t(lang,"total")}</th></tr>{items_html}</table>'
             f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-top:16px;background:#fff5f6;border:1px solid #f3d7dd;border-radius:14px;padding:8px 16px">'
             f'<tr><td style="padding:5px 0;color:#5b6472">{t(lang,"subtotal")}</td><td style="padding:5px 0;text-align:end">{money(subtotal, lang)}</td></tr>{disc_html}'
             f'<tr><td style="padding:5px 0;color:#5b6472">{t(lang,"shipping")}</td><td style="padding:5px 0;text-align:end">{money(shipping, lang)}</td></tr>'
             f'<tr><td style="padding:9px 0 5px;border-top:1px solid #f3d7dd;font-weight:900;font-size:18px">{t(lang,"total")}</td>'
             f'<td style="padding:9px 0 5px;border-top:1px solid #f3d7dd;text-align:end;font-weight:900;font-size:18px">{money(total, lang)}</td></tr></table>'
             f'<p style="margin:16px 0 0">{t(lang,"payment_label")}: <b>{esc(pay_label(payment, lang))}</b><br>'
             f'{t(lang,"address_label")}: {esc(gov_label(gov, lang))} — {esc(city)} — {esc(address)}</p>')
    html_body = email_shell(lang, inner, t(lang, "track"), f"{SITE_URL}/track")
    return subject, text, html_body

def email_order_to_customer(user, lang, order_no, name, gov, city, address, payment, lines,
                            subtotal, discount, coupon_code, shipping, total, status=None):
    try:
        if not user or not user["email"] or not user["email_verified"]:
            return
    except Exception:
        return
    subject, text, html_body = order_email_content(
        lang, order_no, name, gov, city, address, payment, lines,
        subtotal, discount, coupon_code, shipping, total, status=status)
    send_email_async(user["email"], subject, text, html_body)



app = FastAPI(title="Online Store", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(GZipMiddleware, minimum_size=500)
_login_attempts: dict[str, list[float]] = {}
_customer_login_attempts: dict[str, list[float]] = {}
_rate_buckets: dict[str, list[float]] = {}
_rate_lock = threading.Lock()
def rate_limited(key, limit, window=600):
    now = time.time()
    with _rate_lock:
        hits = [x for x in _rate_buckets.get(key, []) if now - x < window]
        if len(hits) >= limit:
            _rate_buckets[key] = hits
            return True
        hits.append(now); _rate_buckets[key] = hits
        if len(_rate_buckets) > 10000:
            _rate_buckets.clear()
        return False
def client_ip(request):
    return request.client.host if request.client else "?"

def db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


# ---------- منتجات تجريبية للمعاينة + variants ----------
# كلها is_sample=1 وتُحذف دفعة واحدة من الأدمن قبل إضافة المنتجات الحقيقية.
# الصور حرة من Unsplash/Pexels (المصادر في SOURCES.md)، والأسعار تجريبية.
# صيغة كل منتج: (الاسم، الوصف، القسم، الصورة، نوع البشرة، نوع الشعر، المشكلة،
#   طريقة الاستخدام، الـvariants، البراند، المكونات البارزة، المكونات، التحذيرات)
# وكل variant: (الدرجة، hex، الحجم، السعر بالجنيه، المخزون، SKU)
_SAMPLE_NOTE = "منتج تجريبي للمعاينة فقط — ليست مخزونًا حقيقيًا، والسعر تجريبي."
_SAMPLE_ING_SUFFIX = " (مكونات بارزة تجريبية للمعاينة — تُستبدل بقائمة مكونات العبوة الحقيقية INCI قبل الإطلاق.)"
_SAMPLE_WARN = "اختبري المنتج على منطقة صغيرة من الجلد أولًا، وتوقفي عن الاستخدام عند حدوث تهيج. تجنبي ملامسة العين."
SAMPLE_PRODUCTS = [
 # ----- عناية بالبشرة (6) -----
 ("سيروم إشراقة", "قطرات خفيفة لروتين الصباح لبشرة أنعم ومظهر أكثر إشراقًا.", "عناية بالبشرة", "sample-serum-dropper.jpg",
  "كل الأنواع", "", "بهتان", "ضعي 3-4 قطرات على بشرة نظيفة صباحًا ومساءً قبل المرطب.",
  [("", "", "30 مل", 350, 10, "SMP-SER-30"), ("", "", "50 مل", 490, 6, "SMP-SER-50")],
  "الخريصي", "نياسيناميد، بانثينول", "نياسيناميد، بانثينول، جلسرين", _SAMPLE_WARN),
 ("كريم وزيت طبيعي", "ترطيب هادئ بملمس طبيعي للبشرة الجافة.", "عناية بالبشرة", "sample-cream.jpg",
  "جافة", "", "جفاف", "دلكي كمية صغيرة على الوجه والرقبة بعد السيروم، صباحًا ومساءً.",
  [("", "", "50 مل", 280, 8, "SMP-CRM-50")],
  "الخريصي", "زبدة الشيا، سكوالان", "زبدة الشيا، سكوالان، فيتامين هـ", _SAMPLE_WARN),
 ("غسول لطيف يومي", "تنظيف يومي لطيف من غير شدّ للبشرة.", "عناية بالبشرة", "sample-leaf-oil.jpg",
  "مختلطة", "", "حبوب", "بللي وجهك، دلكي الغسول دقيقة ثم اشطفيه. مرتين يوميًا.",
  [("", "", "150 مل", 180, 12, "SMP-CLN-150")],
  "الخريصي", "ألوفيرا، بانثينول", "ألوفيرا، بانثينول، منظفات لطيفة", _SAMPLE_WARN),
 ("مرطب نهاري خفيف", "مرطب سريع الامتصاص لروتين الصباح قبل واقي الشمس.", "عناية بالبشرة", "sample-cream.jpg",
  "دهنية", "", "جفاف", "طبقة رقيقة على بشرة نظيفة صباحًا.",
  [("", "", "50 مل", 220, 9, "SMP-MST-50")],
  "الخريصي", "هيالورونيك أسيد، جلسرين", "هيالورونيك أسيد، جلسرين، ألانتوين", _SAMPLE_WARN),
 ("واقي شمس يومي", "حماية يومية خفيفة قبل الخروج، بملمس غير دهني.", "عناية بالبشرة", "sample-sunscreen.jpg",
  "كل الأنواع", "", "تصبغات", "ضعي كمية كافية على الوجه والرقبة قبل التعرض للشمس بـ15 دقيقة، وجددي كل ساعتين في الخارج.",
  [("", "", "50 مل", 320, 11, "SMP-SPF-50"), ("", "", "100 مل", 520, 5, "SMP-SPF-100")],
  "الخريصي", "فلاتر حماية من الشمس، فيتامين هـ", "فلاتر حماية واسعة الطيف، فيتامين هـ، جلسرين",
  "للاستخدام الخارجي فقط. تجنبي ملامسة العين، وجددي التطبيق بعد السباحة أو التعرق. لا يغني عن تجنب الشمس وقت الذروة."),
 ("كريم ليلي مغذٍّ", "كريم غني لروتين المساء لبشرة أنعم عند الاستيقاظ.", "عناية بالبشرة", "sample-night-cream.jpg",
  "جافة", "", "جفاف", "طبقة رقيقة على بشرة نظيفة مساءً كآخر خطوة في الروتين.",
  [("", "", "50 مل", 340, 7, "SMP-NGT-50")],
  "الخريصي", "سيراميد، بانثينول", "سيراميد، بانثينول، زبدة الشيا", _SAMPLE_WARN),
 # ----- عناية بالشعر (4) -----
 ("زيت شعر مغذٍّ", "لمعان ونعومة من غير ثقل على الشعر.", "عناية بالشعر", "sample-hair-oil.jpg",
  "", "جاف", "تقصف", "قطرات قليلة على أطراف الشعر الرطب أو الجاف، من غير الجذور.",
  [("", "", "100 مل", 240, 9, "SMP-HOIL-100"), ("", "", "200 مل", 390, 4, "SMP-HOIL-200")],
  "الخريصي", "زيت الأرجان، فيتامين هـ", "زيت الأرجان، زيت الجوجوبا، فيتامين هـ",
  "للاستخدام الخارجي فقط. تجنبي ملامسة العين، وتوقفي عند حدوث تهيج بفروة الرأس."),
 ("ماسك شعر بالأرجان", "ماسك أسبوعي لشعر أنعم وأسهل في التصفيف.", "عناية بالشعر", "sample-leaf-oil.jpg",
  "", "تالف", "هيشان", "بعد الشامبو، اتركيه 5-10 دقائق ثم اشطفيه. مرة أسبوعيًا.",
  [("", "", "200 مل", 260, 7, "SMP-MASK-200")],
  "الخريصي", "زيت الأرجان، كيراتين", "زيت الأرجان، بروتين القمح، بانثينول",
  "للاستخدام الخارجي فقط. اشطفيه جيدًا، وتجنبي ملامسة العين."),
 ("شامبو لطيف يومي", "تنظيف لطيف لفروة الرأس من غير جفاف للشعر.", "عناية بالشعر", "sample-shampoo.jpg",
  "", "كل الأنواع", "هيشان", "دلكي كمية صغيرة على فروة رأس مبللة، اشطفيه وكرري عند الحاجة.",
  [("", "", "250 مل", 210, 10, "SMP-SHM-250"), ("", "", "400 مل", 320, 6, "SMP-SHM-400")],
  "الخريصي", "ألوفيرا، بانثينول", "ألوفيرا، بانثينول، منظفات لطيفة",
  "للاستخدام الخارجي فقط. عند ملامسة العين اشطفيها بماء وفير."),
 ("بلسم مرطب للشعر", "ترطيب وفك تشابك بعد كل غسلة.", "عناية بالشعر", "sample-conditioner.jpg",
  "", "جاف", "تقصف", "وزعيه على أطراف الشعر بعد الشامبو، اتركيه دقيقتين ثم اشطفيه.",
  [("", "", "250 مل", 200, 8, "SMP-CND-250")],
  "الخريصي", "زيت جوز الهند، بانثينول", "زيت جوز الهند، بانثينول، جلسرين",
  "للاستخدام الخارجي فقط. تجنبي ملامسة العين، ولا يوضع على فروة الرأس مباشرة إن كانت دهنية."),
 # ----- مكياج (7) -----
 ("أحمر شفاه وردي", "لون ناعم بلمسة مرطبة، بثلاث درجات.", "مكياج", "sample-lipstick.jpg",
  "", "", "", "مرريه على الشفاه مباشرة، ويمكن تكرار الطبقة للون أقوى.",
  [("وردي فاتح", "#e88ca0", "", 190, 8, "SMP-LIP-P1"),
   ("وردي غامق", "#c94f6d", "", 190, 5, "SMP-LIP-P2"),
   ("أحمر كلاسيك", "#b0303c", "", 210, 0, "SMP-LIP-R1")],
  "الخريصي", "فيتامين هـ، زبدة الشيا", "أصباغ تجميلية، زبدة الشيا، فيتامين هـ",
  "للاستخدام الخارجي فقط. توقفي عن الاستخدام عند حدوث تهيج بالشفاه."),
 ("ملمع شفاه باستيل", "لمعة هادئة بألوان باستيل ناعمة.", "مكياج", "sample-gloss.jpg",
  "", "", "", "ضعيه وحده أو فوق أحمر الشفاه للمعة إضافية.",
  [("باستيل وردي", "#f2b8c6", "", 160, 7, "SMP-GLS-P1"),
   ("خوخي", "#f0a488", "", 160, 6, "SMP-GLS-P2"),
   ("شفاف", "#f7e3e0", "", 175, 4, "SMP-GLS-C1")],
  "الخريصي", "زيت الجوجوبا", "زيت الجوجوبا، أصباغ تجميلية، فيتامين هـ",
  "للاستخدام الخارجي فقط. توقفي عن الاستخدام عند حدوث تهيج بالشفاه."),
 ("طقم فرش مكياج", "فرش أساسية لتطبيق ناعم ومتساوٍ.", "مكياج", "sample-brushes.jpg",
  "", "", "", "اغسلي الفرش أسبوعيًا بماء فاتر وشامبو لطيف واتركيها تجف أفقيًا.",
  [("", "", "طقم 8 فرش", 320, 5, "SMP-BRS-8")],
  "", "", "شعيرات صناعية ناعمة، مقابض خشبية",
  "نظفي الفرش بانتظام ولا تشاركيها مع غيرك حفاظًا على النظافة."),
 ("كريم أساس سائل", "تغطية متوسطة قابلة للبناء بملمس طبيعي، بأربع درجات.", "مكياج", "sample-foundation.jpg",
  "مختلطة", "", "", "وزعي كمية صغيرة من منتصف الوجه للخارج بإسفنجة رطبة أو فرشاة، وابني التغطية على طبقات رقيقة.",
  [("فاتح", "#f1d7c4", "30 مل", 380, 6, "SMP-FND-L1"),
   ("قمحي", "#e0b48f", "30 مل", 380, 8, "SMP-FND-M1"),
   ("متوسط", "#c68e5e", "30 مل", 380, 5, "SMP-FND-M2"),
   ("غامق", "#9c6a44", "30 مل", 395, 0, "SMP-FND-D1")],
  "الخريصي", "جلسرين، فيتامين هـ", "أصباغ تجميلية، جلسرين، فيتامين هـ", _SAMPLE_WARN),
 ("ماسكارا مكثفة", "رموش أطول وأكثف من أول طبقة، من غير تكتل.", "مكياج", "sample-mascara.jpg",
  "", "", "", "مرري الفرشاة من جذور الرموش لأطرافها بحركة متعرجة خفيفة، وكرري لطبقة ثانية قبل أن تجف الأولى.",
  [("أسود", "#1a1a1a", "", 230, 9, "SMP-MSC-BK"),
   ("بني", "#5a3a28", "", 230, 4, "SMP-MSC-BR")],
  "الخريصي", "شمع طبيعي، بانثينول", "أصباغ تجميلية، شمع طبيعي، بانثينول",
  "للاستخدام الخارجي فقط حول العين. لا تستخدميها إن كانت عينك متهيجة، واستبدليها كل 3 أشهر بعد الفتح ولا تشاركيها."),
 ("باليت ظلال عيون", "درجات يومية متناسقة من الفاتح للغامق في علبة واحدة.", "مكياج", "sample-eyeshadow.jpg",
  "", "", "", "ضعي الدرجة الفاتحة على كامل الجفن، والمتوسطة في الثنية، والغامقة عند الزاوية الخارجية وادمجي الحواف.",
  [("وردي ناعم", "#e8b4c4", "9 ألوان", 420, 5, "SMP-EYE-P1"),
   ("ترابي دافئ", "#b08968", "9 ألوان", 420, 6, "SMP-EYE-N1"),
   ("ذهبي لامع", "#d4a24e", "9 ألوان", 450, 3, "SMP-EYE-G1")],
  "الخريصي", "ميكا تجميلية", "ميكا تجميلية، أصباغ تجميلية، فيتامين هـ",
  "للاستخدام الخارجي فقط حول العين. توقفي عند حدوث تهيج، ولا تستخدميها على جلد مجروح."),
 ("أحمر خدود بودرة", "توريد طبيعي خفيف يندمج بسهولة مع البشرة.", "مكياج", "sample-blush.jpg",
  "", "", "", "ابتسمي ومرري الفرشاة بخفة على تفاحتي الخدين ثم ادمجي للأعلى.",
  [("وردي", "#e88ca0", "", 240, 7, "SMP-BLS-P1"),
   ("خوخي", "#f0a488", "", 240, 6, "SMP-BLS-P2"),
   ("توتي", "#c94f6d", "", 255, 2, "SMP-BLS-B1")],
  "الخريصي", "ميكا تجميلية", "ميكا تجميلية، أصباغ تجميلية",
  "للاستخدام الخارجي فقط. توقفي عند حدوث تهيج، وتجنبي استنشاق البودرة."),
 # ----- عطور (3) -----
 ("عطر يومي هادئ", "رائحة هادئة تناسب كل يوم.", "عطور", "sample-perfume.jpg",
  "", "", "", "رشي على نقاط النبض من مسافة 15 سم.",
  [("", "", "50 مل", 550, 6, "SMP-PRF-50"), ("", "", "100 مل", 850, 3, "SMP-PRF-100")],
  "الخريصي", "مسك، فانيليا", "كحول عطري، زيوت عطرية (مسك وفانيليا)",
  "قابل للاشتعال: احفظيه بعيدًا عن اللهب والحرارة. لا ترشيه على جلد متهيج أو مجروح، وتجنبي ملامسة العين."),
 ("عطر ورد", "ورد ناعم بلمسة مسك خفيفة للمناسبات واليوميات.", "عطور", "sample-perfume-rose.jpg",
  "", "", "", "رشي رشتين على الرقبة والمعصمين من مسافة 15 سم، ولا تفركي المعصمين بعدها.",
  [("", "", "50 مل", 650, 5, "SMP-ROS-50"), ("", "", "100 مل", 980, 2, "SMP-ROS-100")],
  "الخريصي", "ورد، مسك", "كحول عطري، زيوت عطرية (ورد ومسك)",
  "قابل للاشتعال: احفظيه بعيدًا عن اللهب والحرارة. لا ترشيه على جلد متهيج أو مجروح، وتجنبي ملامسة العين."),
 ("عطر زهور بيضاء", "زهور بيضاء نظيفة بإحساس صباحي منعش.", "عطور", "sample-perfume-floral.jpg",
  "", "", "", "رشي على نقاط النبض والملابس من مسافة 15 سم.",
  [("", "", "30 مل", 420, 8, "SMP-FLR-30"), ("", "", "50 مل", 620, 4, "SMP-FLR-50"),
   ("", "", "100 مل", 920, 0, "SMP-FLR-100")],
  "الخريصي", "ياسمين، زهر البرتقال", "كحول عطري، زيوت عطرية (ياسمين وزهر برتقال)",
  "قابل للاشتعال: احفظيه بعيدًا عن اللهب والحرارة. لا ترشيه على جلد متهيج أو مجروح، وتجنبي ملامسة العين."),
 # ----- عناية بالجسم (4) -----
 ("لوشن جسم مرطب", "ترطيب يومي سريع الامتصاص بعد الاستحمام.", "عناية بالجسم", "sample-body-lotion.jpg",
  "كل الأنواع", "", "جفاف", "دلكيه على الجسم بعد الاستحمام والبشرة ما زالت رطبة قليلًا.",
  [("", "", "200 مل", 190, 12, "SMP-LTN-200"), ("", "", "400 مل", 330, 6, "SMP-LTN-400")],
  "الخريصي", "جلسرين، زبدة الشيا", "جلسرين، زبدة الشيا، بانثينول", _SAMPLE_WARN),
 ("زبدة جسم بالشيا", "ترطيب عميق للمناطق الجافة كالكوعين والركبتين.", "عناية بالجسم", "sample-body-cream.jpg",
  "جافة", "", "جفاف", "دفئي كمية صغيرة بين راحتيك ودلكيها على المناطق الجافة مساءً.",
  [("", "", "150 مل", 260, 7, "SMP-BTR-150")],
  "الخريصي", "زبدة الشيا، زيت اللوز", "زبدة الشيا، زيت اللوز الحلو، فيتامين هـ", _SAMPLE_WARN),
 ("كريم يدين", "ترطيب سريع لليدين من غير إحساس دهني.", "عناية بالجسم", "sample-hand-cream.jpg",
  "جافة", "", "جفاف", "كمية بحجم حبة البازلاء على اليدين بعد غسلهما، وكرري عند الحاجة.",
  [("", "", "75 مل", 130, 15, "SMP-HND-75"), ("", "", "150 مل", 210, 8, "SMP-HND-150")],
  "الخريصي", "جلسرين، بانثينول", "جلسرين، بانثينول، زبدة الشيا", _SAMPLE_WARN),
 ("مقشر جسم بالسكر", "تقشير لطيف لبشرة أنعم قبل الترطيب.", "عناية بالجسم", "sample-body-scrub.jpg",
  "كل الأنواع", "", "بهتان", "دلكيه بحركات دائرية خفيفة على بشرة مبللة مرة أو مرتين أسبوعيًا ثم اشطفيه ورطبي بعده.",
  [("سكر وردي", "", "200 مل", 220, 9, "SMP-SCR-R1"),
   ("قهوة", "", "200 مل", 220, 5, "SMP-SCR-C1")],
  "الخريصي", "سكر، زيت جوز الهند", "سكر، زيت جوز الهند، فيتامين هـ",
  "لا تستخدميه على جلد مجروح أو متهيج أو بعد إزالة الشعر مباشرة. توقفي عند حدوث تهيج."),
]

def seed_sample_products(c):
    now = datetime.now(timezone.utc).isoformat()
    for name, desc, cat, img, skin, hair, concern, usage, variants, *extra in SAMPLE_PRODUCTS:
        brand, ingredient_tags, ingredients, warnings = (list(extra) + ["", "", _SAMPLE_ING_SUFFIX.strip(), _SAMPLE_WARN])[:4]
        price = min(v[3] for v in variants) * 100
        stock = sum(v[4] for v in variants)
        cur = c.execute("""INSERT INTO products(name,description,category,price_cents,stock,published,created_at,
            skin_type,hair_type,concern,ingredients,usage,warnings,is_sample,brand,ingredient_tags)
            VALUES(?,?,?,?,?,1,?,?,?,?,?,?,?,1,?,?)""",
            (name, desc + " " + _SAMPLE_NOTE, cat, price, stock, now,
             skin, hair, concern, ingredients + _SAMPLE_ING_SUFFIX, usage, warnings,
             brand, ingredient_tags))
        pid = cur.lastrowid
        if (UPLOAD_DIR / img).exists():
            c.execute("INSERT INTO product_images(product_id,filename,sort) VALUES(?,?,0)", (pid, img))
        for i, (shade, hexv, size, price_egp, vstock, sku) in enumerate(variants):
            c.execute("""INSERT INTO product_variants(product_id,shade_name,shade_hex,size_label,price_cents,stock,sku,sort)
                         VALUES(?,?,?,?,?,?,?,?)""", (pid, shade, hexv, size, price_egp * 100, vstock, sku, i))

def variants_for(c, pid):
    return c.execute("""SELECT * FROM product_variants WHERE product_id=? AND active=1
                        ORDER BY sort,id""", (pid,)).fetchall()

def variant_label(v):
    return " — ".join(x for x in (v["shade_name"], v["size_label"]) if x)

def ensure_variant(c, p):
    v = c.execute("""SELECT * FROM product_variants WHERE product_id=? AND active=1
                     ORDER BY sort,id LIMIT 1""", (p["id"],)).fetchone()
    if v: return v
    cur = c.execute("""INSERT INTO product_variants(product_id,price_cents,stock,sku,sort)
                       VALUES(?,?,?,?,0)""", (p["id"], p["price_cents"], p["stock"], f"SKU-{p['id']}"))
    return c.execute("SELECT * FROM product_variants WHERE id=?", (cur.lastrowid,)).fetchone()

def resolve_variant(c, p, variant_id):
    if variant_id:
        return c.execute("""SELECT * FROM product_variants WHERE id=? AND product_id=? AND active=1""",
                         (variant_id, p["id"])).fetchone()
    vs = variants_for(c, p["id"])
    for v in vs:
        if v["stock"] > 0: return v
    return vs[0] if vs else ensure_variant(c, p)

def sync_product_aggregate(c, pid):
    r = c.execute("""SELECT COALESCE(MIN(price_cents),0), COALESCE(SUM(stock),0)
                     FROM product_variants WHERE product_id=? AND active=1""", (pid,)).fetchone()
    c.execute("UPDATE products SET price_cents=?,stock=? WHERE id=?", (r[0], r[1], pid))

def init_db():
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(db()) as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL DEFAULT '');
        CREATE TABLE IF NOT EXISTS governorates(name TEXT PRIMARY KEY, fee_cents INTEGER NOT NULL DEFAULT 5000, active INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
          category TEXT NOT NULL DEFAULT 'عام', price_cents INTEGER NOT NULL DEFAULT 0, stock INTEGER NOT NULL DEFAULT 0,
          published INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS product_images(id INTEGER PRIMARY KEY AUTOINCREMENT, product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
          filename TEXT NOT NULL, sort INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL UNIQUE, customer_name TEXT NOT NULL,
          phone TEXT NOT NULL, governorate TEXT NOT NULL, city TEXT NOT NULL, address TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
          payment_method TEXT NOT NULL, subtotal_cents INTEGER NOT NULL, shipping_cents INTEGER NOT NULL, total_cents INTEGER NOT NULL,
          status TEXT NOT NULL DEFAULT 'new', stock_restored INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL,
          order_no INTEGER);
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
          phone TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS coupons(id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL UNIQUE,
          kind TEXT NOT NULL DEFAULT 'percent', value INTEGER NOT NULL DEFAULT 0,
          min_subtotal_cents INTEGER NOT NULL DEFAULT 0, expires_at TEXT NOT NULL DEFAULT '',
          max_uses INTEGER NOT NULL DEFAULT 0, used_count INTEGER NOT NULL DEFAULT 0,
          active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS email_codes(id INTEGER PRIMARY KEY AUTOINCREMENT,
          user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          purpose TEXT NOT NULL, code_hash TEXT NOT NULL, expires_at TEXT NOT NULL,
          attempts INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS order_items(id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
          product_id INTEGER, product_name TEXT NOT NULL, unit_price_cents INTEGER NOT NULL, qty INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY AUTOINCREMENT,
          product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
          user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
          rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
          comment TEXT NOT NULL DEFAULT '', hidden INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL,
          UNIQUE(user_id, product_id, order_id));
        CREATE TABLE IF NOT EXISTS stock_alerts(id INTEGER PRIMARY KEY AUTOINCREMENT,
          user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
          created_at TEXT NOT NULL, UNIQUE(user_id, product_id));
        CREATE TABLE IF NOT EXISTS addresses(id INTEGER PRIMARY KEY AUTOINCREMENT,
          user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          label TEXT NOT NULL DEFAULT '', governorate TEXT NOT NULL DEFAULT '',
          city TEXT NOT NULL DEFAULT '', address TEXT NOT NULL DEFAULT '',
          phone TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS return_requests(id INTEGER PRIMARY KEY AUTOINCREMENT,
          order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
          user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          kind TEXT NOT NULL DEFAULT 'return', reason TEXT NOT NULL DEFAULT '',
          status TEXT NOT NULL DEFAULT 'pending', created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS analytics_events(id INTEGER PRIMARY KEY AUTOINCREMENT,
          kind TEXT NOT NULL, product_id INTEGER, query TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS telegram_admin(id INTEGER PRIMARY KEY CHECK(id=1),
          telegram_user_id INTEGER NOT NULL, paired_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS pair_codes(id INTEGER PRIMARY KEY AUTOINCREMENT,
          code_hash TEXT NOT NULL, expires_at TEXT NOT NULL, used INTEGER NOT NULL DEFAULT 0,
          created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS product_variants(id INTEGER PRIMARY KEY AUTOINCREMENT,
          product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
          shade_name TEXT NOT NULL DEFAULT '', shade_hex TEXT NOT NULL DEFAULT '',
          size_label TEXT NOT NULL DEFAULT '', price_cents INTEGER NOT NULL DEFAULT 0,
          stock INTEGER NOT NULL DEFAULT 0, sku TEXT NOT NULL DEFAULT '',
          sort INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS bot_audit(id INTEGER PRIMARY KEY AUTOINCREMENT,
          telegram_user_id INTEGER NOT NULL, action TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '',
          created_at TEXT NOT NULL);
        """)
        cols = [r[1] for r in c.execute("PRAGMA table_info(orders)")]
        if "user_id" not in cols:
            c.execute("ALTER TABLE orders ADD COLUMN user_id INTEGER REFERENCES users(id)")
        if "discount_cents" not in cols:
            c.execute("ALTER TABLE orders ADD COLUMN discount_cents INTEGER NOT NULL DEFAULT 0")
        if "coupon_code" not in cols:
            c.execute("ALTER TABLE orders ADD COLUMN coupon_code TEXT NOT NULL DEFAULT ''")
        if "idempotency_key" not in cols:
            c.execute("ALTER TABLE orders ADD COLUMN idempotency_key TEXT NOT NULL DEFAULT ''")
        if "coupon_id" not in cols:
            c.execute("ALTER TABLE orders ADD COLUMN coupon_id INTEGER")
        if "order_no" not in cols:
            c.execute("ALTER TABLE orders ADD COLUMN order_no INTEGER")
        # ترقيم عام متسلسل من 1 على مستوى المتجر كله: الطلبات القديمة بترتيب إنشائها،
        # والرقم ثابت لا يُعاد استخدامه حتى لو الطلب اتلغى
        missing = c.execute("""SELECT id FROM orders WHERE order_no IS NULL
                               ORDER BY created_at, id""").fetchall()
        if missing:
            nxt = c.execute("SELECT COALESCE(MAX(order_no),0) FROM orders").fetchone()[0]
            for row in missing:
                nxt += 1
                c.execute("UPDATE orders SET order_no=? WHERE id=?", (nxt, row[0]))
        c.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_orders_order_no ON orders(order_no) WHERE order_no IS NOT NULL")
        c.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_orders_idem ON orders(user_id,idempotency_key) WHERE idempotency_key<>''")
        ucols = [r[1] for r in c.execute("PRAGMA table_info(users)")]
        for col in ("governorate", "city", "address"):
            if col not in ucols:
                c.execute(f"ALTER TABLE users ADD COLUMN {col} TEXT NOT NULL DEFAULT ''")
        if "email" not in ucols:
            c.execute("ALTER TABLE users ADD COLUMN email TEXT")
        if "pending_email" not in ucols:
            c.execute("ALTER TABLE users ADD COLUMN pending_email TEXT NOT NULL DEFAULT ''")
        if "email_verified" not in ucols:
            c.execute("ALTER TABLE users ADD COLUMN email_verified INTEGER NOT NULL DEFAULT 0")
        if "lang" not in ucols:
            c.execute("ALTER TABLE users ADD COLUMN lang TEXT NOT NULL DEFAULT 'ar'")
        if "session_version" not in ucols:
            c.execute("ALTER TABLE users ADD COLUMN session_version INTEGER NOT NULL DEFAULT 0")
        c.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email) WHERE email IS NOT NULL AND email<>''")
        ccols = [r[1] for r in c.execute("PRAGMA table_info(coupons)")]
        if "max_uses_per_customer" not in ccols:
            c.execute("ALTER TABLE coupons ADD COLUMN max_uses_per_customer INTEGER NOT NULL DEFAULT 0")
        # ترحيل العنوان المحفوظ الواحد لدفتر العناوين
        for u in c.execute("SELECT id,governorate,city,address,phone FROM users WHERE address<>''").fetchall():
            if not c.execute("SELECT 1 FROM addresses WHERE user_id=?", (u[0],)).fetchone():
                c.execute("""INSERT INTO addresses(user_id,label,governorate,city,address,phone,created_at)
                             VALUES(?,?,?,?,?,?,?)""",
                          (u[0], "العنوان الأساسي", u[1], u[2], u[3], u[4],
                           datetime.now(timezone.utc).isoformat()))
        pcols = [r[1] for r in c.execute("PRAGMA table_info(products)")]
        for col in ("skin_type", "hair_type", "concern", "ingredients", "usage", "warnings", "brand", "ingredient_tags"):
            if col not in pcols:
                c.execute(f"ALTER TABLE products ADD COLUMN {col} TEXT NOT NULL DEFAULT ''")
        if "is_sample" not in pcols:
            c.execute("ALTER TABLE products ADD COLUMN is_sample INTEGER NOT NULL DEFAULT 0")
        oicols = [r[1] for r in c.execute("PRAGMA table_info(order_items)")]
        if "variant_id" not in oicols:
            c.execute("ALTER TABLE order_items ADD COLUMN variant_id INTEGER")
        if "variant_label" not in oicols:
            c.execute("ALTER TABLE order_items ADD COLUMN variant_label TEXT NOT NULL DEFAULT ''")
        c.execute("CREATE INDEX IF NOT EXISTS idx_variants_product ON product_variants(product_id,sort,id)")
        for pr in c.execute("""SELECT p.id,p.price_cents,p.stock FROM products p
                WHERE NOT EXISTS (SELECT 1 FROM product_variants v WHERE v.product_id=p.id)""").fetchall():
            c.execute("""INSERT INTO product_variants(product_id,shade_name,shade_hex,size_label,price_cents,stock,sku,sort)
                         VALUES(?,'','','',?,?,?,0)""", (pr[0], pr[1], pr[2], f"SKU-{pr[0]}"))
        defaults = {"store_name": "الخريصي", "vodafone_number": "", "instapay_number": "", "whatsapp_number": "",
                    "free_shipping_threshold_cents": "0"}
        for k, v in defaults.items():
            c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))
        for g in GOVERNORATES:  # 50 ج.م قيمة تجريبية للمعاينة فقط، تُعتمد الحقيقية قبل الإطلاق
            c.execute("INSERT OR IGNORE INTO governorates(name,fee_cents,active) VALUES(?,5000,1)", (g,))
        if c.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
            seed_sample_products(c)
        c.commit()

init_db()

def setting(c, key):
    r = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return r[0] if r else ""

def free_shipping_threshold(c):
    """حد الشحن المجاني بالقرش من إعدادات الأدمن؛ 0 = الميزة مقفولة.
    يُحسب على الإجمالي بعد خصم الكوبون، والقرار النهائي في السيرفر عند إنشاء الطلب."""
    try:
        return max(0, int(setting(c, "free_shipping_threshold_cents") or 0))
    except (TypeError, ValueError):
        return 0

def split_tags(text):
    """وسوم مكونات قصيرة يفصلها الأدمن بفاصلة عربية/إنجليزية؛ بلا تكرار وبترتيب الإدخال."""
    out = []
    for part in re.split(r"[,،;؛]", str(text or "")):
        tag = part.strip()[:60]
        if tag and tag not in out:
            out.append(tag)
    return out[:12]

def esc(x): return html.escape(str(x if x is not None else ""), quote=True)
def money(cents, lang="ar"):
    v = cents / 100
    cur = "EGP" if lang == "en" else "ج.م"
    return f"{v:,.0f} {cur}" if v == int(v) else f"{v:,.2f} {cur}"

def images_for(c, pid):
    return [r[0] for r in c.execute("SELECT filename FROM product_images WHERE product_id=? ORDER BY sort,id", (pid,))]

# ---------- حسابات العملاء ----------
def sign_value(msg): return hmac.new(SECRET_KEY.encode(), msg.encode(), hashlib.sha256).hexdigest()

def hash_password(password):
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()
    return f"pbkdf2${salt}${digest}"

def verify_password(password, stored):
    try:
        _, salt, digest = stored.split("$")
        calc = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()
        return hmac.compare_digest(calc, digest)
    except Exception:
        return False

def make_customer_session(user_id, version=0):
    exp = str(int(time.time()) + 60 * 60 * 24 * 30)
    return f"{exp}.{user_id}.{version}.{sign_value(f'customer:{exp}:{user_id}:{version}')}"

def current_user(request):
    v = request.cookies.get("customer_session", "")
    parts = v.split(".")
    if len(parts) != 4: return None
    exp, uid, ver, sig = parts
    if not (exp.isdigit() and uid.isdigit() and ver.isdigit() and int(exp) > time.time()): return None
    if not hmac.compare_digest(sig, sign_value(f"customer:{exp}:{uid}:{ver}")): return None
    with closing(db()) as c:
        u = c.execute("SELECT id,name,phone,governorate,city,address,email,pending_email,email_verified,lang,session_version FROM users WHERE id=?", (int(uid),)).fetchone()
    return u if u and u["session_version"] == int(ver) else None

def set_customer_cookie(response, user_id, version=0):
    response.set_cookie("customer_session", make_customer_session(user_id, version), httponly=True,
                        samesite="lax", secure=os.environ.get("COOKIE_SECURE", "") == "1",
                        max_age=60 * 60 * 24 * 30)

def safe_next(next_url):
    n = str(next_url or "/")
    if "\\" in n or any(ord(ch) < 32 for ch in n): return "/"
    return n if n.startswith("/") and not n.startswith("//") else "/"

def anon_csrf(request, response=None):
    token = request.cookies.get("csrf_token", "")
    if not token:
        token = secrets.token_hex(16)
        if response is not None:
            response.set_cookie("csrf_token", token, httponly=True, samesite="lax",
                                secure=os.environ.get("COOKIE_SECURE", "") == "1", max_age=60*60*12)
    return token

def check_anon_csrf(request, token):
    cookie = request.cookies.get("csrf_token", "")
    return bool(cookie) and hmac.compare_digest(str(token or ""), cookie)


def stock_badge(stock, lang="ar"):
    if stock <= 0: return f'<span class="badge badge-out">{t(lang,"out_stock")}</span>'
    if stock <= 3: return f'<span class="badge badge-low">{t(lang,"low_stock")}: {stock}</span>'
    return f'<span class="badge badge-in">{t(lang,"in_stock")}</span>'

def product_card(c, p, lang="ar"):
    imgs = [f for f in images_for(c, p["id"]) if (UPLOAD_DIR / f).exists()]
    img = (f'<img src="/static/uploads/{esc(imgs[0])}" alt="{esc(p["name"])}" loading="lazy" decoding="async" width="600" height="450">'
           if imgs else noimg_placeholder(p["name"]))
    vs = variants_for(c, p["id"])
    sample = '<span class="sample-badge">تجريبي للمعاينة</span>' if p["is_sample"] else ""
    sw = "".join(f'<span style="background:{esc(v["shade_hex"])}" title="{esc(v["shade_name"])}"></span>'
                 for v in vs if v["shade_hex"])
    sw_html = f'<div class="mini-swatches" aria-hidden="true">{sw}</div>' if sw else ""
    price_suffix = " تجريبي" if p["is_sample"] else ""
    keys = p.keys()
    brand_html = (f'<div class="card-brand">{esc(p["brand"])}</div>'
                  if "brand" in keys and p["brand"] else "")
    tag_bits = [x for x in (p["concern"], f"بشرة {p['skin_type']}" if p["skin_type"] else "") if x]
    tags_html = ('<div class="card-tags">' + "".join(
        f'<span>{esc(x)}</span>' for x in tag_bits[:2]) + '</div>') if tag_bits else ""
    prices = [v["price_cents"] for v in vs] or [p["price_cents"]]
    from_lbl = "ابتداءً من " if (lang == "ar" and min(prices) < max(prices)) else ""
    var_count = ""
    if len(vs) > 1:
        kind = "درجات" if any(v["shade_hex"] for v in vs) else "أحجام"
        var_count = f'<div class="variant-count">+{len(vs)} {kind}</div>'
    if len(vs) > 1:
        choose = "اختاري الدرجة" if any(v["shade_hex"] for v in vs) else "اختاري الحجم"
        action = (f'<a class="btn btn-block" href="/product/{p["id"]}">'
                  f'{choose if lang=="ar" else "Choose option"}</a>')
    elif vs and vs[0]["stock"] > 0:
        v = vs[0]
        nm = p["name"] + (f" — {variant_label(v)}" if variant_label(v) else "")
        action = (f'<button class="btn btn-block" onclick="addToCart({p["id"]},this.dataset.n,{v["price_cents"]},{v["stock"]},1,this,{v["id"]})" '
                  f'data-n="{esc(nm)}">{t(lang,"add_cart")}</button>')
    else:
        action = f'<button class="btn btn-block" disabled>{t(lang,"out_stock")}</button>'
    return f"""<div class="card"><div class="card-img">{img}{stock_badge(p['stock'], lang)}{sample}
    <button class="wish-btn" data-wish="{p['id']}" onclick="toggleWish({p['id']},this.dataset.n,{p['price_cents']},{p['stock']})" data-n="{esc(p['name'])}" aria-label="{t(lang,"wishlist")}" aria-pressed="false">{icon("heart",22)}</button></div>
    <div class="p"><div class="card-cat">{esc(p['category'])}</div>{brand_html}
    <h3><a href="/product/{p['id']}">{esc(p['name'])}</a></h3>
    {stars_html(*rating_summary(c, p['id']), lang)}{sw_html}{tags_html}{var_count}
    <div class="price">{from_lbl}{money(min(prices), lang)}{price_suffix}</div>
    {action}
    </div></div>"""

def status_timeline(status, lang="ar"):
    steps = [(k, t(lang, "tl_"+k)) for k in ("new","confirmed","preparing","shipped","delivered")]
    if status == "cancelled":
        return f'<div class="timeline"><div class="tl-step done"><span class="tl-dot">✕</span>{t(lang,"tl_cancelled")}</div></div>'
    idx = [k for k,_ in steps].index(status) if status in dict(steps) else 0
    return '<div class="timeline">' + "".join(
        f'<div class="tl-step {"done" if i<=idx else ""}"><span class="tl-dot">{"✓" if i<=idx else i+1}</span>{label}</div>'
        for i,(_,label) in enumerate(steps)) + '</div>'

def coupon_discount(coupon, subtotal):
    if coupon["kind"] == "percent":
        return min(subtotal, subtotal * min(max(coupon["value"], 0), 100) // 100)
    return min(subtotal, max(coupon["value"], 0))

def validate_coupon(c, code, subtotal, lang="ar", user_id=None):
    """يرجع (coupon, discount, error)."""
    code = str(code or "").strip().upper()
    if not code: return None, 0, ""
    cp = c.execute("SELECT * FROM coupons WHERE code=?", (code,)).fetchone()
    if not cp or not cp["active"]: return None, 0, t(lang,"err_coupon_bad")
    if cp["expires_at"] and cp["expires_at"] < datetime.now(ZoneInfo("Africa/Cairo")).date().isoformat():
        return None, 0, t(lang,"err_coupon_expired")
    if subtotal < cp["min_subtotal_cents"]:
        return None, 0, t(lang,"err_coupon_min", amount=money(cp["min_subtotal_cents"], lang))
    if cp["max_uses"] and cp["used_count"] >= cp["max_uses"]:
        return None, 0, t(lang,"err_coupon_used")
    per = cp["max_uses_per_customer"] if "max_uses_per_customer" in cp.keys() else 0
    if per and user_id:
        used = c.execute("""SELECT COUNT(*) FROM orders WHERE user_id=? AND coupon_id=?
                              AND status<>'cancelled'""", (user_id, cp["id"])).fetchone()[0]
        if used >= per:
            return None, 0, t(lang,"err_coupon_per_customer")
    return cp, coupon_discount(cp, subtotal), ""


# ---------- إضافات: بحث عربي، تقييمات، تنبيهات، تحليلات، حالات ----------
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_AR_MAP = str.maketrans({"ة": "ه", "ى": "ي", "إ": "ا", "أ": "ا", "آ": "ا", "ؤ": "و", "ئ": "ي", "ـ": ""})
def normalize_ar(text):
    """تطبيع للبحث فقط (الأصل يفضل للعرض): NFC، حذف التشكيل، ة/ه، ي/ى، همزات، أرقام عربية."""
    s = unicodedata.normalize("NFC", str(text or "")).translate(_AR_DIGITS).translate(_AR_MAP)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", s).strip().lower()

_SEARCH_SYNONYMS = {
    "صن بلوك": ["واقي شمس", "حماية من الشمس"], "واقي شمس": ["صن بلوك"],
    "غسول": ["منظف"], "منظف": ["غسول"], "سيروم": ["مصل"], "مصل": ["سيروم"],
    "مرطب": ["ترطيب"], "شامبو": ["غسول شعر"],
}
def search_terms(q):
    """كلمة البحث + مرادفات عربية/مصرية شائعة (نمط رقائق البحث الشائعة عند Jumia)."""
    nq = normalize_ar(q)
    terms = [nq] if nq else []
    for key, alts in _SEARCH_SYNONYMS.items():
        if normalize_ar(key) in nq:
            terms += [normalize_ar(a) for a in alts]
    return [t for t in dict.fromkeys(terms) if t]

def search_match(text, q):
    """مطابقة بحث: العبارة كاملة أو كل كلمة (مع مرادفاتها) موجودة في النص."""
    terms = search_terms(q)
    if not terms:
        return False
    if any(t in text for t in terms):
        return True
    words = terms[0].split()
    if len(words) < 2:
        return False
    for w in words:
        alts = [w] + [normalize_ar(a) for k, v in _SEARCH_SYNONYMS.items()
                      if normalize_ar(k) == w for a in v]
        if not any(a in text for a in alts):
            return False
    return True

def product_search_text(p):
    keys = p.keys()
    parts = [p["name"], p["description"], p["category"], p["skin_type"], p["concern"], p["ingredients"]]
    for col in ("brand", "ingredient_tags", "hair_type"):
        if col in keys:
            parts.append(p[col])
    return normalize_ar(" ".join(str(x or "") for x in parts))

def rating_summary(c, pid):
    r = c.execute("""SELECT COALESCE(AVG(rating),0), COUNT(*) FROM reviews
                     WHERE product_id=? AND hidden=0""", (pid,)).fetchone()
    return float(r[0]), int(r[1])

def stars_html(avg, count, lang="ar"):
    if not count: return ""
    full = int(round(avg))
    stars = "★" * full + "☆" * (5 - full)
    return (f'<div class="stars" role="img" aria-label="{avg:.1f} / 5">'
            f'<span aria-hidden="true">{stars}</span> <b>{avg:.1f}</b> '
            f'<span class="muted">({count})</span></div>')

def record_event(kind, product_id=None, query=""):
    """تحليلات أولية من غير كوكيز تتبع ومن غير IP: نوع الحدث والمنتج/كلمة البحث بس."""
    try:
        now = datetime.now(timezone.utc)
        with closing(db()) as c:
            c.execute("INSERT INTO analytics_events(kind,product_id,query,created_at) VALUES(?,?,?,?)",
                      (kind, product_id, str(query or "")[:120], now.isoformat()))
            c.execute("DELETE FROM analytics_events WHERE created_at<?",
                      ((now - timedelta(days=180)).isoformat(),))
            c.commit()
    except Exception:
        pass

def process_stock_alerts(product_id):
    """لما المخزون يبقى متاح: ابعت لكل مشترك مرة واحدة وامسح اشتراكه ذريًا قبل الإرسال."""
    try:
        with closing(db()) as c:
            c.execute("BEGIN IMMEDIATE")
            p = c.execute("SELECT name,stock,published FROM products WHERE id=?", (product_id,)).fetchone()
            if not p or p["stock"] <= 0 or not p["published"]:
                c.rollback(); return 0
            rows = c.execute("""SELECT sa.id,u.email,u.lang FROM stock_alerts sa
                JOIN users u ON u.id=sa.user_id
                WHERE sa.product_id=? AND u.email IS NOT NULL AND u.email<>'' AND u.email_verified=1""",
                (product_id,)).fetchall()
            c.execute("DELETE FROM stock_alerts WHERE product_id=?", (product_id,))
            c.commit()
        for r in rows:
            lang = r["lang"] if r["lang"] in ("ar", "en") else "ar"
            if lang == "ar":
                subject = f"المنتج بقى متاح: {p['name']}"
                text = f"المنتج اللي طلبت نعلّمك عنه بقى متاح دلوقتي في الخريصي:\n\n{p['name']}\n{SITE_URL}/product/{product_id}"
                inner = f"<p>المنتج اللي طلبت نعلّمك عنه بقى متاح دلوقتي:</p><h2>{esc(p['name'])}</h2>"
                cta = "شوف المنتج"
            else:
                subject = f"Back in stock: {p['name']}"
                text = f"The product you asked about is back in stock at الخريصي:\n\n{p['name']}\n{SITE_URL}/product/{product_id}"
                inner = f"<p>The product you asked about is back in stock:</p><h2>{esc(p['name'])}</h2>"
                cta = "View product"
            send_email_async(r["email"], subject, text,
                             email_shell(lang, inner, cta, f"{SITE_URL}/product/{product_id}"))
        return len(rows)
    except Exception:
        return 0

ORDER_TRANSITIONS = {
    "new": {"confirmed", "cancelled"},
    "confirmed": {"preparing", "shipped", "cancelled"},
    "preparing": {"shipped", "cancelled"},
    "shipped": {"delivered"},
    "delivered": set(), "cancelled": set(),
}

def apply_order_status(oid, new_status, strict=False):
    """منطق حالة الطلب الموحّد للويب وبوت تيليجرام: إلغاء يرجّع مخزون/كوبون مرة واحدة،
    وضغطة مكررة على نفس الحالة لا تعمل حاجة، والإيميل يتبعت عند التغيير الفعلي بس."""
    if new_status not in STATUSES:
        return {"ok": False, "error": "bad_status"}
    with closing(db()) as c:
        c.execute("BEGIN IMMEDIATE")
        o = c.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
        if not o:
            c.rollback(); return {"ok": False, "error": "not_found"}
        order = dict(o)
        if o["status"] == new_status:
            c.rollback(); return {"ok": True, "changed": False, "order": order}
        if o["status"] == "cancelled":
            c.rollback(); return {"ok": False, "error": "cancelled_terminal", "order": order}
        if strict and new_status not in ORDER_TRANSITIONS.get(o["status"], set()):
            c.rollback(); return {"ok": False, "error": "bad_transition", "order": order}
        if new_status == "cancelled" and not o["stock_restored"]:
            for i in c.execute("SELECT product_id,variant_id,qty FROM order_items WHERE order_id=?", (oid,)):
                if i["variant_id"]:
                    c.execute("UPDATE product_variants SET stock=stock+? WHERE id=?", (i["qty"], i["variant_id"]))
                if i["product_id"]:
                    if i["variant_id"]:
                        sync_product_aggregate(c, i["product_id"])
                    else:
                        c.execute("UPDATE products SET stock=stock+? WHERE id=?", (i["qty"], i["product_id"]))
            if o["coupon_id"]:
                c.execute("UPDATE coupons SET used_count=MAX(used_count-1,0) WHERE id=?", (o["coupon_id"],))
            elif o["coupon_code"]:
                c.execute("UPDATE coupons SET used_count=MAX(used_count-1,0) WHERE code=?", (o["coupon_code"],))
            c.execute("UPDATE orders SET status='cancelled',stock_restored=1 WHERE id=?", (oid,))
        else:
            c.execute("UPDATE orders SET status=? WHERE id=?", (new_status, oid))
        items = c.execute("SELECT * FROM order_items WHERE order_id=?", (oid,)).fetchall()
        cust = (c.execute("SELECT * FROM users WHERE id=?", (o["user_id"],)).fetchone()
                if o["user_id"] else None)
        c.commit()
    order["status"] = new_status
    if cust:
        lines = [(i["product_id"], i["product_name"], i["unit_price_cents"], i["qty"]) for i in items]
        email_order_to_customer(cust, cust["lang"] or "ar", order["order_no"], order["customer_name"],
                                order["governorate"], order["city"], order["address"],
                                order["payment_method"], lines, order["subtotal_cents"],
                                order["discount_cents"], order["coupon_code"],
                                order["shipping_cents"], order["total_cents"], status=new_status)
    return {"ok": True, "changed": True, "order": order}

def paired_admin_id(c):
    r = c.execute("SELECT telegram_user_id FROM telegram_admin WHERE id=1").fetchone()
    return r[0] if r else None

def audit_bot(tgid, action, detail=""):
    try:
        with closing(db()) as c:
            c.execute("INSERT INTO bot_audit(telegram_user_id,action,detail,created_at) VALUES(?,?,?,?)",
                      (int(tgid), str(action)[:80], str(detail)[:300],
                       datetime.now(timezone.utc).isoformat()))
            c.commit()
    except Exception:
        pass

def telegram_send(chat_id, text, reply_markup=None):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not token or not chat_id: return
    def _send():
        try:
            payload = {"chat_id": chat_id, "text": text}
            if reply_markup: payload["reply_markup"] = reply_markup
            req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage",
                data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=10) as r: r.read()
        except Exception as e:
            print(f"telegram send failed: {type(e).__name__}", flush=True)
    threading.Thread(target=_send, daemon=True).start()

def order_keyboard(status, order_no):
    """أزرار حالة الطلب في تيليجرام حسب الحالة الحالية (callback_data قصيرة < 64 بايت)."""
    nxt = {"new": [("✅ تأكيد", "confirmed"), ("❌ إلغاء", "cancelled")],
           "confirmed": [("📦 بيتجهز", "preparing"), ("🚚 اتشحن", "shipped"), ("❌ إلغاء", "cancelled")],
           "preparing": [("🚚 اتشحن", "shipped"), ("❌ إلغاء", "cancelled")],
           "shipped": [("✔️ اتسلّم", "delivered")]}.get(status, [])
    if not nxt: return None
    return {"inline_keyboard": [[{"text": label, "callback_data": f"o:{order_no}:{st}"}
                                 for label, st in nxt]]}

RETURN_STATUSES = {"pending": "قيد المراجعة", "accepted": "تم القبول",
                   "rejected": "تم الرفض", "completed": "اكتمل"}
RETURN_STATUSES_EN = {"pending": "Under review", "accepted": "Accepted",
                      "rejected": "Rejected", "completed": "Completed"}

# صفحات الثقة: مسودات مبنية على التشغيل الفعلي بس، قابلة للتعديل من إعدادات الأدمن
TRUST_PAGES = ["about", "shipping", "returns", "privacy", "terms", "faq"]
TRUST_DEFAULTS = {
 ("about", "ar"): "الخريصي متجر مستحضرات تجميل: عناية بالبشرة والشعر ومكياج وعطور.\n\nكل عميل ليه حسابه الخاص، وطلباته محفوظة فيه ويقدر يتابع حالة كل طلب برقم الطلب من حسابه.\n\nالدفع عند الاستلام متاح، ووسائل الدفع التانية بتظهر عند إتمام الطلب لما تكون متاحة.\n\nملحوظة: دي نسخة تجريبية — المنتجات المعروضة للمعاينة فقط وليست للبيع بعد، وأسعارها تجريبية.",
 ("about", "en"): "Alkhuraisi is a cosmetics store: skincare, hair care, makeup and perfume.\n\nEvery customer has their own account where their orders are saved, and each order can be tracked by its order number from the account.\n\nCash on delivery is available; other payment methods appear at checkout when available.\n\nNote: this is a trial version — the products shown are for preview only and not for sale yet, and their prices are sample prices.",
 ("shipping", "ar"): "بنوصّل لكل محافظات مصر. رسوم التوصيل بتظهر عند إتمام الطلب حسب المحافظة اللي اخترتها، وبتتضاف على إجمالي الطلب قبل ما تأكد.\n\nبعد ما تعمل الطلب هتقدر تتابع حالته خطوة بخطوة من حسابك برقم الطلب، وهيوصلك إيميل بتأكيد الطلب وبكل تغيير في حالته على إيميلك المؤكد.\n\nاتأكد إن العنوان ورقم الموبايل مكتوبين صح عشان التوصيل يتم من غير تأخير.",
 ("shipping", "en"): "We deliver to every governorate in Egypt. The delivery fee is shown at checkout based on the governorate you choose, and is added to your order total before you confirm.\n\nAfter placing an order you can follow its status step by step from your account using the order number, and you will receive an email confirmation and status updates on your verified email.\n\nPlease make sure your address and mobile number are correct so delivery goes smoothly.",
 ("returns", "ar"): "لو وصلك طلب وعايز تطلب استرجاع أو استبدال، تقدر تبعت طلب من صفحة الطلب في حسابك وتكتب السبب، وهنراجع الطلب ونرد عليك بالإيميل بحالة الطلب.\n\nلأسباب صحية، المنتج المفتوح أو المستخدم لا يُسترجع إلا لو فيه عيب تصنيع واضح — السياسة النهائية تُعتمد من صاحب المتجر قبل الإطلاق.\n\nحالة طلب الاسترجاع أو الاستبدال هتظهر في حسابك.",
 ("returns", "en"): "If you received an order and want to request a return or exchange, you can send a request from the order page in your account with the reason, and we will review it and reply by email with its status.\n\nThe status of your return or exchange request appears in your account, and you will receive an email whenever it changes.",
 ("privacy", "ar"): "بنجمع البيانات اللي محتاجينها لتنفيذ طلبك بس: الاسم ورقم الموبايل والبريد الإلكتروني وعنوان التوصيل.\n\nبنستخدم بريدك الإلكتروني لتأكيد حسابك وإرسال تأكيدات الطلبات وتحديثات حالتها، ومش بنبيع بياناتك لأي جهة.\n\nكلمة السر بتتخزن مشفرة، وتقدر تغيّرها من حسابك في أي وقت. إحصائيات المتجر الداخلية بتقيس مشاهدات المنتجات والإضافات للسلة وكلمات البحث من غير تتبع خارجي ومن غير تخزين عنوان IP.",
 ("privacy", "en"): "We collect only the data needed to fulfil your order: name, mobile number, email address, and delivery address.\n\nYour email is used to verify your account and to send order confirmations and status updates, and we do not sell your data to anyone.\n\nYour password is stored hashed, and you can change it from your account at any time. Internal store analytics measure product views, add-to-cart actions, and search terms without external tracking and without storing IP addresses.",
 ("terms", "ar"): "باستخدامك المتجر وإنشاء حساب، أنت موافق على الشروط دي.\n\nالأسعار والمخزون المعروضين في المتجر هما المعتمدين وقت تأكيد الطلب، ورسوم التوصيل بتظهر عند إتمام الطلب حسب المحافظة. الدفع عند الاستلام متاح، ووسائل الدفع التانية بتظهر عند إتمام الطلب لما تكون متاحة.\n\nرقم الطلب اللي بيظهر بعد التأكيد هو مرجعك لمتابعة الطلب من حسابك. من حقنا نلغي أي طلب بياناته غير صحيحة أو تعذر التواصل مع صاحبه، وفي الحالة دي بيرجع المخزون والكوبون المستخدم تلقائيًا.",
 ("terms", "en"): "By using the store and creating an account, you agree to these terms.\n\nThe prices and stock shown in the store are the ones that apply when your order is confirmed, and the delivery fee is shown at checkout based on the governorate. Cash on delivery is available, and other payment methods appear at checkout when available.\n\nThe order number shown after confirmation is your reference for tracking the order from your account. We may cancel an order with incorrect details or an unreachable customer; in that case stock and any used coupon are restored automatically.",
 ("faq", "ar"): "إزاي أطلب؟\nاعمل حساب وأكّد إيميلك، ضيف المنتجات للسلة، وبعدين أكّد الطلب من صفحة إتمام الطلب.\n\nإزاي أتابع طلبي؟\nمن حسابك برقم الطلب اللي ظهر بعد التأكيد، من غير ما تحتاج رقم موبايل.\n\nالدفع إزاي؟\nالدفع عند الاستلام متاح دايمًا، وفودافون كاش بيظهر عند إتمام الطلب لما يكون متاح.\n\nرسوم التوصيل كام؟\nبتظهر عند إتمام الطلب حسب المحافظة قبل ما تأكد الطلب.\n\nالمنتج خلصان، أعمل إيه؟\nسجّل دخولك ودوس «علّمني لما يتوفر» في صفحة المنتج وهنبعتلك إيميل أول ما يرجع.\n\nأقدر أقيم منتج؟\nأيوه، بعد ما طلبك اللي فيه المنتج يتسلّم، من صفحة المنتج أو من طلبك في حسابك.",
 ("faq", "en"): "How do I order?\nCreate an account, verify your email, add products to the cart, then confirm from the checkout page.\n\nHow do I track my order?\nFrom your account using the order number shown after confirmation, no mobile number needed.\n\nHow do I pay?\nCash on delivery is always available, and Vodafone Cash appears at checkout when available.\n\nHow much is delivery?\nIt is shown at checkout based on your governorate before you confirm the order.\n\nA product is out of stock, what can I do?\nSign in and tap “Notify me when available” on the product page and we will email you when it is back.\n\nCan I review a product?\nYes, after an order containing it is delivered, from the product page or from your order in your account.",
}
def trust_page_text(c, slug, lang):
    custom = setting(c, f"page_{slug}_{lang}")
    return custom if custom.strip() else TRUST_DEFAULTS.get((slug, lang), "")


# ---------- أيقونات SVG موحّدة (خط واحد، وزن واحد) ----------
_ICON_PATHS = {
 "home": '<path d="M4 11.5 12 4l8 7.5"/><path d="M6 10v9h12v-9"/><path d="M10 19v-5h4v5"/>',
 "heart": '<path d="M12 20.5C7 16.5 3.5 13.3 3.5 9.6 3.5 6.8 5.6 4.8 8.1 4.8c1.6 0 3.1.9 3.9 2.2.8-1.3 2.3-2.2 3.9-2.2 2.5 0 4.6 2 4.6 4.8 0 3.7-3.5 6.9-8.5 10.9Z"/>',
 "cart": '<path d="M3 4h2.2l2.3 11.2a1.8 1.8 0 0 0 1.8 1.4h7.9a1.8 1.8 0 0 0 1.8-1.4L20.5 8H6"/><circle cx="10" cy="20.4" r="1.4"/><circle cx="17.5" cy="20.4" r="1.4"/>',
 "truck": '<path d="M3 7h11v9H3z"/><path d="M14 10h4l3 3v3h-7"/><circle cx="7" cy="18.4" r="1.7"/><circle cx="17" cy="18.4" r="1.7"/><path d="M8.7 18.4h6.6"/>',
 "cash": '<rect x="2.5" y="6" width="19" height="12" rx="2"/><circle cx="12" cy="12" r="3"/><path d="M6 9.5h.01M18 14.5h.01"/>',
 "box": '<path d="M12 3.5 4 7.5v9l8 4 8-4v-9Z"/><path d="M4 7.5 12 11.5l8-4"/><path d="M12 11.5v9"/>',
 "search": '<circle cx="11" cy="11" r="6.5"/><path d="m20.5 20.5-4.8-4.8"/>',
 "user": '<circle cx="12" cy="8" r="3.8"/><path d="M4.5 20c1-3.6 4-5.4 7.5-5.4s6.5 1.8 7.5 5.4"/>',
 "track": '<path d="M5 4h14v16H5z"/><path d="M9 4.5V3h6v1.5"/><path d="m9 13 2 2 4-4.5"/>',
 "chat": '<path d="M20 12a8 8 0 1 1-3.6-6.7L20 4l-.9 3.4c.6 1.4.9 2.9.9 4.6Z"/><path d="M8.5 11h7M8.5 14.5h4.5"/>',
 "star": '<path d="m12 3.5 2.6 5.3 5.9.9-4.3 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8L3.5 9.7l5.9-.9Z"/>',
 "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.8 5.7 3.8 9S14.5 18.4 12 21c-2.5-2.6-3.8-5.7-3.8-9S9.5 5.6 12 3Z"/>',
 "feather": '<path d="M20 4c-6 .5-11 3.5-13.5 9C5 16.5 5 20 5 20s3.5 0 7-1.5C17.5 16 19.5 10 20 4Z"/><path d="M5 20C8 14 12.5 9.5 18 6.5"/>',
}
def icon(name, size=20, filled=False):
    fill = "currentColor" if filled else "none"
    return (f'<svg class="ic" width="{size}" height="{size}" viewBox="0 0 24 24" fill="{fill}" '
            f'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
            f'aria-hidden="true" focusable="false">{_ICON_PATHS[name]}</svg>')

def feather_deco(cls="feather-deco"):
    """زخرفة بتلات وردية هادية بهوية الخريصي (مش شعار)."""
    petals = "".join(
        f'<g transform="translate({x} {y}) rotate({r}) scale({sc})" opacity="{op}">'
        f'<path d="M12 2C7 7 5 12 12 22C19 12 17 7 12 2Z"/>'
        f'<path d="M12 5V19"/></g>'
        for x, y, r, sc, op in [(0,0,0,7,.10),(170,50,24,5,.07),(330,-30,-14,8,.08),
                                (500,80,18,5.5,.06),(660,-10,-20,7.5,.09),(820,60,12,5,.06)])
    return (f'<svg class="{cls}" viewBox="0 0 960 240" preserveAspectRatio="xMidYMid slice" '
            f'fill="none" stroke="#e2607f" stroke-width="1.1" aria-hidden="true" focusable="false">{petals}</svg>')

def logo_svg(size=38, cls="brand-logo"):
    """شعار الخريصي الرسمي (مفهوم 5 المختار): مونوجرام حرف «خ» داخل حلقة مزدوجة،
    بألوان rose-gold تناسب الوردي الناعم. SVG مضمّن من غير اعتماد على خط."""
    return (f'<svg class="{cls}" width="{size}" height="{size}" viewBox="0 0 200 200" role="img" '
            f'aria-label="الخريصي" focusable="false">'
            '<rect width="200" height="200" rx="44" fill="#fff1f3"/>'
            '<circle cx="100" cy="100" r="80" fill="none" stroke="#b76e79" stroke-width="5"/>'
            '<circle cx="100" cy="100" r="69" fill="none" stroke="#d29aa4" stroke-width="2.5"/>'
            '<polygon points="20,100 27,93 34,100 27,107" fill="#b76e79"/>'
            '<polygon points="166,100 173,93 180,100 173,107" fill="#b76e79"/>'
            '<path d="M142 72 C140 82 133 86 123 86 L84 86 C66 86 56 99 62 115 '
            'C68 137 91 150 111 145 C130 140 140 121 132 105" fill="none" stroke="#9c4a5e" '
            'stroke-width="9.5" stroke-linecap="round" stroke-linejoin="round"/>'
            '<polygon points="102,46 114,60 102,74 90,60" fill="#c94f6d"/>'
            '<path d="M78 158 H122" stroke="#b76e79" stroke-width="3.5" stroke-linecap="round"/>'
            '<polygon points="68,158 73,153 78,158 73,163" fill="#b76e79"/>'
            '<polygon points="122,158 127,153 132,158 127,163" fill="#b76e79"/></svg>')

def empty_state(icon_name, title, text, btn_label="", href="/"):
    btn = f'<a class="btn" href="{href}">{esc(btn_label)}</a>' if btn_label else ""
    return (f'<div class="empty-state"><div class="empty-ic">{icon(icon_name, 40)}</div>'
            f'<h3>{esc(title)}</h3><p class="muted">{esc(text)}</p>{btn}</div>')

def noimg_placeholder(name, cls="noimg"):
    """Placeholder بهوية المتجر: زخرفة ريش + أول حرف من اسم المنتج، من غير إيموجي عملاق."""
    initial = esc((str(name or "").strip()[:1]) or "خ")
    return (f'<div class="{cls}" aria-hidden="true">{feather_deco("feather-deco deco-sm")}'
            f'<span class="noimg-initial">{initial}</span></div>')


EYE_SVG = ('<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
           'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7Z"/>'
           '<circle cx="12" cy="12" r="3"/></svg>')
EYE_OFF_SVG = ('<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
               'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9.9 5.2A9.5 9.5 0 0 1 12 5c6.5 0 10 7 10 7a17.6 17.6 0 0 1-3.2 3.9M6.6 6.9A16.9 16.9 0 0 0 2 12s3.5 7 10 7c1.5 0 2.9-.4 4.1-1"/>'
               '<path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/><path d="m3 3 18 18"/></svg>')

def pw_field(lang, attrs):
    """حقل كلمة سر مخفي افتراضيًا مع زر عين للإظهار/الإخفاء."""
    show, hide = t(lang, "show_password"), t(lang, "hide_password")
    return (f'<span class="pw-wrap"><input type="password" {attrs}>'
            f'<button type="button" class="pw-toggle" aria-label="{show}" aria-pressed="false" '
            f'data-show="{show}" data-hide="{hide}">{EYE_SVG}</button></span>')


def layout(title, body, store="متجرنا", user=None, account=True, description="", lang="ar", next_path="/", extra_head="", og_image="", csrf=""):
    whatsapp = ""
    if account:
        try:
            with closing(db()) as c: whatsapp = setting(c, "whatsapp_number")
        except Exception: whatsapp = ""
    wa_digits = re.sub(r"\D", "", whatsapp or "")
    if wa_digits.startswith("0"): wa_digits = "20" + wa_digits[1:]
    wa_html = f'<a href="https://wa.me/{wa_digits}" target="_blank" rel="noopener">{icon("chat",18)}{t(lang,"whatsapp")}</a>' if wa_digits else ""
    desc = description or f"{store} — {t(lang,'desc_default')}"
    other = "en" if lang == "ar" else "ar"
    canon_path = next_path if next_path.startswith("/") else "/"
    canon = SITE_URL + canon_path
    sep = "&" if "?" in canon_path else "?"
    og_src = og_image or f"{SITE_URL}/static/og-home.png"
    og_img = (f'<meta property="og:image" content="{esc(og_src)}">'
              + ('' if og_image else '<meta property="og:image:width" content="1200">'
                 '<meta property="og:image:height" content="630">'
                 '<meta property="og:image:type" content="image/png">')
              + f'<meta name="twitter:card" content="summary_large_image">'
              f'<meta name="twitter:title" content="{esc(title)} | {esc(store)}">'
              f'<meta name="twitter:description" content="{esc(desc)}">'
              f'<meta name="twitter:image" content="{esc(og_src)}">')
    if account and user:
        account_html = ('<a href="/account">' + icon("user",19) + t(lang,'account') + ' (' + esc(user['name'].split()[0]) + ')</a>')
        logout_html = ('<form method="post" action="/logout" class="logout-form"><input type="hidden" name="csrf" value="'
                       + esc(csrf) + '"><button class="logout-btn">' + t(lang,'logout') + '</button></form>')
    elif account:
        account_html = ('<a href="/login">' + icon("user",19) + t(lang,'login') + '</a>'
                        '<a class="register-btn" href="/register"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="9" cy="8" r="3.6"/><path d="M3.5 19c.7-3 2.8-4.5 5.5-4.5S13.8 16 14.5 19"/><path d="M18.5 8v6M15.5 11h6"/></svg>'
                        + t(lang,'register') + '</a>')
        logout_html = ''
    else:
        account_html = logout_html = ''
    reviews_html = ('<a href="/reviews">' + icon("star",19) + t(lang,'nav_reviews') + '</a>') if account else ''
    wish_fab_html = (f'<a id="wishFab" href="/wishlist" aria-label="{t(lang,"wishlist")}" data-label="{t(lang,"wishlist")}">'
                     f'{icon("heart",24)}<span class="wish-count" aria-hidden="true">0</span></a>') if account else ''
    lang_href = f"/lang/{other}?next={quote(next_path)}"
    lang_label = 'English' if lang == 'ar' else 'العربية'
    if account and user:
        drawer_account_html = ('<a href="/account">' + icon("user",20) + t(lang,'account') + ' (' + esc(user['name'].split()[0]) + ')</a>')
        drawer_logout_html = ('<form method="post" action="/logout" class="drawer-logout"><input type="hidden" name="csrf" value="'
                              + esc(csrf) + '"><button>' + t(lang,'logout') + '</button></form>')
    elif account:
        drawer_account_html = ('<a href="/login">' + icon("user",20) + t(lang,'login') + '</a>'
                               '<a class="drawer-register" href="/register">' + icon("user",20) + t(lang,'register') + '</a>')
        drawer_logout_html = ''
    else:
        drawer_account_html = drawer_logout_html = ''
    menu_btn_html = (f'<button id="menuBtn" type="button" aria-expanded="false" aria-controls="mobileDrawer" '
                     f'aria-label="{t(lang,"menu")}"><span></span><span></span><span></span></button>') if account else ''
    mobile_tools_html = (f'<div class="mobile-tools"><a class="mobile-cart" href="/cart" aria-label="{t(lang,"cart")}">'
                         f'{icon("cart",23)}<span class="cart-count-num mobile-cart-count">0</span></a>'
                         f'<a class="lang-btn" href="{lang_href}">{lang_label}</a></div>') if account else ''
    drawer_html = (f'<div id="drawerBackdrop" hidden></div>'
                   f'<aside id="mobileDrawer" role="dialog" aria-modal="true" aria-label="{t(lang,"menu")}" hidden>'
                   f'<div class="drawer-head"><span class="drawer-brand">{logo_svg(36)} {esc(store)}</span>'
                   f'<button id="drawerClose" type="button" aria-label="{t(lang,"menu_close")}">✕</button></div>'
                   f'<nav aria-label="{t(lang,"menu")}">'
                   f'<a href="/">{icon("home",20)}{t(lang,"home")}</a>'
                   f'<a href="/track">{icon("track",20)}{t(lang,"track")}</a>'
                   f'{drawer_account_html}'
                   f'<a href="/reviews">{icon("star",20)}{t(lang,"nav_reviews")}</a>'
                   f'<a href="/cart">{icon("cart",20)}{t(lang,"cart")} (<span class="cart-count-num">0</span>)</a>'
                   f'<a href="/wishlist">{icon("heart",20)}{t(lang,"wishlist")}</a>'
                   f'<a href="{lang_href}">{icon("globe",20) if "globe" in _ICON_PATHS else ""}{lang_label}</a>'
                   f'</nav>{drawer_logout_html}</aside>') if account else ''
    return HTMLResponse(f"""<!doctype html><html lang="{lang}" dir="{"rtl" if lang=="ar" else "ltr"}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="{esc(desc)}">
<meta property="og:title" content="{esc(title)} | {esc(store)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{esc(canon)}">{og_img}
<link rel="canonical" href="{esc(canon)}">
<link rel="alternate" hreflang="ar" href="{esc(SITE_URL + canon_path + sep + 'lang=ar')}">
<link rel="alternate" hreflang="en" href="{esc(SITE_URL + canon_path + sep + 'lang=en')}">
<link rel="alternate" hreflang="x-default" href="{esc(canon)}">{extra_head}
<meta name="theme-color" content="#fff1f3">
<link rel="preload" href="/static/fonts/cairo-arabic.woff2" as="font" type="font/woff2" crossorigin>
<link rel="manifest" href="/manifest.webmanifest">
<link rel="icon" type="image/svg+xml" href="/static/brand/logo.svg"><link rel="icon" type="image/png" sizes="32x32" href="/static/brand/favicon-32.png"><link rel="icon" type="image/png" sizes="16x16" href="/static/brand/favicon-16.png"><link rel="apple-touch-icon" sizes="180x180" href="/static/brand/apple-touch-icon.png">
<title>{esc(title)} | {esc(store)}</title>
<style>
@font-face{{font-family:'Cairo';src:url(/static/fonts/cairo-arabic.woff2) format('woff2');font-weight:200 1000;font-style:normal;font-display:swap;unicode-range:U+0600-06FF,U+0750-077F,U+0870-0891,U+0897-08E1,U+08E3-08FF,U+200C-200E,U+2010-2011,U+204F,U+2E41,U+FB50-FDFF,U+FE70-FE74,U+FE76-FEFC}}
@font-face{{font-family:'Cairo';src:url(/static/fonts/cairo-latin.woff2) format('woff2');font-weight:200 1000;font-style:normal;font-display:swap;unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}}
:root{{--navy-950:#431826;--navy-900:#5b2333;--navy-800:#7a3049;--navy-700:#9c4a5e;--navy-600:#b76e79;--navy-100:#f6d9df;--navy-50:#fff1f3;
--gold-300:#f4a7ba;--gold-500:#e2607f;--gold-600:#c94f6d;--gold-800:#a83a56;
--sand-50:#fbf9f2;--sand-100:#fff5f6;--sand-200:#e8e4d8;--sand-300:#f3d7dd;--sand-400:#c9c2a8;--cream:#f5edd3;
--gray-500:#6b7280;--gray-400:#9ca3af;--success:#166534;--success-bg:#dcfce7;--warn:#92400e;--warn-bg:#fef3c7;
--danger:#b91c1c;--danger-bg:#fee2e2;--danger-line:#fecaca;
--bg:var(--navy-900);--bg2:var(--navy-800);--card:#ffffff;--ink:#3d1a26;--muted:#7a5a63;--gold:var(--gold-500);--gold2:var(--gold-600);--gold-dark:var(--gold-800);--line:var(--sand-300);
--sp-1:4px;--sp-2:8px;--sp-3:12px;--sp-4:16px;--sp-5:20px;--sp-6:24px;--sp-8:32px;--sp-10:40px;
--r-sm:10px;--r-md:14px;--r-lg:18px;--r-xl:22px;--r-pill:999px;
--shadow-sm:0 2px 10px rgba(11,16,32,.06);--shadow-md:0 8px 24px rgba(11,16,32,.14);--shadow-lg:0 16px 38px rgba(11,16,32,.20);
--dur-fast:160ms;--dur-base:240ms;--dur-slow:560ms;--ease:cubic-bezier(.22,.8,.3,1)}}
*{{box-sizing:border-box}}html,body{{overflow-x:clip}}body{{font-family:'Cairo',system-ui,-apple-system,'Segoe UI',Tahoma,sans-serif;margin:0;background:var(--sand-100);color:var(--ink);line-height:1.75;font-size:16.5px}}
h1,h2,h3,h4{{line-height:1.4;font-weight:900;margin:.6em 0 .45em}}h1{{font-size:clamp(27px,4.5vw,38px)}}h2{{font-size:clamp(22px,3.4vw,29px)}}h3{{font-size:19px;font-weight:800}}
.ic{{flex:none;vertical-align:-4px}}img{{max-width:100%}}
a{{color:var(--gold-dark);text-underline-offset:3px}}a:hover{{color:var(--bg)}}header{{background:linear-gradient(120deg,var(--bg),var(--bg2));color:#fff;padding:10px 18px;display:flex;gap:10px 18px;align-items:center;flex-wrap:wrap;position:sticky;top:0;z-index:20;box-shadow:0 4px 18px rgba(0,0,0,.25);border-bottom:2px solid var(--gold)}}
header nav{{flex:1;display:flex;gap:4px 14px;align-items:center;justify-content:center;flex-wrap:wrap}}
header nav a{{display:inline-flex;align-items:center;gap:6px;min-height:44px;padding:8px 6px;white-space:nowrap;border-radius:10px}}
header a.register-btn{{background:linear-gradient(135deg,var(--gold),var(--gold2));color:#3d1a26;font-weight:900;border-radius:999px;padding:9px 17px;box-shadow:0 3px 12px rgba(212,175,55,.4);transition:filter .16s,transform .16s,box-shadow .16s}}
header a.register-btn:hover{{color:#3d1a26;filter:brightness(1.08);transform:translateY(-1px)}}header a.register-btn:active{{transform:translateY(0) scale(.98)}}header a.register-btn svg{{flex:none}}
header a.lang-btn{{border:1px solid var(--gold);border-radius:999px;padding:8px 14px}}
header .logout-form{{display:inline-flex;margin:0;flex:none;padding-inline-start:16px;border-inline-start:1px solid rgba(212,175,55,.5)}}header .logout-btn{{background:none;border:0;color:var(--cream);font:inherit;font-weight:600;cursor:pointer;display:inline-flex;align-items:center;min-height:44px;padding:8px 6px;white-space:nowrap;border-radius:10px}}
header .logout-btn:hover{{color:var(--gold)}}header .logout-btn:active{{transform:scale(.98)}}
header a{{color:var(--cream);text-decoration:none;font-weight:600}}header a:hover{{color:var(--gold)}}
header .brand{{font-size:23px;font-weight:900;color:#fff;white-space:nowrap;display:inline-flex;align-items:center;min-height:44px}}
header .brand .falcon{{color:var(--gold)}}
main{{max-width:1150px;margin:auto;padding:22px 16px 70px}}
.hero{{background:radial-gradient(900px 380px at 85% -10%,var(--navy-700) 0,var(--bg) 55%);color:#fff;border-radius:22px;padding:44px 30px;margin-bottom:24px;border:1px solid var(--navy-600);position:relative;overflow:hidden}}
.hero h1{{font-size:clamp(30px,6vw,52px);margin:0 0 10px;font-weight:900}}.hero h1 .gold{{color:var(--gold)}}
.hero p{{color:var(--navy-100);font-size:18px;max-width:560px;line-height:1.8;margin:0 0 20px}}
.hero .perks{{display:flex;gap:10px;flex-wrap:wrap;margin-top:18px}}
.hero .perk{{background:rgba(255,255,255,.08);border:1px solid rgba(212,175,55,.45);color:var(--cream);padding:7px 14px;border-radius:999px;font-size:14px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(230px,100%),1fr));gap:18px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:18px;overflow:hidden;transition:transform .18s,box-shadow .18s;display:flex;flex-direction:column}}
@media(hover:hover) and (pointer:fine){{.card:hover{{transform:translateY(-5px);box-shadow:0 14px 30px rgba(11,16,32,.16)}}}}
.card-img{{position:relative}}.card img{{width:100%;height:220px;object-fit:cover;display:block;background:var(--sand-200)}}
.noimg{{height:220px;display:flex;align-items:center;justify-content:center;font-size:74px;background:linear-gradient(140deg,var(--bg2),var(--navy-700))}}
.card .p{{padding:15px;display:flex;flex-direction:column;gap:7px;flex:1}}.card h3{{margin:0;font-size:19px}}.card h3 a{{color:var(--ink);text-decoration:none}}
.card h3 a:hover{{color:var(--gold2)}}.price{{font-weight:900;font-size:21px;color:var(--bg)}}
.muted{{color:var(--muted)}}.badge{{position:absolute;top:12px;inset-inline-start:12px;padding:4px 11px;border-radius:999px;font-size:13px;font-weight:800;z-index:2}}
.badge-in{{background:var(--success-bg);color:var(--success)}}.badge-low{{background:var(--warn-bg);color:var(--warn)}}.badge-out{{background:var(--danger-bg);color:var(--danger)}}
.wish-btn{{position:absolute;top:10px;inset-inline-end:10px;width:44px;height:44px;border-radius:50%;border:1px solid var(--line);background:rgba(255,255,255,.96);font-size:20px;cursor:pointer;color:var(--gray-500);z-index:2;line-height:1;display:flex;align-items:center;justify-content:center;box-shadow:0 2px 8px rgba(11,16,32,.14);transition:transform .16s,color .16s,border-color .16s,box-shadow .16s}}
.wish-btn:hover{{color:var(--danger);border-color:#fecaca;transform:translateY(-1px);box-shadow:0 5px 14px rgba(11,16,32,.18)}}.wish-btn:active{{transform:scale(.93)}}
.wish-btn.active{{color:var(--danger);border-color:#fecaca}}
.btn{{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:48px;background:linear-gradient(135deg,var(--gold),var(--gold2));color:#3d1a26;border:1px solid transparent;padding:12px 22px;border-radius:12px;cursor:pointer;text-decoration:none;font:inherit;font-size:16px;font-weight:800;line-height:1.25;text-align:center;box-shadow:0 3px 10px rgba(184,145,42,.28);transition:filter .16s,transform .16s,box-shadow .16s,background-color .16s,color .16s,border-color .16s;-webkit-tap-highlight-color:transparent;touch-action:manipulation}}
.btn:hover{{filter:brightness(1.06);transform:translateY(-1px);box-shadow:0 6px 16px rgba(184,145,42,.32)}}
.btn:active{{transform:translateY(0) scale(.98);box-shadow:0 2px 6px rgba(184,145,42,.25)}}
.btn2{{background:#fff;color:var(--bg);border-color:var(--sand-400);box-shadow:none}}
.btn2:hover{{background:var(--bg);color:var(--gold);border-color:var(--bg);filter:none;box-shadow:0 6px 16px rgba(11,16,32,.22)}}
.btn-danger{{background:#fff;color:var(--danger);border-color:var(--danger-line);box-shadow:none}}
.btn-danger:hover{{background:var(--danger);color:#fff;border-color:var(--danger);filter:none;box-shadow:0 6px 16px rgba(185,28,28,.25)}}
.btn-sm{{min-height:44px;padding:9px 16px;font-size:15px;border-radius:10px}}
.btn-block{{width:100%;margin-top:auto}}
.btn:disabled,.btn[aria-disabled=true]{{background:var(--sand-200);color:var(--gray-500);border-color:var(--line);box-shadow:none;filter:none;transform:none;cursor:not-allowed}}
.btn.is-loading{{pointer-events:none;opacity:.88}}
.btn.is-loading:after{{content:"";width:16px;height:16px;flex:none;border-radius:50%;border:2px solid currentColor;border-top-color:transparent;animation:btn-spin .7s linear infinite}}
@keyframes btn-spin{{to{{transform:rotate(360deg)}}}}
.btn.is-added{{background:var(--success);color:#fff;border-color:var(--success);box-shadow:0 6px 16px rgba(22,101,52,.28)}}
input,select,textarea{{width:100%;min-height:48px;padding:12px 14px;border:1px solid var(--sand-400);border-radius:11px;font:inherit;font-size:16px;background:#fff;color:var(--ink);transition:border-color .16s,box-shadow .16s}}
input:focus,select:focus,textarea:focus{{outline:none;border-color:var(--gold-dark);box-shadow:0 0 0 3px rgba(212,175,55,.35)}}
a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible{{outline:3px solid var(--gold);outline-offset:2px;box-shadow:0 0 0 5px rgba(11,16,32,.88)}}
.skip-link{{position:absolute;inset-inline-start:12px;top:-60px;background:var(--gold);color:#3d1a26;padding:10px 16px;border-radius:0 0 12px 12px;font-weight:800;z-index:100;transition:top .15s}}
.skip-link:focus{{top:0}}
@media(prefers-reduced-motion:reduce){{*,*:before,*:after{{transition:none!important;animation:none!important}}.card:hover{{transform:none}}}}
label{{display:block;margin:12px 0 5px;font-weight:700}}
.pw-wrap{{position:relative;display:block}}.pw-wrap input{{padding-inline-end:54px}}
.pw-toggle{{position:absolute;inset-inline-end:2px;top:50%;transform:translateY(-50%);width:44px;height:44px;border:0;border-radius:9px;background:transparent;color:var(--muted);cursor:pointer;display:flex;align-items:center;justify-content:center;padding:0}}
.pw-toggle:hover{{color:var(--ink);background:var(--sand-100)}}.pw-toggle:active{{transform:translateY(-50%) scale(.94)}}
.box{{background:#fff;border:1px solid var(--line);border-radius:16px;padding:19px;margin:14px 0;box-shadow:0 2px 10px rgba(11,16,32,.05);overflow-x:auto;overflow-wrap:break-word}}
table{{width:100%;border-collapse:collapse}}td,th{{padding:9px;border-bottom:1px solid var(--sand-300);text-align:start;vertical-align:top;overflow-wrap:break-word}}
td button{{min-width:44px;min-height:44px;padding:8px 14px;border:1px solid var(--sand-400);border-radius:10px;background:#fff;color:var(--ink);cursor:pointer;font:inherit;font-size:15px;font-weight:700;display:inline-flex;align-items:center;justify-content:center;gap:6px;transition:background-color .16s,color .16s,border-color .16s,transform .16s;touch-action:manipulation}}
td button:hover{{background:var(--sand-100);border-color:var(--gold-dark)}}td button:active{{transform:scale(.97)}}
td button.btn-danger{{color:var(--danger);border-color:var(--danger-line)}}td button.btn-danger:hover{{background:var(--danger);color:#fff;border-color:var(--danger)}}
.qty-btn{{width:44px;padding-inline:0!important;font-size:19px!important}}.qty-val{{display:inline-block;min-width:2ch;text-align:center;font-weight:800;font-variant-numeric:tabular-nums}}
.chip{{display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:10px 16px;font:inherit;cursor:pointer;transition:background-color .16s,color .16s,border-color .16s,transform .16s;touch-action:manipulation;border:1px solid var(--sand-300);border-radius:999px;margin:3px;text-decoration:none;color:var(--ink);background:#fff;font-weight:600}}
.chip:hover,.chip.on{{background:var(--bg);color:var(--gold);border-color:var(--bg)}}.chip:active{{transform:scale(.98)}}.chip.on{{box-shadow:0 3px 10px rgba(11,16,32,.22)}}
.err{{background:#fff5f5;border:1px solid #fecaca;padding:12px;border-radius:11px}}.ok{{background:#f2fbf4;border:1px solid #bfe8cc;padding:12px;border-radius:11px}}
.gallery img{{width:100%;max-height:520px;object-fit:cover;border-radius:18px}}.thumbs{{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}}.thumb-btn{{width:84px;height:84px;padding:0;border:2px solid transparent;border-radius:12px;overflow:hidden;background:var(--sand-200);cursor:pointer;transition:border-color .16s,transform .16s}}.thumb-btn:hover{{border-color:var(--gold)}}.thumb-btn:active{{transform:scale(.97)}}.thumb-btn img{{width:100%;height:100%;object-fit:cover;display:block}}
.toolbar{{display:flex;gap:9px;flex-wrap:wrap;align-items:center;margin:14px 0}}.toolbar form{{display:flex;gap:8px;flex:1;min-width:0;flex-wrap:wrap;align-items:center}}
.toolbar input[name=q]{{flex:1 1 170px;min-width:0;width:auto}}
.toolbar select{{width:auto;flex:0 1 auto;max-width:100%;min-width:0}}.toolbar label.check{{display:flex;gap:7px;align-items:center;margin:0;font-weight:600;white-space:nowrap;min-height:44px;cursor:pointer}}
.toolbar label.check input{{width:22px;height:22px;flex:none;accent-color:var(--gold2)}}input[type=checkbox],input[type=radio]{{width:22px;height:22px;min-height:0;accent-color:var(--gold2);vertical-align:middle}}
.qty-row{{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:14px 0}}.qty-row input{{width:96px;text-align:center;font-variant-numeric:tabular-nums}}
.stats{{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(220px,100%),1fr));gap:14px;margin:14px 0}}
.stat{{background:linear-gradient(140deg,var(--bg),var(--bg2));color:#fff;border-radius:16px;padding:18px;border:1px solid var(--navy-600);min-height:118px;display:flex;flex-direction:column;justify-content:center}}
.stat .num{{font-size:28px;line-height:1.2;font-weight:900;color:var(--gold);font-variant-numeric:tabular-nums}}.stat .lbl{{color:var(--navy-50);margin-top:6px;font-weight:700;line-height:1.45;text-wrap:balance}}.stat .lbl small{{display:block;color:var(--navy-100);font-size:13px;font-weight:600;margin-top:2px}}
.timeline{{display:flex;gap:0;margin:18px 0;flex-wrap:wrap}}
.tl-step{{flex:1 1 72px;min-width:0;text-align:center;color:var(--gray-400);font-size:14px;position:relative;padding-top:4px}}
.tl-step:before{{content:"";position:absolute;top:17px;inset-inline-start:-50%;width:100%;height:3px;background:#f3d7dd;z-index:0}}
.tl-step:first-child:before{{display:none}}.tl-step.done{{color:var(--ink);font-weight:700}}
.tl-step.done:before{{background:var(--gold)}}
.tl-dot{{display:flex;width:34px;height:34px;margin:0 auto 7px;border-radius:50%;background:#f3d7dd;color:var(--gray-500);align-items:center;justify-content:center;position:relative;z-index:1;font-weight:800}}
.tl-step.done .tl-dot{{background:var(--gold);color:#3d1a26}}
footer{{background:var(--bg);color:var(--navy-100);margin-top:40px;border-top:2px solid var(--gold)}}
.footer-in{{max-width:1150px;margin:auto;padding:34px 16px;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(210px,100%),1fr));gap:24px}}
footer h4{{color:var(--gold);margin:0 0 10px}}footer a{{color:var(--cream);text-decoration:none;display:flex;align-items:center;min-height:44px;margin:2px 0}}footer a:hover{{color:var(--gold)}}
.footer-bottom{{text-align:center;padding:14px;border-top:1px solid var(--navy-600);font-size:14px}}
#toast{{position:fixed;bottom:84px;left:50%;right:auto;transform:translate(-50%,20px);background:var(--bg);color:var(--cream);border:1px solid var(--gold);padding:12px 22px;border-radius:13px;font-weight:700;opacity:0;pointer-events:none;transition:.25s;z-index:60;box-shadow:0 10px 26px rgba(0,0,0,.3);max-width:92vw;text-align:center}}
#toast.show{{opacity:1;transform:translate(-50%,0)}}
#wishFab{{position:fixed;bottom:calc(22px + env(safe-area-inset-bottom));inset-inline-end:18px;width:52px;height:52px;border-radius:50%;background:linear-gradient(150deg,var(--navy-800),var(--navy-900));border:1.5px solid var(--gold);color:var(--cream);display:flex;align-items:center;justify-content:center;box-shadow:0 10px 26px rgba(11,16,32,.35);z-index:55;text-decoration:none;transition:transform .16s,color .16s,border-color .16s}}
#wishFab:hover{{color:#fda4af;transform:translateY(-2px)}}#wishFab:active{{transform:scale(.94)}}
#wishFab .wish-count{{position:absolute;top:-5px;inset-inline-end:-5px;min-width:22px;height:22px;padding:0 5px;border-radius:999px;background:var(--danger);color:#fff;font-size:12.5px;font-weight:900;line-height:22px;text-align:center;border:2px solid var(--sand-100);display:none;font-variant-numeric:tabular-nums}}
#wishFab.has-items .wish-count{{display:block}}
#mobileCartBar{{display:none}}
@media(min-width:701px){{#mobileCartBar{{display:none!important}}}}

#menuBtn,.mobile-tools,#mobileDrawer,#drawerBackdrop{{display:none}}
#drawerBackdrop{{position:fixed;inset:0;background:rgba(7,11,24,.55);z-index:80;opacity:0;transition:opacity var(--dur-base) var(--ease)}}
#drawerBackdrop.open{{opacity:1}}
#mobileDrawer{{position:fixed;top:0;bottom:0;inset-inline-start:0;width:min(80vw,320px);z-index:90;background:linear-gradient(160deg,var(--bg2),var(--bg));color:var(--cream);flex-direction:column;box-shadow:0 0 44px rgba(0,0,0,.45);border-inline-end:2px solid var(--gold);transform:translateX(-105%);transition:transform var(--dur-base) var(--ease);overflow-y:auto}}
[dir=rtl] #mobileDrawer{{transform:translateX(105%)}}
#mobileDrawer.open{{transform:translateX(0)}}
#mobileDrawer[hidden],#drawerBackdrop[hidden]{{display:none!important}}
.drawer-head{{display:flex;align-items:center;gap:10px;padding:12px 14px;border-bottom:1px solid rgba(212,175,55,.4)}}
.drawer-brand{{flex:1;font-size:20px;font-weight:900;color:#fff;white-space:nowrap;overflow:hidden}}
.drawer-brand .falcon{{color:var(--gold)}}
#drawerClose{{width:44px;height:44px;flex:none;border:1px solid rgba(212,175,55,.6);border-radius:12px;background:transparent;color:var(--cream);font-size:19px;cursor:pointer;display:flex;align-items:center;justify-content:center}}
#drawerClose:hover{{color:var(--gold)}}#drawerClose:active{{transform:scale(.94)}}
#mobileDrawer nav{{display:flex;flex-direction:column;padding:8px 10px}}
#mobileDrawer nav a{{display:flex;align-items:center;gap:12px;min-height:52px;padding:10px 12px;color:var(--cream);text-decoration:none;font-weight:700;font-size:17px;border-radius:12px;border-bottom:1px solid rgba(203,211,238,.12)}}
#mobileDrawer nav a:hover,#mobileDrawer nav a:active{{background:rgba(255,255,255,.07);color:var(--gold)}}
#mobileDrawer nav a .ic{{color:var(--gold)}}
#mobileDrawer nav a.drawer-register{{background:linear-gradient(135deg,var(--gold),var(--gold2));color:#3d1a26;font-weight:900;margin:6px 0;border-bottom:0}}
#mobileDrawer nav a.drawer-register .ic{{color:#3d1a26}}
.drawer-logout{{margin-top:auto;padding:12px 14px calc(14px + env(safe-area-inset-bottom));border-top:1px solid rgba(212,175,55,.5)}}
.drawer-logout button{{width:100%;min-height:52px;background:none;border:1px solid rgba(212,175,55,.6);border-radius:12px;color:var(--cream);font:inherit;font-weight:800;cursor:pointer}}
.drawer-logout button:hover{{color:var(--gold)}}body.drawer-open{{overflow:hidden}}
@media(max-width:900px){{header{{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:0 8px;padding:8px 12px 6px}}header .brand{{grid-column:1/-1;justify-content:center;min-height:38px}}
header nav{{width:100%;min-width:0}}header .logout-form{{align-self:center;padding-inline-start:10px}}}}
@media(max-width:700px){{.card img,.noimg{{height:175px}}
header .brand{{font-size:20px}}
header{{display:flex;flex-wrap:nowrap;align-items:center;gap:6px;padding:8px 10px}}
header nav,header .logout-form{{display:none}}
#menuBtn{{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:5px;width:44px;height:44px;flex:none;background:transparent;border:1px solid rgba(212,175,55,.65);border-radius:12px;cursor:pointer;padding:0}}
#menuBtn span{{display:block;width:20px;height:2.5px;border-radius:2px;background:var(--cream)}}
#menuBtn:active{{transform:scale(.94)}}
header .brand{{flex:1;justify-content:center;min-width:0;overflow:hidden}}
.mobile-tools{{display:flex;align-items:center;gap:4px;flex:none}}
.mobile-tools .mobile-cart{{position:relative;display:flex;align-items:center;justify-content:center;width:44px;height:44px}}
.mobile-cart-count{{position:absolute;top:1px;inset-inline-end:0;min-width:20px;height:20px;padding:0 5px;border-radius:999px;background:var(--gold);color:#3d1a26;font-size:12px;font-weight:900;line-height:20px;text-align:center;font-variant-numeric:tabular-nums}}
header a.lang-btn{{padding:6px 10px;min-height:44px;display:inline-flex;align-items:center}}
#mobileDrawer{{display:flex}}#drawerBackdrop{{display:block}}
.hero{{padding:28px 18px}}.hero p{{font-size:16px}}main{{padding:18px 12px 110px}}
.box{{padding:15px 13px}}table{{font-size:14.5px}}td,th{{padding:7px 4px}}td button{{min-width:44px;min-height:44px;padding:7px 10px}}
.toolbar input[name=q]{{flex-basis:100%}}.toolbar select{{flex:1 1 130px}}
footer{{padding-bottom:calc(112px + env(safe-area-inset-bottom))}}
#mobileCartBar{{display:flex;position:fixed;bottom:0;left:0;right:0;width:100%;background:var(--bg);border-top:2px solid var(--gold);padding:11px 14px calc(11px + env(safe-area-inset-bottom));z-index:50;align-items:center;gap:10px;color:var(--cream)}}
#mobileCartBar span{{white-space:nowrap;font-weight:700}}
#mobileCartBar .btn{{flex:1;min-width:0;padding-inline:10px}}#wishFab{{bottom:calc(92px + env(safe-area-inset-bottom));inset-inline-end:14px}}#toast{{bottom:160px}}}}

.stars{{color:var(--gold-dark);font-size:15px;line-height:1.4}}.stars b{{color:var(--ink)}}
.review{{border-bottom:1px solid var(--sand-300);padding:12px 0}}.review:last-child{{border-bottom:0}}
.verified-badge{{background:var(--success-bg);color:var(--success);border-radius:999px;padding:2px 10px;font-size:13px;font-weight:800}}
.policy-body{{line-height:1.95;max-width:760px}}.policy-body p{{margin:0 0 14px}}
.addr-card{{border:1px solid var(--line);border-radius:14px;padding:14px;margin:10px 0;background:var(--sand-50)}}
.print-only{{display:none}}
@media print{{header,footer,#mobileCartBar,#toast,#wishFab,#mobileDrawer,#drawerBackdrop,.no-print{{display:none!important}}body{{background:#fff}}main{{padding:0}}.box{{box-shadow:none;border:0}}}}
.feather-deco{{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}}
.hero{{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,.65fr);gap:var(--sp-6);align-items:center;animation:hero-in var(--dur-slow) var(--ease) both}}
.hero>*{{position:relative;z-index:1}}.hero>.feather-deco,footer>.feather-deco,.empty-state>.feather-deco,.noimg>.feather-deco{{position:absolute;z-index:0}}
@keyframes hero-in{{from{{opacity:0;transform:translateY(14px)}}to{{opacity:1;transform:none}}}}
.hero-eyebrow{{display:inline-flex;align-items:center;gap:var(--sp-2);color:var(--gold-300);font-weight:800;font-size:14px;border:1px solid rgba(212,175,55,.5);border-radius:var(--r-pill);padding:5px 14px;margin-bottom:var(--sp-4);background:rgba(255,255,255,.06)}}
.hero-actions{{display:flex;gap:var(--sp-3);flex-wrap:wrap}}
.hero-visual{{border:1px solid rgba(212,175,55,.45);border-radius:var(--r-xl);background:linear-gradient(150deg,rgba(255,255,255,.09),rgba(255,255,255,.02));padding:var(--sp-8) var(--sp-5);text-align:center;overflow:hidden;position:relative}}
.hero-visual .big-name{{font-size:clamp(38px,6vw,58px);font-weight:900;line-height:1.15;color:var(--navy-900)}}
.hero-visual .big-name .gold{{color:var(--gold)}}
.hero-visual .tagline{{color:var(--navy-100);font-weight:700;margin-top:var(--sp-2)}}
.hero .perk{{display:inline-flex;align-items:center;gap:var(--sp-2)}}
.perks-row{{display:flex;gap:var(--sp-3) var(--sp-6);flex-wrap:wrap;font-weight:700}}
.perk-inline{{display:inline-flex;align-items:center;gap:var(--sp-2)}}.perk-inline .ic{{color:var(--gold-dark)}}
.card img,.noimg{{width:100%;height:auto;aspect-ratio:4/3}}
.noimg{{position:relative;overflow:hidden;background:linear-gradient(145deg,var(--navy-800),var(--navy-700));display:flex;align-items:center;justify-content:center}}
.noimg-initial{{position:relative;z-index:1;font-size:76px;font-weight:900;color:var(--gold);line-height:1;text-shadow:0 6px 22px rgba(0,0,0,.35)}}
.noimg-lg{{border-radius:var(--r-lg)}}.gallery .noimg{{aspect-ratio:16/10}}
.card-cat{{color:var(--gold-dark);font-size:13.5px;font-weight:800}}
.card .price{{font-variant-numeric:tabular-nums}}
.wish-btn.active{{background:var(--danger-bg)}}
.empty-state{{text-align:center;padding:var(--sp-10) var(--sp-5);position:relative;overflow:hidden}}
.empty-ic{{width:84px;height:84px;margin:0 auto var(--sp-4);border-radius:50%;display:flex;align-items:center;justify-content:center;background:var(--sand-100);border:1px solid var(--line);color:var(--gold-dark)}}
.empty-state h3{{margin:0 0 var(--sp-2)}}.empty-state p{{max-width:440px;margin:0 auto var(--sp-5)}}
footer{{position:relative;overflow:hidden}}footer .footer-in,footer .footer-bottom{{position:relative;z-index:1}}
.footer-perks{{list-style:none;margin:0;padding:0;display:grid;gap:var(--sp-1)}}
.footer-perks li{{display:flex;align-items:center;gap:var(--sp-2);min-height:36px}}
.footer-perks .ic{{color:var(--gold)}}
.stat{{position:relative;overflow:hidden;background-image:radial-gradient(420px 160px at 90% -20%,rgba(212,175,55,.22),transparent 60%),linear-gradient(140deg,var(--bg),var(--bg2))}}.stat>*{{position:relative;z-index:1}}
.btn.is-added{{animation:btn-pop var(--dur-base) var(--ease)}}
@keyframes btn-pop{{0%{{transform:scale(.96)}}55%{{transform:scale(1.03)}}100%{{transform:scale(1)}}}}
#cartCount.pulse{{display:inline-block;animation:btn-pop var(--dur-base) var(--ease)}}
@media(max-width:820px){{.hero{{grid-template-columns:1fr}}.hero-visual{{padding:var(--sp-6) var(--sp-4)}}}}
@media(max-width:700px){{.card img,.noimg{{height:auto}}.noimg-initial{{font-size:58px}}}}
.order-list{{display:grid;gap:12px;margin-top:12px}}
.order-card{{display:block;min-height:44px;background:#fff;border:1px solid var(--line);border-radius:16px;padding:16px 18px;color:var(--ink);text-decoration:none;box-shadow:var(--shadow-sm);transition:border-color .16s,box-shadow .16s,transform .16s}}
.order-card:hover{{border-color:var(--gold-dark);box-shadow:var(--shadow-md);transform:translateY(-2px);color:var(--ink)}}
.order-card:active{{transform:scale(.995)}}
.order-card-top{{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}}
.order-card-no{{font-size:20px;font-weight:900}}
.order-card-meta{{display:flex;gap:8px 22px;flex-wrap:wrap;margin-top:8px;color:var(--muted);font-weight:600}}
.order-card-items{{display:block;margin-top:6px;font-weight:700;overflow-wrap:break-word}}
.order-card .order-card-go{{margin-top:10px;color:var(--gold-dark);font-weight:900;display:inline-flex;align-items:center;gap:6px;min-height:44px}}
.status-pill{{display:inline-flex;align-items:center;min-height:32px;padding:3px 13px;border-radius:999px;font-size:13.5px;font-weight:900;background:var(--sand-100);color:var(--ink);border:1px solid var(--sand-300)}}
.status-pill.st-new{{background:var(--warn-bg);color:var(--warn);border-color:#fde68a}}
.status-pill.st-confirmed,.status-pill.st-preparing{{background:var(--navy-50);color:var(--navy-700);border-color:var(--navy-100)}}
.status-pill.st-shipped{{background:#e0f2fe;color:#075985;border-color:#bae6fd}}
.status-pill.st-delivered{{background:var(--success-bg);color:var(--success);border-color:#bbf7d0}}
.status-pill.st-cancelled{{background:var(--danger-bg);color:var(--danger);border-color:var(--danger-line)}}

/* شعار S الجناح + تحسين تصميم 2026-12-27 */
.brand-logo{{flex:none;border-radius:22%;box-shadow:0 4px 14px rgba(0,0,0,.35);vertical-align:middle}}
header .brand{{gap:10px}}header .brand:hover{{color:#fff}}
.drawer-brand{{display:inline-flex;align-items:center;gap:10px}}
.footer-brand{{display:flex;align-items:center;gap:11px;font-size:21px}}
.hero{{background:radial-gradient(900px 420px at 85% -10%,var(--navy-600) 0,var(--bg) 58%),linear-gradient(150deg,var(--bg2),var(--bg));border-color:rgba(212,175,55,.4);box-shadow:var(--shadow-lg)}}
.hero-visual{{background:radial-gradient(420px 260px at 50% 0,rgba(212,175,55,.18),transparent 65%),linear-gradient(150deg,rgba(255,255,255,.10),rgba(255,255,255,.02))}}
.hero-logo{{position:relative;z-index:1;margin-bottom:var(--sp-4)}}
.hero-logo-img{{border-radius:26px;box-shadow:0 22px 44px rgba(0,0,0,.45),0 0 0 1px rgba(212,175,55,.35)}}
.section-title{{display:flex;align-items:center;gap:14px;margin:30px 0 6px}}
.section-title:after{{content:"";flex:1;height:2px;border-radius:2px;background:linear-gradient(90deg,var(--gold),transparent)}}
[dir=rtl] .section-title:after{{background:linear-gradient(-90deg,var(--gold),transparent)}}
main>h2:not(.section-title){{display:flex;align-items:center;gap:14px}}
main>h2:not(.section-title):after{{content:"";flex:1;height:2px;border-radius:2px;background:linear-gradient(90deg,rgba(212,175,55,.75),transparent)}}
[dir=rtl] main>h2:not(.section-title):after{{background:linear-gradient(-90deg,rgba(212,175,55,.75),transparent)}}
.card{{border-radius:20px;box-shadow:var(--shadow-sm);border-color:var(--sand-200)}}
@media(hover:hover) and (pointer:fine){{.card:hover{{border-color:rgba(212,175,55,.65);box-shadow:0 18px 36px rgba(11,16,32,.18)}}}}
.card .p{{padding:17px;gap:8px}}
.card .price{{display:inline-flex;align-self:flex-start;background:var(--sand-100);border:1px solid var(--sand-300);border-radius:999px;padding:3px 15px;font-size:20px}}
.card .stars{{min-height:22px}}
.box{{border-radius:18px;box-shadow:var(--shadow-sm)}}
.brand-mark-lg{{position:relative;display:flex;justify-content:center;margin-bottom:var(--sp-4)}}
.invoice-head{{display:flex;align-items:center;gap:16px;margin:8px 0 4px}}
.invoice-head h1{{margin:0}}.invoice-store{{color:var(--gold-dark);font-weight:900;font-size:19px}}
@media print{{.invoice-head .brand-logo{{box-shadow:none;-webkit-print-color-adjust:exact;print-color-adjust:exact}}}}
@media(max-width:700px){{header .brand{{gap:8px}}header .brand .brand-logo{{width:34px;height:34px}}.hero-logo-img{{width:104px;height:104px}}}}
/* هوية الخريصي: وردي ناعم فاتح + rose-gold */
body{{background:#fff7f8}}
header{{background:rgba(255,250,251,.96);color:var(--ink);border-bottom:1px solid var(--line);box-shadow:0 2px 14px rgba(201,79,109,.10)}}
header a{{color:var(--ink)}}header a:hover{{color:var(--gold2)}}
header .brand{{color:var(--gold2);font-size:22px}}
header a.register-btn{{background:linear-gradient(135deg,var(--gold),var(--gold2));color:#fff}}
header a.lang-btn{{border-color:var(--gold);color:var(--gold-dark)}}
header .logout-btn{{color:var(--ink)}}header .logout-form{{border-inline-start-color:var(--line)}}
#menuBtn span{{background:var(--ink)}}
footer{{background:#fff1f3;color:var(--ink);border-top:1px solid var(--line);position:relative;overflow:hidden}}
footer h4{{color:var(--gold-dark)}}footer a{{color:var(--ink)}}footer a:hover{{color:var(--gold2)}}
.footer-bottom{{border-top-color:var(--line)}}
.footer-perks .ic{{color:var(--gold2)}}
.hero{{background:linear-gradient(135deg,#ffeef2,#fff7f8 60%,#fdf3e7);color:var(--ink);border:1px solid var(--line);box-shadow:var(--shadow-md)}}
.hero p{{color:var(--muted)}}.hero h1 .gold{{color:var(--gold2)}}
.hero-eyebrow{{color:var(--gold-dark);border-color:var(--sand-400);background:rgba(255,255,255,.65)}}
.hero .perk{{background:rgba(255,255,255,.75);border-color:var(--sand-300);color:var(--ink)}}
.hero-visual{{background:rgba(255,255,255,.55);border-color:var(--sand-300)}}
.hero-visual .tagline{{color:var(--muted)}}
.hero-visual{{padding:0;min-width:0}}
.hero-photo{{display:block;width:100%;height:100%;min-height:360px;aspect-ratio:5/4;object-fit:cover}}
.hero-logo-badge{{position:absolute;bottom:14px;inset-inline-start:14px;z-index:2;display:flex;align-items:center;gap:10px;background:rgba(255,247,248,.88);border:1px solid rgba(255,255,255,.9);border-radius:18px;padding:8px 14px 8px 10px;box-shadow:0 10px 28px rgba(122,48,73,.22);backdrop-filter:blur(6px)}}
.hero-logo-badge .hero-logo-img{{width:52px;height:52px;border-radius:14px;box-shadow:none}}
.hero-logo-badge b{{font-size:20px;line-height:1.2;color:var(--ink)}}
.hero-logo-badge small{{display:block;color:var(--muted);font-weight:700;font-size:12.5px}}
@media(max-width:820px){{.hero-photo{{min-height:240px;aspect-ratio:16/10}}}}
.btn{{background:linear-gradient(135deg,var(--gold),var(--gold2));color:#fff;box-shadow:0 3px 12px rgba(201,79,109,.30)}}
.btn2{{background:#fff;color:var(--gold-dark);border-color:var(--sand-400)}}
.btn2:hover{{background:var(--gold2);color:#fff;border-color:var(--gold2)}}
.chip:hover,.chip.on{{background:var(--gold2);color:#fff;border-color:var(--gold2)}}
.card{{border-color:#f6dde2;border-radius:20px}}
.card img{{height:230px}}
.card .price{{background:#fff1f3;border-color:#f3d7dd;color:var(--gold-dark);white-space:nowrap}}
.card-cat{{color:var(--gold2)}}
.noimg{{background:linear-gradient(145deg,#ffe3ea,#fff1f3)}}
.noimg-initial{{color:var(--gold2);text-shadow:none}}
.stat{{background:linear-gradient(140deg,#7a3049,#5b2333)}}
#toast{{background:var(--navy-900);color:#fff;border-color:var(--gold)}}
#wishFab{{background:#fff;border-color:var(--gold);color:var(--gold2)}}
#mobileDrawer{{background:linear-gradient(160deg,#fff7f8,#ffeef2);color:var(--ink);border-inline-end-color:var(--gold)}}
#mobileDrawer nav a{{color:var(--ink);border-bottom-color:#f3d7dd}}
#mobileDrawer nav a:hover,#mobileDrawer nav a:active{{color:var(--gold2);background:rgba(226,96,127,.08)}}
#mobileDrawer nav a .ic{{color:var(--gold2)}}
#drawerClose{{border-color:var(--sand-400);color:var(--ink)}}
.drawer-logout button{{border-color:var(--sand-400);color:var(--ink)}}
#mobileCartBar{{background:#fff;border-top-color:var(--gold);color:var(--ink)}}
.sample-banner{{background:var(--navy-900);color:#fff;text-align:center;padding:8px 14px;font-weight:700;font-size:14px}}
.sample-badge{{position:absolute;top:12px;inset-inline-end:56px;background:var(--navy-900);color:#fff;padding:4px 11px;border-radius:999px;font-size:12.5px;font-weight:800;z-index:2}}
.sample-tag{{display:inline-block;background:var(--navy-900);color:#fff;padding:3px 12px;border-radius:999px;font-size:13px;font-weight:800}}
.cat-tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(150px,100%),1fr));gap:14px;margin:8px 0 26px}}
.cat-tile{{background:#fff;border:1px solid #f6dde2;border-radius:18px;overflow:hidden;text-decoration:none;color:var(--ink);box-shadow:var(--shadow-sm);min-width:0}}
.cat-tile img{{width:100%;height:120px;object-fit:cover;display:block}}
.cat-tile .ct-p{{display:block;box-sizing:border-box;min-width:0;padding:12px 14px}}
.cat-tile b{{display:block;font-size:17px;line-height:1.5;overflow-wrap:break-word}}
.cat-tile small{{display:block;color:var(--muted);font-size:13.5px;line-height:1.6;overflow-wrap:break-word}}
@media(max-width:700px){{.cat-tiles{{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}}
.cat-tile .ct-p{{padding:10px 12px}}.cat-tile img{{height:104px}}}}
.swatches{{display:flex;gap:10px;flex-wrap:wrap;margin:10px 0}}
.swatch{{width:48px;height:48px;border-radius:50%;border:2px solid #fff;box-shadow:0 0 0 1px var(--sand-400);cursor:pointer;padding:0;position:relative}}
.swatch[aria-pressed=true]{{box-shadow:0 0 0 3px var(--gold2)}}
.swatch:disabled{{opacity:.35;cursor:not-allowed}}
.swatch:disabled:after{{content:"";position:absolute;inset:50% -4px auto;height:2px;background:#888;transform:rotate(-35deg)}}
.size-btn{{min-height:48px;padding:10px 18px;border-radius:999px;border:1.5px solid var(--sand-400);background:#fff;font:inherit;font-weight:800;cursor:pointer;color:var(--ink)}}
.size-btn[aria-pressed=true]{{background:var(--gold2);color:#fff;border-color:var(--gold2)}}
.size-btn:disabled{{opacity:.4;cursor:not-allowed;text-decoration:line-through}}
.mini-swatches{{display:flex;gap:5px;margin:2px 0}}
.mini-swatches span{{width:18px;height:18px;border-radius:50%;border:1.5px solid #fff;box-shadow:0 0 0 1px var(--sand-400);display:inline-block}}
.quiz-box{{background:linear-gradient(135deg,#ffeef2,#fff7f8);border:1px solid var(--line);border-radius:22px;padding:26px;margin:26px 0}}
.bundle-banner{{background:linear-gradient(135deg,#5b2333,#7a3049);color:#fff;border-radius:22px;padding:28px;margin:26px 0;display:flex;gap:18px;align-items:center;justify-content:space-between;flex-wrap:wrap}}
.bundle-banner p{{color:#f6d9df;margin:4px 0 0}}
.lightbox{{border:0;border-radius:18px;padding:0;max-width:min(94vw,900px);background:#fff}}
.lightbox::backdrop{{background:rgba(67,24,38,.75)}}
.lightbox img{{width:100%;max-height:82vh;object-fit:contain;display:block}}
.lightbox .lb-bar{{display:flex;justify-content:space-between;align-items:center;padding:10px 14px}}
.gallery-main-btn{{display:block;width:100%;padding:0;border:0;background:none;cursor:zoom-in;border-radius:18px;overflow:hidden}}
.detail-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px;margin:16px 0}}
.trust-strip{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(200px,100%),1fr));gap:12px;margin:0 0 24px}}
.trust-strip .trust-item{{background:#fff;border:1px solid #f6dde2;border-radius:16px;padding:14px 16px;display:flex;gap:10px;align-items:flex-start;box-shadow:var(--shadow-sm)}}
.trust-strip .trust-item .ic{{color:var(--gold2);margin-top:3px}}
.trust-strip b{{display:block;line-height:1.5}}.trust-strip small{{color:var(--muted);line-height:1.6;display:block}}
.card-brand{{color:var(--muted);font-weight:800;font-size:13.5px}}
.card-tags{{display:flex;gap:6px;flex-wrap:wrap}}
.card-tags span{{background:#fff1f3;border:1px solid #f3d7dd;color:var(--gold-dark);border-radius:999px;padding:2px 10px;font-size:12.5px;font-weight:800}}
.variant-count{{color:var(--muted);font-size:13px;font-weight:800}}
.ship-progress{{background:#fff1f3;border:1px solid #f3d7dd;border-radius:14px;padding:12px 14px;margin:0 0 14px}}
.ship-progress .bar{{height:10px;background:#f6d9df;border-radius:999px;overflow:hidden;margin-top:8px}}
.ship-progress .bar i{{display:block;height:100%;background:linear-gradient(90deg,var(--gold),var(--gold2));border-radius:999px;transition:width .3s var(--ease)}}
.search-wrap{{position:relative;flex:1 1 220px;min-width:0}}
.search-wrap input{{width:100%}}
.suggest-box{{position:absolute;top:calc(100% + 6px);inset-inline:0;background:#fff;border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow-md);z-index:30;overflow:hidden}}
.suggest-box a{{display:flex;gap:10px;align-items:center;padding:9px 12px;color:var(--ink);text-decoration:none;min-height:48px}}
.suggest-box a:hover,.suggest-box a:focus{{background:#fff1f3}}
.suggest-box img{{width:40px;height:40px;object-fit:cover;border-radius:9px;flex:none}}
.suggest-box small{{color:var(--muted);display:block;line-height:1.4}}
.suggest-terms{{display:flex;gap:6px;flex-wrap:wrap;padding:9px 12px;border-top:1px solid var(--line)}}
.suggest-terms a{{min-height:36px;padding:4px 12px;border:1px solid #f3d7dd;border-radius:999px;font-weight:800;font-size:13px}}
.faq-acc details{{background:#fff;border:1px solid #f6dde2;border-radius:14px;padding:4px 16px;margin:10px 0}}
.faq-acc summary{{cursor:pointer;font-weight:900;min-height:48px;display:flex;align-items:center}}
.faq-acc p{{margin:0 0 14px;line-height:1.9}}
.ing-chips{{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}}
.ing-chips a{{border:1px solid #f3d7dd;background:#fff1f3;border-radius:999px;padding:6px 14px;font-weight:800;text-decoration:none;min-height:40px;display:inline-flex;align-items:center}}
#stickyAdd{{display:none}}
@media(max-width:700px){{#stickyAdd{{display:flex;position:fixed;bottom:0;left:0;right:0;z-index:60;background:rgba(255,250,251,.97);border-top:2px solid var(--gold);padding:10px 14px calc(10px + env(safe-area-inset-bottom));gap:12px;align-items:center;transform:translateY(115%);transition:transform .25s var(--ease)}}
#stickyAdd.show{{transform:none}}
#stickyAdd .sticky-info{{min-width:0;flex:1}}
#stickyAdd .sticky-info b{{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;line-height:1.4}}
#stickyAdd .sticky-info small{{color:var(--muted);font-weight:800}}
#stickyAdd .btn{{flex:none;min-height:50px}}}}
@media(prefers-reduced-motion:reduce){{#stickyAdd,.ship-progress .bar i{{transition:none}}}}
@media(max-width:700px){{.card img{{height:190px}}.hero{{padding:26px 18px}}
html{{scroll-padding-bottom:calc(96px + env(safe-area-inset-bottom))}}
body{{padding-bottom:calc(96px + env(safe-area-inset-bottom))}}}}

</style></head><body>
<a class="skip-link" href="#main">{t(lang,'skip_to_content')}</a>
<header>{menu_btn_html}<a class="brand" href="/">{logo_svg(40)} {esc(store)}</a><nav><a href="/">{icon("home",19)}{t(lang,'home')}</a><a href="/track">{icon("track",19)}{t(lang,'track')}</a>
<a href="/quiz">{icon("star",19)}روتين بشرتك</a>{account_html}{reviews_html}
<a href="/cart">{icon("cart",19)}{t(lang,'cart')} (<span id="cartCount" class="cart-count-num">0</span>)</a>
<a class="lang-btn" href="/lang/{other}?next={quote(next_path)}">{'English' if lang=='ar' else 'العربية'}</a></nav>{logout_html}{mobile_tools_html}</header>{drawer_html}
<script>
const CART_KEY='alkhuraisi_cart_v1', WISH_KEY='alkhuraisi_wishlist_v1';
const HEART_OFF='<svg class="ic" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M12 20.5C7 16.5 3.5 13.3 3.5 9.6 3.5 6.8 5.6 4.8 8.1 4.8c1.6 0 3.1.9 3.9 2.2.8-1.3 2.3-2.2 3.9-2.2 2.5 0 4.6 2 4.6 4.8 0 3.7-3.5 6.9-8.5 10.9Z"/></svg>', HEART_ON='<svg class="ic" width="22" height="22" viewBox="0 0 24 24" fill="currentColor" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M12 20.5C7 16.5 3.5 13.3 3.5 9.6 3.5 6.8 5.6 4.8 8.1 4.8c1.6 0 3.1.9 3.9 2.2.8-1.3 2.3-2.2 3.9-2.2 2.5 0 4.6 2 4.6 4.8 0 3.7-3.5 6.9-8.5 10.9Z"/></svg>';
function escHtml(x){{return String(x??'').replace(/[&<>"']/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]))}}
function toast(msg){{let t=document.getElementById('toast');if(!t)return;t.textContent=msg;t.classList.add('show');
  clearTimeout(t._h);t._h=setTimeout(()=>t.classList.remove('show'),2600)}}
function getCart(){{try{{let c=JSON.parse(localStorage.getItem(CART_KEY));return Array.isArray(c)?c.filter(i=>i&&i.id&&i.qty>0):[]}}catch(e){{return[]}}}}
function setCart(c){{localStorage.setItem(CART_KEY,JSON.stringify(c));updateCount()}}
function updateCount(){{let n=getCart().reduce((s,i)=>s+(+i.qty||0),0);
  document.querySelectorAll('.cart-count-num').forEach(el=>el.textContent=n);
  let bar=document.getElementById('mobileCartBar');
  if(bar){{bar.style.display=n?'flex':'none';
    document.getElementById('mobileCartTxt').textContent='{t(lang,'cart')}: '+n+' {t(lang,'cart_items')}';}}}}
function addToCart(id,name,price,stock,qty,btn,variant_id){{qty=Math.max(1,+qty||1);let c=getCart();
  let f=c.find(i=>i.id===id&&(i.variant_id||0)===(variant_id||0));
  let want=(f?f.qty:0)+qty;
  if(stock!==undefined&&stock!==null&&want>stock){{toast('{t(lang,'toast_max_qty')}');want=stock;if(want<1)return}}
  if(f){{f.qty=want;f.name=name;f.price=price;if(stock!==undefined)f.stock=stock}}
  else c.push({{id,name,price,stock,qty:want,variant_id:variant_id||0}});
  setCart(c);try{{fetch('/api/analytics/event',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{kind:'add_to_cart',product_id:id}}),keepalive:true}})}}catch(e){{}}toast('{t(lang,'toast_added')}');let cc=document.getElementById('cartCount');if(cc){{cc.classList.remove('pulse');void cc.offsetWidth;cc.classList.add('pulse')}}if(btn&&!btn.disabled){{let old=btn.textContent;btn.style.minWidth=btn.offsetWidth+'px';btn.classList.add('is-added');btn.textContent='{t(lang,'toast_added')}';clearTimeout(btn._h);btn._h=setTimeout(()=>{{btn.classList.remove('is-added');btn.textContent=old;btn.style.minWidth=''}},1300)}}}}
async function refreshCart(){{let c=getCart();if(!c.length)return c;
  try{{let r=await fetch('/api/cart/check',{{method:'POST',headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{items:c.map(i=>({{product_id:i.id,variant_id:i.variant_id||0,qty:i.qty}}))}})}});
    if(!r.ok)return c;let j=await r.json();setCart(j.items);return j.items}}catch(e){{return c}}}}
function getWish(){{try{{let w=JSON.parse(localStorage.getItem(WISH_KEY));return Array.isArray(w)?w:[]}}catch(e){{return[]}}}}
function setWish(w){{localStorage.setItem(WISH_KEY,JSON.stringify(w));paintWish()}}
function paintWish(){{let ids=new Set(getWish().map(i=>i.id));
  document.querySelectorAll('[data-wish]').forEach(b=>{{let on=ids.has(+b.dataset.wish);
    b.classList.toggle('active',on);b.setAttribute('aria-pressed',on);b.innerHTML=on?HEART_ON:HEART_OFF}});
  let fab=document.getElementById('wishFab');
  if(fab){{let n=ids.size;fab.classList.toggle('has-items',n>0);
    let c=fab.querySelector('.wish-count');if(c)c.textContent=n;
    fab.setAttribute('aria-label',fab.dataset.label+(n?' ('+n+')':''))}}}}
function toggleWish(id,name,price,stock){{let w=getWish();let i=w.findIndex(x=>x.id===id);
  if(i>=0){{w.splice(i,1);toast('{t(lang,'toast_wish_remove')}')}}else{{w.push({{id,name,price,stock}});toast('{t(lang,'toast_wish_add')}')}}
  setWish(w)}}
document.addEventListener('click',e=>{{let b=e.target.closest('.pw-toggle');if(!b)return;let i=b.parentElement.querySelector('input');let show=i.type==='password';i.type=show?'text':'password';b.setAttribute('aria-pressed',show);b.setAttribute('aria-label',show?b.dataset.hide:b.dataset.show);b.innerHTML=show?'{EYE_OFF_SVG}':'{EYE_SVG}';i.focus()}});
document.addEventListener('submit',e=>{{let f=e.target;if(e.defaultPrevented||f.method.toLowerCase()!=='post')return;if(f.dataset.submitted){{e.preventDefault();return}}f.dataset.submitted='1';f.setAttribute('aria-busy','true');f.querySelectorAll('button:not([type=button]),input[type=submit]').forEach(b=>{{b.classList.add('is-loading');b.setAttribute('aria-disabled','true');setTimeout(()=>{{b.disabled=true}},0)}})}});
window.addEventListener('pageshow',()=>{{document.querySelectorAll('form[data-submitted]').forEach(f=>{{delete f.dataset.submitted;f.removeAttribute('aria-busy');f.querySelectorAll('.is-loading').forEach(b=>{{b.classList.remove('is-loading');b.disabled=false;b.removeAttribute('aria-disabled')}})}})}});
const RECENT_KEY='alkhuraisi_recent_v1';
function markViewed(id){{try{{let r=JSON.parse(localStorage.getItem(RECENT_KEY)||'[]');if(!Array.isArray(r))r=[];r=r.filter(x=>x!==id);r.unshift(id);localStorage.setItem(RECENT_KEY,JSON.stringify(r.slice(0,12)))}}catch(e){{}}}}
function addRecentBtn(b){{addToCart(+b.dataset.id,b.dataset.n,+b.dataset.price,+b.dataset.stock,1,b,+b.dataset.vid)}}
async function renderRecent(){{let box=document.getElementById('recentBox');if(!box)return;let ids=[];try{{ids=JSON.parse(localStorage.getItem(RECENT_KEY)||'[]')}}catch(e){{}}if(!Array.isArray(ids)||!ids.length)return;
  try{{let r=await fetch('/api/products/brief?ids='+ids.slice(0,8).join(','));if(!r.ok)return;let j=await r.json();
  if(!j.items||!j.items.length)return;let en=document.documentElement.lang==='en';let cur=en?'EGP':'ج.م';
  box.innerHTML='<h2>'+box.dataset.title+'</h2><div class="grid recent-grid">'+j.items.map(i=>{{
    let suffix=i.is_sample?(en?' sample':' تجريبي'):'';
    let badge=i.is_sample?'<span class="sample-badge">'+(en?'Sample preview':'تجريبي للمعاينة')+'</span>':'';
    let action;
    if(i.variant_count>1)action='<a class="btn btn-block" href="/product/'+i.id+'">'+(en?'Choose shade':'اختاري الدرجة')+'</a>';
    else if(i.variant_stock>0){{let nm=i.name+(i.variant_label?' — '+i.variant_label:'');
      action='<button class="btn btn-block" onclick="addRecentBtn(this)" data-id="'+i.id+'" data-n="'+escHtml(nm)+'" data-price="'+i.variant_price_cents+'" data-stock="'+i.variant_stock+'" data-vid="'+i.variant_id+'">'+(en?'Add to cart':'أضف للسلة')+'</button>'}}
    else action='<button class="btn btn-block" disabled>'+(en?'Out of stock':'نفدت الكمية')+'</button>';
    return '<div class="card"><div class="card-img">'+(i.image?'<img src="/static/uploads/'+escHtml(i.image)+'" alt="'+escHtml(i.name)+'" loading="lazy">':'<div class="noimg"><span class="noimg-initial">'+escHtml((i.name||'خ').slice(0,1))+'</span></div>')+badge+'</div><div class="p">'+(i.category?'<div class="card-cat">'+escHtml(i.category)+'</div>':'')+'<h3><a href="/product/'+i.id+'">'+escHtml(i.name)+'</a></h3>'+(i.rating_count?'<div class="stars"><span aria-hidden="true">'+'★'.repeat(Math.round(i.rating_avg))+'☆'.repeat(5-Math.round(i.rating_avg))+'</span> <b>'+i.rating_avg.toFixed(1)+'</b> <span class="muted">('+i.rating_count+')</span></div>':'')+'<div class="price">'+(i.price_cents/100).toLocaleString()+' '+cur+suffix+'</div>'+action+'</div></div>'}}).join('')+'</div>'}}catch(e){{}}}}


(function(){{let btn=document.getElementById('menuBtn'),drawer=document.getElementById('mobileDrawer'),back=document.getElementById('drawerBackdrop'),closeBtn=document.getElementById('drawerClose');
if(!btn||!drawer||!back)return;let lastFocus=null,hideTimer=null;
let bgEls=()=>[document.querySelector('header'),document.getElementById('main'),document.querySelector('footer'),document.getElementById('wishFab'),document.getElementById('mobileCartBar')].filter(Boolean);
function setInert(on){{bgEls().forEach(el=>{{if('inert' in el)el.inert=on}})}}
function openDrawer(){{lastFocus=document.activeElement;clearTimeout(hideTimer);drawer.hidden=false;back.hidden=false;
  requestAnimationFrame(()=>{{drawer.classList.add('open');back.classList.add('open')}});
  btn.setAttribute('aria-expanded','true');document.body.classList.add('drawer-open');setInert(true);
  if(closeBtn)closeBtn.focus()}}
function closeDrawer(){{if(drawer.hidden)return;drawer.classList.remove('open');back.classList.remove('open');
  btn.setAttribute('aria-expanded','false');document.body.classList.remove('drawer-open');setInert(false);
  let reduced=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  hideTimer=setTimeout(()=>{{drawer.hidden=true;back.hidden=true}},reduced?0:260);
  if(lastFocus&&lastFocus.focus)lastFocus.focus()}}
btn.addEventListener('click',()=>drawer.classList.contains('open')?closeDrawer():openDrawer());
if(closeBtn)closeBtn.addEventListener('click',closeDrawer);
back.addEventListener('click',closeDrawer);
drawer.querySelectorAll('a').forEach(a=>a.addEventListener('click',closeDrawer));
document.addEventListener('keydown',e=>{{if(drawer.hidden||!drawer.classList.contains('open'))return;
  if(e.key==='Escape'){{closeDrawer();return}}
  if(e.key!=='Tab')return;
  let f=drawer.querySelectorAll('a[href],button:not([disabled])');if(!f.length)return;
  let first=f[0],last=f[f.length-1];
  if(e.shiftKey&&document.activeElement===first){{e.preventDefault();last.focus()}}
  else if(!e.shiftKey&&document.activeElement===last){{e.preventDefault();first.focus()}}}});
window.addEventListener('resize',()=>{{if(window.innerWidth>700)closeDrawer()}});
}})();
updateCount();
document.addEventListener('DOMContentLoaded',()=>{{updateCount();paintWish()}});
</script><div class="sample-banner">{'Trial version — products shown are for preview only and not for sale yet' if lang=='en' else 'نسخة تجريبية — المنتجات المعروضة للمعاينة فقط وليست للبيع بعد'}</div><main id="main">{body}</main>
<footer>{feather_deco()}<div class="footer-in">
<div><h4 class="footer-brand">{logo_svg(42)} {esc(store)}</h4><p>{t(lang,'footer_about')}</p></div>
<div><h4>{t(lang,'quick_links')}</h4><a href="/">{icon("home",18)}{t(lang,'products')}</a><a href="/wishlist">{icon("heart",18)}{t(lang,'wishlist')}</a><a href="/cart">{icon("cart",18)}{t(lang,'cart')}</a><a href="/track">{icon("track",18)}{t(lang,'track')}</a><a href="/reviews">{icon("star",18)}{t(lang,'reviews')}</a><a href="/account">{icon("user",18)}{t(lang,'account')}</a></div>
<div><h4>{t(lang,'pay_delivery')}</h4><ul class="footer-perks">
<li>{icon("cash",19)}{t(lang,'cod_available')}</li>
<li>{icon("truck",19)}{t(lang,'delivery_all')}</li>
<li>{icon("user",19)}{t(lang,'account_saved')}</li></ul></div>
<div><h4>{t(lang,'pages_about')}</h4>{''.join(f'<a href="/pages/{slug}">{t(lang,"pages_"+slug)}</a>' for slug in TRUST_PAGES)}</div>
<div><h4>{t(lang,'contact')}</h4>{wa_html or '<p>'+t(lang,'contact_fallback')+'</p>'}</div>
</div><div class="footer-bottom">© {esc(store)} — {t(lang,'rights')}
<button id="installBtn" class="btn btn-sm" style="display:none;margin-inline-start:10px">{t(lang,'install_app')}</button></div></footer>
{wish_fab_html}
<div id="mobileCartBar"><span id="mobileCartTxt"></span><a class="btn" href="/cart">{t(lang,'see_cart_order')}</a></div>
<div id="toast" role="status" aria-live="polite"></div>
<script>
if('serviceWorker' in navigator){{window.addEventListener('load',()=>navigator.serviceWorker.register('/sw.js').catch(()=>{{}}))}}
let _installPrompt=null;
window.addEventListener('beforeinstallprompt',e=>{{e.preventDefault();_installPrompt=e;let b=document.getElementById('installBtn');if(b)b.style.display='inline-flex'}});
document.addEventListener('click',async e=>{{if(e.target.id!=='installBtn'||!_installPrompt)return;_installPrompt.prompt();await _installPrompt.userChoice;_installPrompt=null;e.target.style.display='none'}});
</script>
</body></html>""")


def page(request, title, body, store, user=None, **kw):
    token = request.cookies.get("csrf_token", "") or secrets.token_hex(16)
    resp = layout(title, body, store, user=user, lang=lang_of(request),
                  next_path=str(request.url.path), csrf=token, **kw)
    if not request.cookies.get("csrf_token"):
        resp.set_cookie("csrf_token", token, httponly=True, samesite="lax",
                        secure=os.environ.get("COOKIE_SECURE", "") == "1", max_age=60*60*12)
    return resp

@app.get("/lang/{code}")
def set_lang(request: Request, code: str, next: str = "/"):
    lang = code if code in ("ar", "en") else "ar"
    resp = RedirectResponse(safe_next(next), status_code=303)
    resp.set_cookie("lang", lang, httponly=False, samesite="lax",
                    secure=os.environ.get("COOKIE_SECURE", "") == "1", max_age=60*60*24*365)
    user = current_user(request)
    if user:
        with closing(db()) as c:
            c.execute("UPDATE users SET lang=? WHERE id=?", (lang, user["id"])); c.commit()
    return resp

@app.middleware("http")
async def headers(request, call_next):
    if request.method == "POST":
        origin = request.headers.get("origin", "")
        host = request.headers.get("host", "")
        if origin and host and origin.split("://", 1)[-1].split("/")[0] != host:
            return JSONResponse({"detail": "CSRF"}, status_code=403)
        if request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse({"detail": "CSRF"}, status_code=403)
    r = await call_next(request)
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Referrer-Policy"] = "same-origin"
    r.headers["Content-Security-Policy"] = ("default-src 'self'; script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; "
        "form-action 'self'; base-uri 'self'; frame-ancestors 'none'; object-src 'none'")
    r.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"
    if os.environ.get("COOKIE_SECURE", "") == "1":
        r.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if request.url.path.startswith(("/admin", "/account", "/checkout", "/login", "/register", "/verify-email", "/forgot-password", "/reset-password")):
        r.headers["Cache-Control"] = "no-store"
    return r

@app.get("/static/fonts/{filename}")
def font_file(filename: str):
    name = Path(filename).name
    path = BASE / "static" / "fonts" / name
    if name != filename or path.suffix not in (".woff2", ".txt") or not path.is_file():
        return JSONResponse({"detail": "not found"}, status_code=404)
    media = "font/woff2" if path.suffix == ".woff2" else "text/plain; charset=utf-8"
    return FileResponse(path, media_type=media,
                        headers={"Cache-Control": "public, max-age=31536000, immutable"})

@app.get("/static/og-home.png")
def og_home():
    path = BASE / "static" / "og-home.png"
    if not path.is_file():
        return JSONResponse({"detail": "not found"}, status_code=404)
    return FileResponse(path, media_type="image/png",
                        headers={"Cache-Control": "public, max-age=604800"})

@app.get("/static/brand/{filename}")
def brand_file(filename: str):
    name = Path(filename).name
    path = BASE / "static" / "brand" / name
    if name != filename or path.suffix not in (".svg", ".png") or not path.is_file():
        return JSONResponse({"detail": "not found"}, status_code=404)
    media = "image/svg+xml" if path.suffix == ".svg" else "image/png"
    return FileResponse(path, media_type=media,
                        headers={"Cache-Control": "public, max-age=604800"})

@app.get("/static/uploads/{filename}")
def uploaded(filename: str):
    name = Path(filename).name
    path = UPLOAD_DIR / name
    if name != filename or not path.is_file():
        return JSONResponse({"detail": "not found"}, status_code=404)
    return FileResponse(path, headers={"Cache-Control": "public, max-age=604800, immutable"})

@app.get("/")
def home(request: Request, q: str = "", cat: str = "", sort: str = "new", available: str = "",
         skin: str = "", concern: str = "", brand: str = "", ingredient: str = "", hair: str = ""):
    lang = lang_of(request)
    with closing(db()) as c:
        store = setting(c, "store_name")
        cats = [r[0] for r in c.execute("SELECT DISTINCT category FROM products WHERE published=1 ORDER BY category")]
        skins = [r[0] for r in c.execute("SELECT DISTINCT skin_type FROM products WHERE published=1 AND skin_type<>'' ORDER BY skin_type")]
        concerns = [r[0] for r in c.execute("SELECT DISTINCT concern FROM products WHERE published=1 AND concern<>'' ORDER BY concern")]
        brands = [r[0] for r in c.execute("SELECT DISTINCT brand FROM products WHERE published=1 AND brand<>'' ORDER BY brand")]
        hairs = [r[0] for r in c.execute("SELECT DISTINCT hair_type FROM products WHERE published=1 AND hair_type<>'' ORDER BY hair_type")]
        ing_tags = sorted({tag for (raw,) in c.execute(
            "SELECT ingredient_tags FROM products WHERE published=1 AND ingredient_tags<>''")
            for tag in split_tags(raw)})
        sql = "SELECT * FROM products WHERE published=1"; args = []
        if cat.strip(): sql += " AND category=?"; args.append(cat.strip())
        if skin.strip(): sql += " AND (skin_type=? OR skin_type='كل الأنواع')"; args.append(skin.strip())
        if concern.strip(): sql += " AND concern=?"; args.append(concern.strip())
        if brand.strip(): sql += " AND brand=?"; args.append(brand.strip())
        if hair.strip(): sql += " AND hair_type=?"; args.append(hair.strip())
        if available == "1": sql += " AND stock>0"
        order = {"new": "id DESC", "price_asc": "price_cents ASC, id DESC",
                 "price_desc": "price_cents DESC, id DESC",
                 "available": "(stock>0) DESC, id DESC",
                 "rating": "(SELECT COALESCE(AVG(rating),0) FROM reviews WHERE product_id=products.id AND hidden=0) DESC, id DESC"}.get(sort, "id DESC")
        rows = c.execute(sql + f" ORDER BY {order}", args).fetchall()
        if ingredient.strip():
            want = normalize_ar(ingredient)
            rows = [r for r in rows if want in {normalize_ar(t) for t in split_tags(r["ingredient_tags"])}]
        if q.strip():
            terms = search_terms(q)
            nq = terms[0] if terms else ""
            rows = [r for r in rows if search_match(product_search_text(r), q)]
            if not rows and len(nq) >= 2:
                record_event("search_zero", query=nq)
        cards = "".join(product_card(c, p, lang) for p in rows)
        def chip(label, href, on=False):
            return f'<a class="chip {"on" if on else ""}" href="{href}">{esc(label)}</a>'
        chips = chip(t(lang,"all"), "/", not cat) + "".join(
            chip(x, f"/?cat={quote(x)}&sort={esc(sort)}&available={esc(available)}", cat == x) for x in cats)
        sort_opts = "".join(f'<option value="{k}" {"selected" if sort==k else ""}>{v}</option>' for k, v in
                            [("new",t(lang,"sort_new")),("price_asc",t(lang,"sort_price_asc")),("price_desc",t(lang,"sort_price_desc")),("available",t(lang,"sort_available")),("rating","الأعلى تقييمًا" if lang=="ar" else "Top rated")])
        skin_opts = '<option value="">نوع البشرة: الكل</option>' + "".join(
            f'<option value="{esc(x)}" {"selected" if skin==x else ""}>{esc(x)}</option>' for x in skins)
        concern_opts = '<option value="">المشكلة: الكل</option>' + "".join(
            f'<option value="{esc(x)}" {"selected" if concern==x else ""}>{esc(x)}</option>' for x in concerns)
        def _opts(values, current, label):
            return f'<option value="">{label}</option>' + "".join(
                f'<option value="{esc(x)}" {"selected" if current==x else ""}>{esc(x)}</option>' for x in values)
        brand_opts = _opts(brands, brand, "البراند: الكل")
        ing_opts = _opts(ing_tags, ingredient, "المكون: الكل")
        hair_opts = _opts(hairs, hair, "نوع الشعر: الكل")
        filtering = bool(q or cat or skin or concern or brand or ingredient or hair)
        # أقسام مصورة + روتين من المنتجات التجريبية/الحالية
        cat_imgs = {"عناية بالبشرة": ("sample-cream.jpg", "غسول • سيروم • مرطب"),
                    "عناية بالشعر": ("sample-hair-oil.jpg", "زيوت • ماسك • شامبو"),
                    "مكياج": ("sample-gloss.jpg", "أساسيات يومية ناعمة"),
                    "عطور": ("sample-perfume.jpg", "روائح هادئة وفاخرة"),
                    "عناية بالجسم": ("sample-body-lotion.jpg", "لوشن • زبدة • مقشر")}
        tiles = "".join(
            f'<a class="cat-tile" href="/?cat={quote(x)}">'
            + (f'<img src="/static/uploads/{cat_imgs[x][0]}" alt="{esc(x)}" loading="lazy" decoding="async">'
               if x in cat_imgs and (UPLOAD_DIR / cat_imgs[x][0]).exists() else "")
            + f'<span class="ct-p"><b>{esc(x)}</b><small>{esc(cat_imgs.get(x, ("",""))[1])}</small></span></a>'
            for x in cats)
        routine = c.execute("""SELECT * FROM products WHERE published=1 AND category='عناية بالبشرة'
                               AND stock>0 ORDER BY id LIMIT 3""").fetchall()
        routine_items = []
        for rp in routine:
            rv = resolve_variant(c, rp, 0)
            if rv and rv["stock"] > 0:
                routine_items.append({"id": rp["id"], "variant_id": rv["id"],
                    "name": rp["name"] + (f" — {variant_label(rv)}" if variant_label(rv) else ""),
                    "price": rv["price_cents"], "stock": rv["stock"]})
        concern_imgs = {"بهتان": "sample-serum-dropper.jpg", "جفاف": "sample-cream.jpg",
                        "حبوب": "sample-leaf-oil.jpg", "تقصف": "sample-hair-oil.jpg",
                        "هيشان": "sample-hair-oil.jpg"}
        concern_tiles = ""
        if concerns:
            ct = "".join(
                f'<a class="cat-tile" href="/?concern={quote(x)}#products">'
                + (f'<img src="/static/uploads/{concern_imgs.get(x, "sample-cream.jpg")}" alt="" loading="lazy" decoding="async">'
                   if (UPLOAD_DIR / concern_imgs.get(x, "sample-cream.jpg")).exists() else "")
                + f'<span class="ct-p"><b>{esc(x)}</b><small>منتجات للمشكلة دي</small></span></a>'
                for x in concerns)
            concern_tiles = f'<h2 class="section-title">تسوقي حسب المشكلة</h2><div class="cat-tiles">{ct}</div>'
        hero = "" if filtering else f"""<section class="hero">{feather_deco()}
        <div><span class="hero-eyebrow">{icon("star",17)}عناية • جمال • عطور</span>
        <h1>{t(lang,'hero_title')}</h1>
        <p>{t(lang,'hero_text')}</p>
        <div class="hero-actions"><a class="btn" href="#products">{icon("cart",20)}تسوقي الآن</a>
        <a class="btn btn2" href="/quiz">اكتشفي روتينك</a></div>
        <div class="perks"><span class="perk">{icon("cash",18)}{t(lang,'perk_cod')}</span><span class="perk">{icon("truck",18)}{t(lang,'perk_delivery')}</span><span class="perk">{icon("box",18)}{t(lang,'perk_track')}</span></div></div>
        <div class="hero-visual">
        <img class="hero-photo" src="/static/uploads/sample-serum.jpg" alt="{'ملمعات شفاه وردية — صورة تجريبية للمعاينة' if lang=='ar' else 'Pink lip glosses — sample preview photo'}" width="900" height="720" fetchpriority="high" decoding="async">
        <div class="hero-logo-badge">{logo_svg(52, "brand-logo hero-logo-img")}<span><b>{esc(store)}</b><small>{'عناية وجمال وعطور' if lang=='ar' else 'Beauty care & perfume'}</small></span></div></div></section>
        <div class="trust-strip">
        <div class="trust-item">{icon("cash",24)}<span><b>الدفع عند الاستلام</b><small>ادفعي لما طلبك يوصلك</small></span></div>
        <div class="trust-item">{icon("truck",24)}<span><b>توصيل لكل المحافظات</b><small>الرسوم بتظهر عند إتمام الطلب حسب محافظتك</small></span></div>
        <div class="trust-item">{icon("track",24)}<span><b>تتبع برقم الطلب</b><small>حالة طلبك خطوة بخطوة من حسابك</small></span></div>
        <a class="trust-item" href="/pages/returns" style="text-decoration:none;color:inherit">{icon("box",24)}<span><b>استرجاع واستبدال</b><small>اطلبي من صفحة طلبك — شوفي السياسة</small></span></a>
        </div>
        <h2 class="section-title">تسوقي حسب القسم</h2>
        <div class="cat-tiles">{tiles}</div>
        {concern_tiles}"""
        quiz_html = "" if filtering else f"""<section class="quiz-box"><h2>إيه نوع بشرتك؟</h2>
        <p class="muted">جاوبي على أسئلة سريعة ونقترح لك روتين عناية مناسب لنوع بشرتك، خطوة بخطوة ومن غير تعقيد.</p>
        <div class="swatches">{''.join(f'<a class="size-btn" href="/quiz?skin={quote(x)}">{esc(x)}</a>' for x in ("جافة","دهنية","مختلطة","حساسة"))}</div>
        <a class="btn" href="/quiz">ابدئي الاختبار</a></section>
        <section class="bundle-banner"><div><h2 style="margin:0">باقة الروتين الكامل</h2>
        <p>غسول + سيروم + مرطب في باقة واحدة لروتين صباحي ومسائي متكامل. الأسعار الحالية تجريبية للمعاينة، وتفاصيل الباقة تُحدَّد عند الإطلاق.</p></div>
        <button class="btn" type="button" onclick="addRoutine(this)">شوفي الباقة وأضيفيها للسلة</button></section>
        <script>const ROUTINE={json.dumps(routine_items, ensure_ascii=False)};
        function addRoutine(btn){{if(!ROUTINE.length){{toast('لا توجد منتجات روتين متاحة حاليًا');return}}
        ROUTINE.forEach(i=>addToCart(i.id,i.name,i.price,i.stock,1,null,i.variant_id));location.href='/cart'}}</script>"""
        body = f"""{hero}<h2 id="products" class="section-title">منتجات مميزة</h2>
        <p class="muted">نسخة تجريبية — المنتجات المعروضة للمعاينة فقط وليست للبيع بعد، والأسعار تجريبية.</p>
        <div class="toolbar"><form method="get" autocomplete="off">
        <span class="search-wrap"><input name="q" id="searchInput" value="{esc(q)}" placeholder="{t(lang,"search_ph")}" aria-label="{t(lang,"search")}">
        <span class="suggest-box" id="suggestBox" hidden></span></span>
        <input type="hidden" name="cat" value="{esc(cat)}">
        <select name="skin" onchange="this.form.submit()" aria-label="نوع البشرة">{skin_opts}</select>
        <select name="concern" onchange="this.form.submit()" aria-label="المشكلة">{concern_opts}</select>
        {f'<select name="brand" onchange="this.form.submit()" aria-label="البراند">{brand_opts}</select>' if brands else ''}
        {f'<select name="ingredient" onchange="this.form.submit()" aria-label="المكون">{ing_opts}</select>' if ing_tags else ''}
        {f'<select name="hair" onchange="this.form.submit()" aria-label="نوع الشعر">{hair_opts}</select>' if hairs else ''}
        <select name="sort" onchange="this.form.submit()" aria-label="{t(lang,"sort")}">{sort_opts}</select>
        <label class="check"><input type="checkbox" name="available" value="1" {'checked' if available=='1' else ''} onchange="this.form.submit()"> {t(lang,'available_only')}</label>
        <button class="btn">{icon("search",19)}{t(lang,"search")}</button></form></div>
        <div style="margin:6px 0 16px">{chips}</div>
        {'<div class="grid">'+cards+'</div>' if cards else '<div class="box">'+empty_state("search", t(lang,'empty_search_title'), t(lang,'empty_search_text'), t(lang,'clear_filters'), "/")+'</div>'}
        {quiz_html}
        <section id="recentBox" data-title="{t(lang,'recent_viewed')}"></section>
        <script>renderRecent();
        (function(){{let inp=document.getElementById('searchInput'),box=document.getElementById('suggestBox');
        if(!inp||!box)return;let timer=null;
        function hide(){{box.hidden=true;box.innerHTML=''}}
        inp.addEventListener('input',()=>{{clearTimeout(timer);let v=inp.value.trim();
          if(v.length<2){{hide();return}}
          timer=setTimeout(async()=>{{try{{let r=await fetch('/api/search/suggest?q='+encodeURIComponent(v));
            if(!r.ok)return;let j=await r.json();
            let items=(j.items||[]).map(i=>'<a href="/product/'+i.id+'">'+(i.image?'<img src="/static/uploads/'+escHtml(i.image)+'" alt="">':'')
              +'<span><b>'+escHtml(i.name)+(i.is_sample?' <small>(تجريبي)</small>':'')+'</b><small>'+escHtml(i.category)+'</small></span></a>').join('');
            let terms=(j.terms||[]).map(t=>'<a href="/?q='+encodeURIComponent(t)+'">'+escHtml(t)+'</a>').join('');
            if(!items&&!terms){{hide();return}}
            box.innerHTML=items+(terms?'<span class="suggest-terms">'+terms+'</span>':'');box.hidden=false;
          }}catch(e){{}}}},220)}});
        inp.addEventListener('keydown',e=>{{if(e.key==='Escape')hide()}});
        document.addEventListener('click',e=>{{if(!box.contains(e.target)&&e.target!==inp)hide()}});
        }})();</script>"""
        ld = {"@context": "https://schema.org", "@type": "OnlineStore", "name": store,
              "url": SITE_URL, "inLanguage": ["ar", "en"]}
        ld_html = '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + "</script>"
        return page(request, t(lang,"home"), body, store, user=current_user(request), extra_head=ld_html)

@app.get("/product/{pid}")
def product_page(request: Request, pid: int):
    lang = lang_of(request)
    with closing(db()) as c:
        store = setting(c, "store_name")
        p = c.execute("SELECT * FROM products WHERE id=? AND published=1", (pid,)).fetchone()
        if not p: return page(request, t(lang,"not_found"), f'<div class="box">{t(lang,"product_gone")}</div>', store, user=current_user(request))
        imgs = images_for(c, pid)
        vs = variants_for(c, pid) or [ensure_variant(c, p)]
        c.commit()
        sel_v = next((v for v in vs if v["stock"] > 0), vs[0])
        main_img = (f'<button type="button" class="gallery-main-btn" onclick="openLightbox()" aria-label="تكبير الصورة">'
                    f'<img id="mainImg" src="/static/uploads/{esc(imgs[0])}" alt="{esc(p["name"])}" fetchpriority="high" decoding="async"></button>'
                    if imgs else noimg_placeholder(p["name"], "noimg noimg-lg"))
        def _vbtn(v):
            lbl = variant_label(v) or "الأساسي"
            dis = "disabled" if v["stock"] <= 0 else ""
            pressed = "true" if v["id"] == sel_v["id"] else "false"
            if v["shade_hex"]:
                return (f'<button type="button" class="swatch" style="background:{esc(v["shade_hex"])}" '
                        f'data-variant="{v["id"]}" aria-pressed="{pressed}" aria-label="{esc(lbl)}" title="{esc(lbl)}" {dis} '
                        f'onclick="pickVariant(this)"></button>')
            return (f'<button type="button" class="size-btn" data-variant="{v["id"]}" aria-pressed="{pressed}" {dis} '
                    f'onclick="pickVariant(this)">{esc(lbl)}</button>')
        has_shades = any(v["shade_hex"] for v in vs)
        variants_html = ""
        if len(vs) > 1 or variant_label(vs[0]):
            variants_html = (f'<div><b>{"اختاري الدرجة" if has_shades else "اختاري الحجم"}</b>: '
                             f'<span id="variantName">{esc(variant_label(sel_v))}</span>'
                             f'<div class="swatches" role="group" aria-label="الدرجات والأحجام">'
                             + "".join(_vbtn(v) for v in vs) + '</div>'
                             + ('<p class="muted" style="margin:0">اللون قد يختلف قليلًا حسب الشاشة والإضاءة.</p>' if has_shades else '')
                             + '</div>')
        variants_json = json.dumps([{"id": v["id"], "label": variant_label(v),
                                     "price": v["price_cents"], "stock": v["stock"]} for v in vs],
                                    ensure_ascii=False)
        sample_tag = '<span class="sample-tag">تجريبي للمعاينة</span>' if p["is_sample"] else ""
        brand_line = (f'<div class="card-brand">{esc(p["brand"])}</div>'
                      if "brand" in p.keys() and p["brand"] else "")
        ing_chips = ""
        _tags = split_tags(p["ingredient_tags"]) if "ingredient_tags" in p.keys() else []
        if _tags:
            ing_chips = ('<div><b>مكونات بارزة</b><div class="ing-chips">'
                         + "".join(f'<a href="/?ingredient={quote(t)}#products">{esc(t)}</a>' for t in _tags)
                         + '</div></div>')
        _threshold = free_shipping_threshold(c)
        _ship_note = (f'والشحن مجاني للطلبات من {money(_threshold, lang)} (بعد خصم أي كوبون). '
                      if _threshold else "")
        faq_html = f"""<section class="faq-acc"><h2>أسئلة سريعة</h2>
        <details><summary>التوصيل والدفع إزاي؟</summary><p>بنوصّل لكل محافظات مصر، ورسوم التوصيل بتظهر عند إتمام الطلب حسب محافظتك قبل ما تأكدي. {_ship_note}الدفع عند الاستلام متاح، ووسائل الدفع التانية بتظهر عند إتمام الطلب لما تكون متاحة. <a href="/pages/shipping">تفاصيل الشحن</a></p></details>
        <details><summary>أقدر أسترجع أو أستبدل؟</summary><p>تقدري تبعتي طلب استرجاع أو استبدال من صفحة طلبك في حسابك وتكتبي السبب، وهنراجع الطلب ونرد عليكي بحالته. <a href="/pages/returns">سياسة الاسترجاع</a></p></details>
        <details><summary>إزاي أتابع طلبي؟</summary><p>من حسابك برقم الطلب اللي بيظهر بعد التأكيد، وحالته بتتحدث خطوة بخطوة.</p></details>
        {'<details><summary>لون الدرجة على الشاشة زي الحقيقة؟</summary><p>اللون قد يختلف قليلًا حسب الشاشة والإضاءة. اختاري الدرجة بالاسم والسواتش، ولو درجتك نفدت جرّبي أقرب درجة متاحة أو فعّلي «علّمني لما يتوفر».</p></details>' if has_shades else ''}
        <details><summary>أجرّبه على بشرتي إزاي بأمان؟</summary><p>اختبري أي منتج جديد على منطقة صغيرة من الجلد أولًا، وتوقفي عن الاستخدام عند حدوث تهيج. دي إرشادات تجميلية عامة ومش بديل عن استشارة طبيب جلدية.</p></details>
        </section>"""
        def _detail(title, val):
            return f'<div class="box"><h3>{title}</h3><p style="line-height:1.9">{esc(val)}</p></div>' if val else ""
        details_html = ('<div class="detail-grid">'
            + _detail("يناسب", " • ".join(x for x in (
                f"بشرة {p['skin_type']}" if p["skin_type"] else "",
                f"شعر {p['hair_type']}" if p["hair_type"] else "",
                f"مشكلة: {p['concern']}" if p["concern"] else "") if x))
            + _detail("المكونات", p["ingredients"])
            + _detail("طريقة الاستخدام", p["usage"])
            + _detail("تحذيرات", p["warnings"]) + '</div>')
        thumbs = "".join(f'<button type="button" class="thumb-btn" aria-label="{t(lang,"view_image")} {n}" onclick="document.getElementById(\'mainImg\').src=this.querySelector(\'img\').src"><img src="/static/uploads/{esc(i)}" alt="" loading="lazy" decoding="async" width="80" height="80"></button>' for n, i in enumerate(imgs, 1))
        related = c.execute("""SELECT * FROM products WHERE published=1 AND category=? AND id<>?
                               ORDER BY (stock>0) DESC, id DESC LIMIT 4""", (p["category"], pid)).fetchall()
        related_html = (f'<h2>{t(lang,"related")}</h2><div class="grid">' +
                        "".join(product_card(c, r, lang) for r in related) + '</div>') if related else ""
        record_event("product_view", product_id=pid)
        user = current_user(request)
        token = request.cookies.get("csrf_token", "") or secrets.token_hex(16)
        avg, rcount = rating_summary(c, pid)
        reviews = c.execute("""SELECT r.rating,r.comment,r.created_at,u.name FROM reviews r
            JOIN users u ON u.id=r.user_id WHERE r.product_id=? AND r.hidden=0
            ORDER BY r.id DESC LIMIT 50""", (pid,)).fetchall()
        reviews_html = "".join(
            f'<div class="review">{stars_html(r["rating"], 1, lang)}'
            f'<b>{esc(r["name"].split()[0])}</b> <span class="verified-badge">{t(lang,"verified_purchase")}</span>'
            f'<div>{esc(r["comment"])}</div><small class="muted">{esc(r["created_at"][:10])}</small></div>'
            for r in reviews)
        eligible_order = None
        if user:
            eligible_order = c.execute("""SELECT o.id FROM orders o
                JOIN order_items oi ON oi.order_id=o.id
                WHERE o.user_id=? AND o.status='delivered' AND oi.product_id=?
                AND NOT EXISTS (SELECT 1 FROM reviews r WHERE r.user_id=o.user_id
                                AND r.product_id=oi.product_id AND r.order_id=o.id)
                ORDER BY o.id DESC LIMIT 1""", (user["id"], pid)).fetchone()
        if eligible_order:
            review_form = f"""<form id="review-form" method="post" action="/product/{pid}/review" class="box">
            <input type="hidden" name="csrf" value="{token}">
            <input type="hidden" name="order_id" value="{eligible_order['id']}">
            <h3>{t(lang,'write_review')}</h3>
            <label>{t(lang,'rating')}</label>
            <select name="rating" required>{''.join(f'<option value="{i}">{'★'*i} ({i})</option>' for i in (5,4,3,2,1))}</select>
            <label>{t(lang,'review_comment')}</label><textarea name="comment" maxlength="1000"></textarea>
            <br><button class="btn">{t(lang,'submit_review')}</button></form>"""
        elif user:
            review_form = f'<p class="muted">{t(lang,"review_not_eligible")}</p>'
        else:
            review_form = ""
        msg = request.query_params.get("msg", "")
        msg_html = f'<div class="ok">{esc(msg)}</div>' if msg else ""
        if p["stock"] <= 0:
            if user:
                subscribed = c.execute("SELECT 1 FROM stock_alerts WHERE user_id=? AND product_id=?",
                                       (user["id"], pid)).fetchone()
                notify_html = (f'<p class="ok">{t(lang,"notify_done")}</p>' if subscribed else
                    f'<form method="post" action="/product/{pid}/notify">'
                    f'<input type="hidden" name="csrf" value="{token}">'
                    f'<button class="btn">{icon("chat",19)}{t(lang,"notify_me")}</button></form>')
            else:
                notify_html = f'<a class="btn" href="/login?next=/product/{pid}">{t(lang,"notify_login")}</a>'
        else:
            notify_html = ""
        if reviews_html:
            reviews_body = stars_html(avg, rcount, lang) + reviews_html
        else:
            cta_label = t(lang, "rate_purchases") if user else t(lang, "login_to_review")
            cta_href = "/account#rate-purchases" if user else f"/login?next=/product/{pid}%23reviews"
            reviews_body = empty_state("star", t(lang, "reviews_empty_title"),
                                       t(lang, "reviews_empty_text"), cta_label, cta_href)
        reviews_section = f"""{msg_html}<section class="box" id="reviews"><h2>{icon("star",24)} {t(lang,'reviews')}</h2>
        {reviews_body}{review_form}
        <p><a href="/reviews">{t(lang,'all_reviews')}</a></p></section>"""
        dis = "" if sel_v["stock"] > 0 else "disabled"
        body = f"""<div class="gallery" style="position:relative">{main_img}{stock_badge(p['stock'], lang)}
        <button class="wish-btn" data-wish="{p['id']}" onclick="toggleWish({p['id']},this.dataset.n,{p['price_cents']},{p['stock']})" data-n="{esc(p['name'])}" aria-label="{t(lang,"wishlist")}" aria-pressed="false">{icon("heart",22)}</button>
        <div class="thumbs">{thumbs}</div></div>
        {brand_line}<h1>{esc(p['name'])} {sample_tag}</h1><div class="muted">{esc(p['category'])} • <span id="stockLine">{t(lang,'available_n')+': '+str(sel_v['stock']) if sel_v['stock']>0 else t(lang,'out_stock')}</span></div>
        <p><a href="#reviews">{icon("star",18)} {t(lang,'reviews')}{f" ({rcount})" if rcount else ""}</a></p>
        <div class="price" id="variantPrice" style="font-size:30px;margin:10px 0">{money(sel_v['price_cents'], lang)}{' تجريبي' if p['is_sample'] else ''}</div>
        <p style="line-height:1.9">{esc(p['description'])}</p>
        {variants_html}
        {ing_chips}
        <div class="qty-row"><label style="margin:0">{t(lang,"qty")}</label>
        <input type="number" id="qty" value="1" min="1" max="{max(sel_v['stock'],1)}">
        <button class="btn" id="addBtn" {dis} onclick="addSelected(this)">{t(lang,'add_cart') if sel_v['stock']>0 else t(lang,'out_stock')}</button>
        <a class="btn btn2" href="/cart">{t(lang,"go_cart")}</a></div>
        <dialog id="lightbox" class="lightbox" aria-label="صورة المنتج مكبرة">
        <div class="lb-bar"><b>{esc(p['name'])}</b>
        <button type="button" class="btn btn2 btn-sm" onclick="document.getElementById('lightbox').close()">إغلاق ✕</button></div>
        <img id="lightboxImg" src="" alt="{esc(p['name'])}"></dialog>
        <script>
        const VARIANTS={variants_json};let selVariant={sel_v['id']};
        const PNAME={json.dumps(p['name'], ensure_ascii=False)}, PID={p['id']};
        const CUR_LBL={'"EGP"' if lang=='en' else '"ج.م"'}, SAMPLE_LBL={'" تجريبي"' if p['is_sample'] else '""'};
        function fmtPrice(c){{let v=c/100;return (v%1?v.toFixed(2):v.toLocaleString('ar-EG'))+' '+CUR_LBL+SAMPLE_LBL}}
        function pickVariant(btn){{selVariant=+btn.dataset.variant;
          document.querySelectorAll('[data-variant]').forEach(b=>b.setAttribute('aria-pressed',b===btn?'true':'false'));
          let v=VARIANTS.find(x=>x.id===selVariant);if(!v)return;
          document.getElementById('variantPrice').textContent=fmtPrice(v.price);
          let vn=document.getElementById('variantName');if(vn)vn.textContent=v.label;
          document.getElementById('stockLine').textContent=v.stock>0?('متاح: '+v.stock):'نفدت الكمية';
          let q=document.getElementById('qty');q.max=Math.max(v.stock,1);if(+q.value>v.stock)q.value=Math.max(v.stock,1);
          let sp=document.getElementById('stickyPrice');if(sp)sp.textContent=fmtPrice(v.price);
          let sv=document.getElementById('stickyVariant');if(sv)sv.textContent=v.label;
          let sb=document.getElementById('stickyAddBtn');
          if(sb){{sb.disabled=v.stock<=0;sb.textContent=v.stock>0?{json.dumps(t(lang,'add_cart'), ensure_ascii=False)}:{json.dumps(t(lang,'out_stock'), ensure_ascii=False)}}}
          let ab=document.getElementById('addBtn');ab.disabled=v.stock<=0;
          ab.textContent=v.stock>0?{json.dumps(t(lang,'add_cart'), ensure_ascii=False)}:{json.dumps(t(lang,'out_stock'), ensure_ascii=False)}}}
        function addSelected(btn){{let v=VARIANTS.find(x=>x.id===selVariant);if(!v||v.stock<=0)return;
          addToCart(PID,PNAME+(v.label?' — '+v.label:''),v.price,v.stock,document.getElementById('qty').value,btn,v.id)}}
        document.addEventListener('DOMContentLoaded',()=>{{let bar=document.getElementById('stickyAdd'),main=document.getElementById('addBtn');
          if(!bar||!main)return;
          let sync=()=>bar.classList.toggle('show',main.getBoundingClientRect().bottom<0);
          addEventListener('scroll',sync,{{passive:true}});addEventListener('resize',sync);sync()}});
        function openLightbox(){{let m=document.getElementById('mainImg');if(!m)return;
          document.getElementById('lightboxImg').src=m.src;
          let d=document.getElementById('lightbox');if(d.showModal)d.showModal()}}
        document.getElementById('lightbox').addEventListener('click',e=>{{if(e.target.id==='lightbox')e.target.close()}});
        </script>
        <style>#mobileCartBar{{display:none!important}}</style>
        <div id="stickyAdd"><div class="sticky-info"><b>{esc(p['name'])}</b>
        <small><span id="stickyVariant">{esc(variant_label(sel_v))}</span> • <span id="stickyPrice">{money(sel_v['price_cents'], lang)}{' تجريبي' if p['is_sample'] else ''}</span></small></div>
        <button class="btn" id="stickyAddBtn" {dis} onclick="addSelected(this)">{t(lang,'add_cart') if sel_v['stock']>0 else t(lang,'out_stock')}</button></div>
        {details_html}
        {faq_html}
        {notify_html}
        <script>markViewed({pid})</script>
        <div class="box perks-row"><span class="perk-inline">{icon("cash")}{t(lang,"cod_available")}</span>
        <span class="perk-inline">{icon("truck")}{t(lang,"delivery_all")}</span>
        <span class="perk-inline">{icon("track")}{t(lang,"perk_track")}</span></div>
        {reviews_section}
        {related_html}"""
        ld = {"@context": "https://schema.org", "@type": "Product", "name": p["name"],
              "description": p["description"] or p["name"], "category": p["category"],
              "url": f"{SITE_URL}/product/{pid}",
              "offers": [{"@type": "Offer", "priceCurrency": "EGP",
                          "price": f"{v['price_cents']/100:.2f}",
                          "sku": v["sku"],
                          "availability": "https://schema.org/InStock" if v["stock"] > 0 else "https://schema.org/OutOfStock",
                          "url": f"{SITE_URL}/product/{pid}"} for v in vs]}
        if imgs: ld["image"] = f"{SITE_URL}/static/uploads/{imgs[0]}"
        if rcount:  # aggregateRating بس لو في تقييمات حقيقية فعلًا
            ld["aggregateRating"] = {"@type": "AggregateRating",
                                     "ratingValue": f"{avg:.1f}", "reviewCount": rcount}
        ld_html = '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>"
        resp = page(request, p["name"], body, store, user=user,
                      description=(p["description"][:150] or f"{p['name']} — {money(p['price_cents'], lang)}"),
                      extra_head=ld_html,
                      og_image=(f"{SITE_URL}/static/uploads/{imgs[0]}" if imgs else ""))
        if not request.cookies.get("csrf_token"):
            resp.set_cookie("csrf_token", token, httponly=True, samesite="lax",
                            secure=os.environ.get("COOKIE_SECURE", "") == "1", max_age=60*60*12)
        return resp


@app.get("/quiz")
def skin_quiz(request: Request, skin: str = "", concern: str = ""):
    """اختبار نوع بشرة بسيط يقترح روتينًا من منتجات المتجر الحالية.
    إرشاد تجميلي تعليمي فقط، مش تشخيص طبي."""
    lang = lang_of(request)
    skin_alias = {"dry": "جافة", "oily": "دهنية", "combination": "مختلطة", "sensitive": "حساسة"}
    concern_alias = {"dryness": "جفاف", "acne": "حبوب", "dullness": "بهتان"}
    skin = skin_alias.get(skin.strip().lower(), skin.strip())
    concern = concern_alias.get(concern.strip().lower(), concern.strip())
    with closing(db()) as c:
        store = setting(c, "store_name")
        skins = ["جافة", "دهنية", "مختلطة", "حساسة"]
        concerns = [r[0] for r in c.execute(
            "SELECT DISTINCT concern FROM products WHERE published=1 AND concern<>'' ORDER BY concern")]
        result_html = ""
        if skin:
            rows = c.execute("""SELECT * FROM products WHERE published=1 AND category='عناية بالبشرة'
                                AND stock>0 AND (skin_type=? OR skin_type='كل الأنواع' OR skin_type='')
                                ORDER BY (concern=?) DESC, id LIMIT 4""", (skin, concern)).fetchall()
            if not rows:
                rows = c.execute("""SELECT * FROM products WHERE published=1 AND category='عناية بالبشرة'
                                    AND stock>0 ORDER BY id LIMIT 4""").fetchall()
            steps = ["الخطوة 1: التنظيف", "الخطوة 2: العلاج/السيروم", "الخطوة 3: الترطيب", "الخطوة 4: العناية الإضافية"]
            items, cards = [], ""
            for i, rp in enumerate(rows):
                rv = resolve_variant(c, rp, 0)
                if rv and rv["stock"] > 0:
                    items.append({"id": rp["id"], "variant_id": rv["id"],
                        "name": rp["name"] + (f" — {variant_label(rv)}" if variant_label(rv) else ""),
                        "price": rv["price_cents"], "stock": rv["stock"]})
                cards += (f'<div class="box"><b>{steps[min(i,3)]}</b>'
                          + product_card(c, rp, lang)
                          + f'<p class="muted">ليه اخترناه؟ لأنه مناسب لبشرة {esc(skin)}'
                          + (f' وبيستهدف {esc(rp["concern"])}' if rp["concern"] else '') + '.</p></div>')
            result_html = f"""<section><h2>روتين مقترح لبشرة {esc(skin)}{' — ' + esc(concern) if concern else ''}</h2>
            <p class="muted">ده روتين مقترح من منتجات المتجر الحالية (تجريبية للمعاينة). ابدئي بالأساسيات
            وأدخلي أي منتج جديد تدريجيًا، واختبريه على منطقة صغيرة أولًا.</p>
            <div class="grid">{cards}</div>
            <button class="btn" type="button" onclick="addQuizRoutine()">أضيفي الروتين كله للسلة</button>
            <script>const QUIZ_ROUTINE={json.dumps(items, ensure_ascii=False)};
            function addQuizRoutine(){{QUIZ_ROUTINE.forEach(i=>addToCart(i.id,i.name,i.price,i.stock,1,null,i.variant_id));
            location.href='/cart'}}</script></section>"""
    skin_radios = "".join(
        f'<label style="font-weight:700"><input type="radio" name="skin" value="{esc(x)}" '
        f'style="width:auto" {"checked" if skin==x else ""} required> بشرة {esc(x)}</label> '
        for x in skins)
    concern_opts = '<option value="">أهم مشكلة (اختياري)</option>' + "".join(
        f'<option value="{esc(x)}" {"selected" if concern==x else ""}>{esc(x)}</option>' for x in concerns)
    body = f"""<h1>إيه نوع بشرتك؟</h1>
    <form method="get" action="/quiz" class="quiz-box">
    <p><b>بعد الغسيل بساعة، بشرتك بتحس بإيه؟</b></p>
    <p class="muted">شد وقشور = غالبًا جافة • لمعان في كل الوجه = دهنية • لمعان في الجبهة والأنف بس = مختلطة • احمرار وتهيج بسرعة = حساسة.</p>
    <div style="display:flex;gap:16px;flex-wrap:wrap;margin:14px 0">{skin_radios}</div>
    <label>أهم مشكلة عايزة تشتغلي عليها</label>
    <select name="concern">{concern_opts}</select>
    <br><button class="btn">شوفي روتيني المقترح</button></form>
    {result_html}
    <div class="box"><b>تنبيه مهم:</b> الاختبار ده إرشاد تجميلي تعليمي بس، مش تشخيص طبي.
    لو عندك حبوب ملتهبة أو إكزيما أو تغير مفاجئ في الجلد، راجعي طبيب جلدية.</div>"""
    return page(request, "اختبار نوع البشرة", body, store, user=current_user(request))

@app.get("/wishlist")
def wishlist_page(request: Request):
    lang = lang_of(request)
    with closing(db()) as c: store = setting(c, "store_name")
    L = {k: t(lang, k) for k in ("wish_empty","product","price","status","in_stock","out_stock","move_cart","delete")}
    L["empty_html"] = empty_state("heart", t(lang,"empty_wish_title"), t(lang,"empty_wish_text"), t(lang,"see_products"), "/")
    cur = "EGP" if lang == "en" else "ج.م"; loc = "en-US" if lang == "en" else "ar-EG"
    body = f"""<h1>{icon("heart",28)} {t(lang,'wishlist')}</h1><div id="wishBox" class="box">{t(lang,'loading')}</div>
    <script>const L={json.dumps(L, ensure_ascii=False)};const CUR='{cur}',LOC='{loc}';</script>
    <script>
    function fmt(c){{let v=c/100;return (v%1?v.toFixed(2):v.toLocaleString(LOC))+' '+CUR}}""" + """
    async function renderWish(){
      let w=getWish();let box=document.getElementById('wishBox');
      if(!w.length){box.innerHTML=L.empty_html;return}
      try{let r=await fetch('/api/cart/check',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({items:w.map(i=>({product_id:i.id,variant_id:i.variant_id||0,qty:1}))})});
        if(r.ok){let fresh=(await r.json()).items;let byId={};fresh.forEach(i=>byId[i.id]=i);
          w=w.map(i=>byId[i.id]?{id:i.id,name:byId[i.id].name,price:byId[i.id].price,stock:byId[i.id].stock}:{...i,stock:0});
          localStorage.setItem(WISH_KEY,JSON.stringify(w))}}catch(e){}
      box.innerHTML='<table><tr><th>'+L.product+'</th><th>'+L.price+'</th><th>'+L.status+'</th><th></th></tr>'+w.map((i,idx)=>
        `<tr><td><a href="/product/${i.id}">${escHtml(i.name)}</a></td><td>${fmt(i.price)}</td>
         <td>${i.stock>0?L.in_stock:L.out_stock}</td>
         <td><button class="btn btn-sm" ${i.stock>0?'':'disabled'} onclick="moveToCart(${idx})">${L.move_cart}</button>
         <button class="btn btn-sm btn-danger" onclick="removeWish(${idx})">${L.delete}</button></td></tr>`).join('')+'</table>'}
    function moveToCart(idx){let w=getWish();let i=w[idx];addToCart(i.id,i.name,i.price,i.stock,1)}
    function removeWish(idx){let w=getWish();w.splice(idx,1);setWish(w);renderWish()}
    renderWish();
    </script>"""
    return page(request, t(lang,"wishlist"), body, store, user=current_user(request))

@app.get("/cart")
def cart_page(request: Request):
    lang = lang_of(request)
    with closing(db()) as c:
        store = setting(c, "store_name")
        threshold = free_shipping_threshold(c)
        sugg = c.execute("""SELECT * FROM products WHERE published=1 AND stock>0
                            ORDER BY (category='عناية بالبشرة') DESC, id LIMIT 4""").fetchall()
        sugg_cards = "".join(
            f'<div data-suggest-id="{r["id"]}">{product_card(c, r, lang)}</div>' for r in sugg)
    cross_sell = (f'<section id="crossSell"><h2>كمّلي روتينك</h2>'
                  f'<p class="muted">منتجات ممكن تكمل طلبك — الأسعار والمخزون من المتجر لحظة الإضافة.</p>'
                  f'<div class="grid">{sugg_cards}</div></section>') if sugg_cards else ""
    L = {k: t(lang, k) for k in ("cart_empty","see_products","product","price","qty","total","total_before_shipping","delete","toast_max_qty","decrease_qty","increase_qty")}
    L["empty_html"] = empty_state("cart", t(lang,"empty_cart_title"), t(lang,"empty_cart_text"), t(lang,"see_products"), "/")
    L["toast_max_qty"] = t(lang, "toast_max_qty")
    cur = "EGP" if lang == "en" else "ج.م"; loc = "en-US" if lang == "en" else "ar-EG"
    body = f"""<h1>{t(lang,'cart_title')}</h1><div id="cartBox" class="box">{t(lang,'loading_cart')}</div>
    <a class="btn" id="checkoutBtn" href="/checkout">{t(lang,'checkout')}</a> <a class="btn btn2" href="/">{t(lang,'continue')}</a>
    {cross_sell}
    <script>const L={json.dumps(L, ensure_ascii=False)};const CUR='{cur}',LOC='{loc}',FREE_SHIP={threshold};</script>
    <script>
    function fmt(c){{let v=c/100;return (v%1?v.toFixed(2):v.toLocaleString(LOC))+' '+CUR}}""" + """
    function render(){let c=getCart();let box=document.getElementById('cartBox');
      let btn=document.getElementById('checkoutBtn');
      if(!c.length){box.innerHTML=L.empty_html;
        btn.style.opacity=.5;btn.style.pointerEvents='none';btn.setAttribute('aria-disabled','true');btn.setAttribute('tabindex','-1');return}
      btn.style.opacity=1;btn.style.pointerEvents='auto';btn.removeAttribute('aria-disabled');btn.removeAttribute('tabindex');
      let total=0;let rows=c.map((i,idx)=>{total+=i.price*i.qty;return `<tr><td>${escHtml(i.name)}</td><td>${fmt(i.price)}</td>
      <td><button type="button" class="qty-btn" aria-label="${L.decrease_qty}" onclick="chg(${idx},-1)">−</button> <span class="qty-val">${i.qty}</span> <button type="button" class="qty-btn" aria-label="${L.increase_qty}" onclick="chg(${idx},1)">+</button></td><td>${fmt(i.price*i.qty)}</td>
      <td><button type="button" class="btn-danger" onclick="del(${idx})">${L.delete}</button></td></tr>`}).join('');
      let shipHtml='';
      if(FREE_SHIP>0){let pct=Math.min(100,Math.round(total*100/FREE_SHIP));
        shipHtml=total>=FREE_SHIP
          ?`<div class="ship-progress"><b>🎉 وصلتي للشحن المجاني</b><div class="bar"><i style="width:100%"></i></div></div>`
          :`<div class="ship-progress">باقي <b>${fmt(FREE_SHIP-total)}</b> وتوصلي للشحن المجاني (من ${fmt(FREE_SHIP)})<div class="bar"><i style="width:${pct}%"></i></div></div>`}
      box.innerHTML=shipHtml+`<table><tr><th>${L.product}</th><th>${L.price}</th><th>${L.qty}</th><th>${L.total}</th><th></th></tr>${rows}</table><h3>${L.total_before_shipping}: ${fmt(total)}</h3>`;
      let inCart=new Set(c.map(i=>i.id));let visible=0;
      document.querySelectorAll('[data-suggest-id]').forEach(el=>{
        let show=!inCart.has(+el.dataset.suggestId);el.style.display=show?'':'none';if(show)visible++});
      let cs=document.getElementById('crossSell');if(cs)cs.style.display=visible?'':'none';}
    function chg(i,d){let c=getCart();c[i].qty+=d;
      if(c[i].stock&&c[i].qty>c[i].stock){c[i].qty=c[i].stock;toast(L.toast_max_qty)}
      if(c[i].qty<1)c.splice(i,1);setCart(c);render()}
    function del(i){let c=getCart();c.splice(i,1);setCart(c);render()}
    refreshCart().then(render);
    </script>"""
    return page(request, t(lang,"cart"), body, store, user=current_user(request))

@app.get("/checkout")
def checkout_page(request: Request):
    lang = lang_of(request)
    user = current_user(request)
    if not user:
        return RedirectResponse("/login?next=/checkout", status_code=303)
    with closing(db()) as c:
        store = setting(c, "store_name")
        govs = c.execute("SELECT name,fee_cents FROM governorates WHERE active=1 ORDER BY name").fetchall()
        threshold = free_shipping_threshold(c)
        vf, ip = setting(c, "vodafone_number"), setting(c, "instapay_number")
        my_addresses = c.execute("SELECT * FROM addresses WHERE user_id=? ORDER BY id",
                                 (user["id"],)).fetchall()
    options = "".join(f'<option value="{esc(g["name"])}" data-fee="{g["fee_cents"]}" {"selected" if user["governorate"]==g["name"] else ""}>{esc(gov_label(g["name"], lang))} — {t(lang,"shipping")} {money(g["fee_cents"], lang)}</option>' for g in govs)
    vf_html = f'<div class="box" id="vfBox" style="display:none">{t(lang,"transfer_vodafone")} <b dir="ltr">{esc(vf)}</b> {t(lang,"then_confirm")}</div>' if vf else ""
    ip_html = f'<div class="box" id="ipBox" style="display:none">{t(lang,"transfer_instapay")} <b dir="ltr">{esc(ip)}</b> {t(lang,"then_confirm")}</div>' if ip else ""
    L = {k: t(lang, k) for k in ("subtotal","coupon_discount","shipping","total","cart_empty","back_store","coupon_applied","coupon_bad","problem")}
    cur = "EGP" if lang == "en" else "ج.م"; loc = "en-US" if lang == "en" else "ar-EG"
    addr_opts = "".join(
        f'<option value="{a["id"]}" data-gov="{esc(a["governorate"])}" data-city="{esc(a["city"])}" '
        f'data-address="{esc(a["address"])}" data-phone="{esc(a["phone"])}">'
        f'{esc(a["label"] or t(lang,"default_address"))} — {esc(gov_label(a["governorate"], lang))}، {esc(a["city"])}</option>'
        for a in my_addresses)
    addr_picker = (f'<label>{t(lang,"choose_address")}</label>'
                   f'<select id="addrPick"><option value="">{t(lang,"new_address")}</option>{addr_opts}</select>'
                   if my_addresses else "")
    body = f"""<h1>{t(lang,'checkout')}</h1><div id="summary" class="box"></div>
    <form id="f" class="box">
    {addr_picker}
    <label>{t(lang,"full_name")} *</label><input name="customer_name" required minlength="2" maxlength="100" value="{esc(user['name'])}">
    <label>{t(lang,"mobile")} *</label><input name="phone" required inputmode="tel" placeholder="01xxxxxxxxx" value="{esc(user['phone'])}">
    <label>{t(lang,"governorate")} *</label><select name="governorate" id="gov" required><option value="">{t(lang,"choose_gov")}</option>{options}</select>
    <label>{t(lang,"city")} *</label><input name="city" required maxlength="100" value="{esc(user['city'])}">
    <label>{t(lang,"address")} *</label><textarea name="address" required maxlength="300">{esc(user['address'])}</textarea>
    <label style="font-weight:400"><input type="checkbox" name="save_address" value="1" style="width:auto"> {t(lang,"save_this_address")}</label>
    <label>{t(lang,"address_name")}</label><input name="address_label" maxlength="60" placeholder="{t(lang,'default_address')}">
    <label>{t(lang,"coupon_opt")}</label>
    <div style="display:flex;gap:8px"><input name="coupon_code" id="coupon" maxlength="40" placeholder="{t(lang,"coupon_ph")}" style="text-transform:uppercase">
    <button type="button" class="btn btn2" id="couponBtn">{t(lang,"apply")}</button></div>
    <div id="couponMsg" style="margin-top:6px"></div>
    <label>{t(lang,"notes_opt")}</label><textarea name="notes" maxlength="500"></textarea>
    <label>{t(lang,"pay_method")} *</label>
    <label style="font-weight:400"><input type="radio" name="payment_method" value="cod" checked style="width:auto"> {pay_label("cod", lang)}</label>
    <label style="font-weight:400"><input type="radio" name="payment_method" value="vodafone" style="width:auto" {'disabled' if not vf else ''}> {pay_label("vodafone", lang)}{'' if vf else ' ('+t(lang,'unavailable_now')+')'}</label>
    <label style="font-weight:400"><input type="radio" name="payment_method" value="instapay" style="width:auto" {'disabled' if not ip else ''}> {pay_label("instapay", lang)}{'' if ip else ' ('+t(lang,'unavailable_now')+')'}</label>
    {vf_html}{ip_html}
    <div id="msg"></div><br><button class="btn" id="submitBtn">{t(lang,"confirm_order")}</button></form>
    <script>const L={json.dumps(L, ensure_ascii=False)};const CUR='{cur}',LOC='{loc}',FREE_SHIP={threshold};</script>
    <script>
    function fmt(c){{let v=c/100;return (v%1?v.toFixed(2):v.toLocaleString(LOC))+' '+CUR}}
    let discount=0, appliedCoupon='';
    function summary(){{let c=getCart();let sub=c.reduce((s,i)=>s+i.price*i.qty,0);
      let sel=document.getElementById('gov');let fee=sel.selectedOptions[0]?.dataset.fee?+sel.selectedOptions[0].dataset.fee:0;
      let freeShip=FREE_SHIP>0&&(sub-discount)>=FREE_SHIP;if(freeShip)fee=0;
      document.getElementById('submitBtn').disabled=!c.length;
      document.getElementById('summary').innerHTML=c.length?c.map(i=>`${{escHtml(i.name)}} × ${{i.qty}} = ${{fmt(i.price*i.qty)}}`).join('<br>')+
      `<hr>${{L.subtotal}}: ${{fmt(sub)}}`+(discount?`<br>${{L.coupon_discount}} (${{appliedCoupon}}): −${{fmt(discount)}}`:'')+
      `<br>${{L.shipping}}: ${{freeShip?'مجاني 🎉':fmt(fee)}}`+(FREE_SHIP>0&&!freeShip?`<br><small>باقي ${{fmt(FREE_SHIP-(sub-discount))}} للشحن المجاني</small>`:'')+`<h3>${{L.total}}: ${{fmt(sub-discount+fee)}}</h3>`:L.cart_empty+' <a href="/">'+L.back_store+'</a>'}}
    document.getElementById('gov').addEventListener('change',summary);
    document.getElementById('couponBtn').addEventListener('click',async()=>{{
      let code=document.getElementById('coupon').value.trim();
      let sub=getCart().reduce((s,i)=>s+i.price*i.qty,0);
      let msg=document.getElementById('couponMsg');
      if(!code){{discount=0;appliedCoupon='';msg.innerHTML='';summary();return}}
      let cb=document.getElementById('couponBtn');cb.disabled=true;cb.classList.add('is-loading');
      let r;try{{r=await fetch('/api/coupons/check',{{method:'POST',headers:{{'Content-Type':'application/json'}},
        body:JSON.stringify({{code:code,subtotal_cents:sub}})}})}}catch(e){{r=null}}cb.disabled=false;cb.classList.remove('is-loading');
      let j=r?await r.json().catch(()=>({{}})):{{}};
      if(r&&r.ok){{discount=j.discount_cents;appliedCoupon=escHtml(j.code);
        msg.innerHTML='<span style="color:#166534;font-weight:700">'+L.coupon_applied+' '+fmt(discount)+'</span>';toast(L.coupon_applied)}}
      else{{discount=0;appliedCoupon='';msg.innerHTML='<span style="color:#991b1b;font-weight:700">'+escHtml(j.detail||L.coupon_bad)+'</span>'}}
      summary();}});
    document.querySelectorAll('input[name=payment_method]').forEach(r=>r.addEventListener('change',()=>{{
      let v=document.querySelector('input[name=payment_method]:checked').value;
      let a=document.getElementById('vfBox'),b=document.getElementById('ipBox');
      if(a)a.style.display=v==='vodafone'?'block':'none'; if(b)b.style.display=v==='instapay'?'block':'none';}}));
    let ap=document.getElementById('addrPick');
    if(ap)ap.addEventListener('change',()=>{{let o=ap.selectedOptions[0];if(!o||!o.value)return;
      let g=document.getElementById('gov');g.value=o.dataset.gov;
      document.querySelector('input[name=city]').value=o.dataset.city;
      document.querySelector('textarea[name=address]').value=o.dataset.address;
      if(o.dataset.phone)document.querySelector('input[name=phone]').value=o.dataset.phone;
      summary()}});
    refreshCart().then(summary);
    document.getElementById('f').addEventListener('submit',async e=>{{e.preventDefault();
      let btn=document.getElementById('submitBtn');if(btn.disabled)return;btn.disabled=true;btn.classList.add('is-loading');btn.setAttribute('aria-busy','true');
      let data=Object.fromEntries(new FormData(e.target));data.items=getCart().map(i=>({{product_id:i.id,variant_id:i.variant_id||0,qty:i.qty}}));
      data.idempotency_key=sessionStorage.getItem('order_idem')||(crypto.randomUUID?crypto.randomUUID():String(Date.now())+Math.random());
      sessionStorage.setItem('order_idem',data.idempotency_key);
      let r=await fetch('/api/orders',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(data)}});
      let j=await r.json().catch(()=>({{}}));
      if(r.ok){{setCart([]);sessionStorage.removeItem('order_idem');location.href='/order-success?order_no='+encodeURIComponent(j.order_no)}}
      else{{document.getElementById('msg').innerHTML='<div class="err">'+escHtml(j.detail||L.problem)+'</div>';btn.disabled=false;btn.classList.remove('is-loading');btn.removeAttribute('aria-busy')}}}});
    </script>"""
    return page(request, t(lang,"checkout"), body, store, user=user)

@app.get("/order-success")
def success(request: Request, order_no: str = "", code: str = ""):
    lang = lang_of(request)
    kind, val = parse_order_ref(order_no or code)
    label = ""
    with closing(db()) as c:
        store = setting(c, "store_name")
        if kind == "no":
            label = order_label(val)
        elif kind == "code":  # رابط قديم بالكود الطويل: اعرض الرقم القصير
            row = c.execute("SELECT order_no FROM orders WHERE code=?", (val,)).fetchone()
            if row: label = order_label(row["order_no"])
    num_html = f'<p>{t(lang,"order_code")}: <b dir="ltr">{esc(label)}</b></p>' if label else ""
    track_href = f"/track?order_no={label[1:]}" if label else "/track"
    return page(request, t(lang,"order_done"), f'<div class="ok"><h1>{t(lang,"order_done")}</h1>{num_html}<p>{t(lang,"keep_code")}</p><a class="btn" href="{track_href}">{t(lang,"track")}</a> <a class="btn btn2" href="/account">{t(lang,"account")}</a></div>', store, user=current_user(request))

@app.get("/track")
def track_page(request: Request, order_no: str = ""):
    lang = lang_of(request)
    user = current_user(request)
    if not user:  # التتبع من حساب صاحب الطلب بس، من غير رقم موبايل
        return RedirectResponse("/login?next=/track", status_code=303)
    kind, val = parse_order_ref(order_no)
    prefill = str(val) if kind == "no" else ""
    with closing(db()) as c:
        store = setting(c, "store_name")
        # طلبات صاحب الحساب بس، الأحدث أولًا، مع ملخص منتجات كل طلب
        my_orders = c.execute("""SELECT o.*, (SELECT GROUP_CONCAT(product_name || ' × ' || qty, '، ')
            FROM order_items WHERE order_id=o.id) items_summary
            FROM orders o WHERE o.user_id=? ORDER BY o.id DESC LIMIT 100""", (user["id"],)).fetchall()
    if my_orders:
        cards = "".join(f"""<a class="order-card" href="/track?order_no={o['order_no']}">
        <span class="order-card-top"><span class="order-card-no" dir="ltr">{esc(order_label(o['order_no']))}</span>
        <span class="status-pill st-{esc(o['status'])}">{esc(status_label(o['status'], lang))}</span></span>
        <span class="order-card-meta"><span>{t(lang,'order_date')}: {esc(o['created_at'][:10])}</span>
        <span>{t(lang,'total')}: <b>{money(o['total_cents'], lang)}</b></span></span>
        <span class="order-card-items">{esc(o['items_summary'] or '')}</span>
        <span class="order-card-go">{icon("track",18)}{t(lang,'track_btn')}</span></a>""" for o in my_orders)
        orders_html = (f'<section><h2>{t(lang,"your_orders")}</h2>'
                       f'<p class="muted">{t(lang,"your_orders_hint")}</p>'
                       f'<div class="order-list">{cards}</div></section>')
    else:
        orders_html = (f'<section><h2>{t(lang,"your_orders")}</h2><div class="box">'
                       + empty_state("box", t(lang,"empty_orders_title"), t(lang,"empty_orders_text"),
                                     t(lang,"shop_now"), "/") + '</div></section>')
    L = {k: t(lang, k) for k in ("status","order_code","coupon_discount","total","order_not_found","tl_new","tl_confirmed","tl_preparing","tl_shipped","tl_delivered","tl_cancelled")}
    cur = "EGP" if lang == "en" else "ج.م"
    body = f"""<h1>{t(lang,'track_title')}</h1><form id="f" class="box">
    <label>{t(lang,'order_code')}</label><input name="order_no" required inputmode="numeric" placeholder="{t(lang,'order_no_ph')}" value="{esc(prefill)}">
    <br><button class="btn">{t(lang,'track_btn')}</button><div id="msg" style="margin-top:12px"></div></form>
    {orders_html}
    <script>const L={json.dumps(L, ensure_ascii=False)};const CUR='{cur}';</script>""" + """
    <script>document.getElementById('f').addEventListener('submit',async e=>{e.preventDefault();
    let btn=e.target.querySelector('button');if(btn.disabled)return;btn.disabled=true;btn.classList.add('is-loading');btn.setAttribute('aria-busy','true');
    let data=Object.fromEntries(new FormData(e.target));
    let r=await fetch('/api/track',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
    let j=await r.json().catch(()=>({}));let m=document.getElementById('msg');
    if(r.ok){let steps=[['new',L.tl_new],['confirmed',L.tl_confirmed],['preparing',L.tl_preparing],['shipped',L.tl_shipped],['delivered',L.tl_delivered]];
      let idx=steps.findIndex(x=>x[0]===j.status);
      let tl=j.status==='cancelled'?'<div class="timeline"><div class="tl-step done"><span class="tl-dot">✕</span>'+L.tl_cancelled+'</div></div>'
        :'<div class="timeline">'+steps.map((x,i)=>'<div class="tl-step '+(i<=idx?'done':'')+'"><span class="tl-dot">'+(i<=idx?'✓':i+1)+'</span>'+x[1]+'</div>').join('')+'</div>';
      m.innerHTML='<div class="ok">'+L.order_code+': <b dir="ltr">#'+j.order_no+'</b><br>'+L.status+': <b>'+j.status_label+'</b>'+tl+
      (j.discount_cents?L.coupon_discount+': −'+(j.discount_cents/100)+' '+CUR+'<br>':'')+
      L.total+': '+(j.total_cents/100)+' '+CUR+'<br>'+
      j.items.map(i=>escHtml(i.product_name)+' × '+i.qty).join('<br>')+'</div>'}
    else m.innerHTML='<div class="err">'+escHtml(j.detail||L.order_not_found)+'</div>';btn.disabled=false;btn.classList.remove('is-loading');btn.removeAttribute('aria-busy');});
    if(document.querySelector('input[name=order_no]').value)document.getElementById('f').requestSubmit();</script>"""
    return page(request, t(lang,"track_title"), body, store, user=user)

def normalize_phone(raw):
    s = str(raw or "").strip()
    s = s.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    s = re.sub(r"[\s\-()]", "", s)
    if s.startswith("+20"): s = "0" + s[3:]
    elif s.startswith("0020"): s = "0" + s[4:]
    elif s.startswith("20") and len(s) == 12: s = "0" + s[2:]
    return s if re.fullmatch(r"01[0125]\d{8}", s) else None


# ---------- تنبيهات تيليجرام ----------
def telegram_order_text(order_no, name, phone, gov, city, address, notes, payment, lines, subtotal, shipping, total, discount=0, coupon_code=''):
    items = "\n".join(f"• {n} × {q} = {money(price*q)}" for _, n, price, q in lines)
    text = (f"🛒 طلب جديد في الخريصي\n"
            f"رقم الطلب: {order_label(order_no)}\n"
            f"العميل: {name}\nالموبايل: {phone}\n"
            f"العنوان: {gov} — {city} — {address}\n"
            f"المنتجات:\n{items}\n"
            f"المجموع: {money(subtotal)}" + (f" − خصم {money(discount)} ({coupon_code})" if discount else "") +
            f" + شحن {money(shipping)} = {money(total)}\n"
            f"الدفع: {PAYMENTS.get(payment, payment)}")
    if notes: text += f"\nملاحظات: {notes}"
    return text

def notify_telegram(text):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not token or not chat_id: return
    def _send():
        try:
            data = json.dumps({"chat_id": chat_id, "text": text}).encode()
            req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage",
                                         data=data, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=10) as r: r.read()
        except Exception as e:  # التنبيه لا يعطّل الطلب أبدًا
            print(f"telegram notify failed: {type(e).__name__}", flush=True)
    threading.Thread(target=_send, daemon=True).start()

@app.post("/api/coupons/check")
async def coupon_check(request: Request):
    lang = lang_of(request)
    user = current_user(request)
    if not user:
        return JSONResponse({"detail": t(lang,"err_login_first_short")}, status_code=401)
    if rate_limited(f"coupon:{user['id']}:{client_ip(request)}", 20):
        return JSONResponse({"detail": t(lang,"err_attempts")}, status_code=429)
    try: data = await request.json()
    except Exception: return JSONResponse({"detail": t(lang,"err_bad_data")}, status_code=400)
    try: subtotal = max(0, min(int(data.get("subtotal_cents") or 0), 10**12))
    except Exception: subtotal = 0
    with closing(db()) as c:
        cp, discount, err = validate_coupon(c, data.get("code", ""), subtotal, lang, user_id=user["id"])
    if err: return JSONResponse({"detail": err}, status_code=422)
    if not cp: return JSONResponse({"detail": t(lang,"err_coupon_write")}, status_code=422)
    return {"code": cp["code"], "discount_cents": discount}

@app.post("/api/cart/check")
async def cart_check(request: Request):
    """يحدّث السلة بأسعار ومخزون الـvariant الحاليين ويحذف غير المتاح."""
    lang = lang_of(request)
    try: data = await request.json()
    except Exception: return JSONResponse({"detail": t(lang,"err_bad_data")}, status_code=400)
    items_raw = data.get("items") or []
    if not isinstance(items_raw, list): return JSONResponse({"detail": t(lang,"err_cart_bad")}, status_code=422)
    wanted = {}
    for it in items_raw[:50]:
        try:
            pid, qty = int(it["product_id"]), int(it["qty"])
            vid = int(it.get("variant_id") or 0)
        except Exception: continue
        if qty > 0: wanted[(pid, vid)] = wanted.get((pid, vid), 0) + qty
    items = []
    with closing(db()) as c:
        for (pid, vid), qty in wanted.items():
            p = c.execute("SELECT * FROM products WHERE id=? AND published=1", (pid,)).fetchone()
            if not p: continue
            v = resolve_variant(c, p, vid)
            if not v or v["stock"] < 1: continue
            nm = p["name"] + (f" — {variant_label(v)}" if variant_label(v) else "")
            items.append({"id": pid, "variant_id": v["id"], "name": nm, "price": v["price_cents"],
                          "stock": v["stock"], "qty": min(qty, v["stock"])})
        c.commit()
    return {"items": items}

@app.post("/api/orders")
async def create_order(request: Request):
    lang = lang_of(request)
    user = current_user(request)
    if not user:
        return JSONResponse({"detail": t(lang,"err_login_first")}, status_code=401)
    if user["email"] and not user["email_verified"]:
        return JSONResponse({"detail": t(lang,"verify_first")}, status_code=403)
    try: data = await request.json()
    except Exception: return JSONResponse({"detail": t(lang,"err_bad_data")}, status_code=400)
    name = str(data.get("customer_name", "")).strip()
    phone = normalize_phone(data.get("phone", ""))
    gov = str(data.get("governorate", "")).strip()[:60]; city = str(data.get("city", "")).strip()[:100]
    address = str(data.get("address", "")).strip()[:300]; notes = str(data.get("notes", "")).strip()[:500]
    payment = str(data.get("payment_method", "cod")).strip()
    idem = re.sub(r"[^A-Za-z0-9-]", "", str(data.get("idempotency_key", "")))[:64]
    items_raw = data.get("items") or []
    if len(name) < 2 or len(name) > 100: return JSONResponse({"detail": t(lang,"err_name")}, status_code=422)
    if not phone: return JSONResponse({"detail": t(lang,"err_phone")}, status_code=422)
    if not gov or len(city) < 2 or len(address) < 5: return JSONResponse({"detail": t(lang,"err_address")}, status_code=422)
    if payment not in PAYMENTS: return JSONResponse({"detail": t(lang,"err_payment")}, status_code=422)
    with closing(db()) as c:
        if payment == "vodafone" and not setting(c, "vodafone_number"):
            return JSONResponse({"detail": t(lang,"err_vodafone_off")}, status_code=422)
        if payment == "instapay" and not setting(c, "instapay_number"):
            return JSONResponse({"detail": t(lang,"err_instapay_off")}, status_code=422)
    if not isinstance(items_raw, list) or not items_raw or len(items_raw) > 50:
        return JSONResponse({"detail": t(lang,"err_cart_empty")}, status_code=422)
    merged = {}
    for it in items_raw:
        if not isinstance(it, dict): return JSONResponse({"detail": t(lang,"err_cart_bad")}, status_code=422)
        pid, qty = it.get("product_id"), it.get("qty")
        vid = it.get("variant_id") or 0
        if type(pid) is not int or type(qty) is not int or type(vid) is not int:
            return JSONResponse({"detail": t(lang,"err_cart_bad")}, status_code=422)
        if qty < 1 or qty > 100: return JSONResponse({"detail": t(lang,"err_qty")}, status_code=422)
        merged[(pid, vid)] = merged.get((pid, vid), 0) + qty
        if merged[(pid, vid)] > 100: return JSONResponse({"detail": t(lang,"err_qty")}, status_code=422)
    with closing(db()) as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            if idem:
                prev = c.execute("SELECT code,order_no FROM orders WHERE user_id=? AND idempotency_key=?",
                                 (user["id"], idem)).fetchone()
                if prev:
                    c.rollback()
                    return JSONResponse({"code": prev["code"], "order_no": prev["order_no"], "duplicate": True})
            g = c.execute("SELECT fee_cents FROM governorates WHERE name=? AND active=1", (gov,)).fetchone()
            if not g: c.rollback(); return JSONResponse({"detail": t(lang,"err_gov")}, status_code=422)
            subtotal, lines, order_lines = 0, [], []
            for (pid, vid), qty in merged.items():
                p = c.execute("SELECT * FROM products WHERE id=? AND published=1", (pid,)).fetchone()
                if not p: c.rollback(); return JSONResponse({"detail": t(lang,"err_product_unavailable")}, status_code=422)
                v = resolve_variant(c, p, vid)
                if not v: c.rollback(); return JSONResponse({"detail": t(lang,"err_product_unavailable")}, status_code=422)
                cur = c.execute("UPDATE product_variants SET stock=stock-? WHERE id=? AND stock>=?",
                                (qty, v["id"], qty))
                if cur.rowcount != 1:
                    c.rollback(); return JSONResponse({"detail": t(lang,"err_stock", name=p["name"])}, status_code=409)
                sync_product_aggregate(c, pid)
                subtotal += v["price_cents"] * qty
                lbl = variant_label(v)
                disp = p["name"] + (f" — {lbl}" if lbl else "")
                lines.append((pid, disp, v["price_cents"], qty))
                order_lines.append((pid, p["name"], v["price_cents"], qty, v["id"], lbl))
            shipping = g[0]
            coupon_code = str(data.get("coupon_code", "")).strip().upper()[:40]
            cp, discount, cerr = validate_coupon(c, coupon_code, subtotal, lang, user_id=user["id"])
            if cerr: c.rollback(); return JSONResponse({"detail": cerr}, status_code=422)
            if cp:
                cur = c.execute("""UPDATE coupons SET used_count=used_count+1 WHERE id=? AND active=1
                    AND (max_uses=0 OR used_count<max_uses)""", (cp["id"],))
                if cur.rowcount != 1:
                    c.rollback(); return JSONResponse({"detail": t(lang,"err_coupon_used")}, status_code=409)
            else:
                discount, coupon_code = 0, ""
            coupon_id = cp["id"] if cp else None
            _threshold = free_shipping_threshold(c)
            if _threshold and (subtotal - discount) >= _threshold:
                shipping = 0
            total = max(0, subtotal - discount) + shipping
            # الرقم العام التالي داخل نفس BEGIN IMMEDIATE: طلبان في نفس اللحظة
            # ما ياخدوش نفس الرقم، والملغي رقمه لا يُعاد استخدامه
            order_no = c.execute("SELECT COALESCE(MAX(order_no),0)+1 FROM orders").fetchone()[0]
            for _ in range(10):
                code = "ORD-" + datetime.now().strftime("%y%m%d") + "-" + secrets.token_hex(3).upper()
                try:
                    cur = c.execute("""INSERT INTO orders(code,order_no,customer_name,phone,governorate,city,address,notes,payment_method,
                        subtotal_cents,shipping_cents,total_cents,status,created_at,user_id,discount_cents,coupon_code,idempotency_key,coupon_id)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,'new',?,?,?,?,?,?)""",
                        (code, order_no, name, phone, gov, city, address, notes[:500], payment, subtotal, shipping, total,
                         datetime.now(timezone.utc).isoformat(), user["id"], discount, coupon_code, idem, coupon_id))
                    break
                except sqlite3.IntegrityError:
                    if idem:
                        prev = c.execute("SELECT code,order_no FROM orders WHERE user_id=? AND idempotency_key=?",
                                         (user["id"], idem)).fetchone()
                        if prev:
                            c.rollback()
                            return JSONResponse({"code": prev["code"], "order_no": prev["order_no"], "duplicate": True})
                    order_no = c.execute("SELECT COALESCE(MAX(order_no),0)+1 FROM orders").fetchone()[0]
                    continue
            else:
                c.rollback(); return JSONResponse({"detail": t(lang,"err_order_code")}, status_code=500)
            oid = cur.lastrowid
            c.executemany("""INSERT INTO order_items(order_id,product_id,product_name,unit_price_cents,qty,variant_id,variant_label)
                             VALUES(?,?,?,?,?,?,?)""",
                          [(oid, *l) for l in order_lines])
            c.execute("UPDATE users SET governorate=?,city=?,address=? WHERE id=?",
                      (gov, city, address, user["id"]))
            if str(data.get("save_address", "")) in ("1", "true", "on"):
                label = str(data.get("address_label", "")).strip()[:60] or "العنوان الأساسي"
                exists = c.execute("""SELECT 1 FROM addresses WHERE user_id=? AND governorate=?
                    AND city=? AND address=?""", (user["id"], gov, city, address)).fetchone()
                if not exists:
                    c.execute("""INSERT INTO addresses(user_id,label,governorate,city,address,phone,created_at)
                        VALUES(?,?,?,?,?,?,?)""", (user["id"], label, gov, city, address, phone,
                        datetime.now(timezone.utc).isoformat()))
            c.commit()
        except Exception:
            c.rollback(); raise
    _tg_text = telegram_order_text(order_no, name, phone, gov, city, address, notes[:500],
                                        payment, lines, subtotal, shipping, total, discount, coupon_code)
    notify_telegram(_tg_text)
    try:
        with closing(db()) as c:
            _admin_tg = paired_admin_id(c)
        if _admin_tg:
            telegram_send(_admin_tg, _tg_text, reply_markup=order_keyboard("new", order_no))
    except Exception:
        pass
    email_order_to_customer(user, lang, order_no, name, gov, city, address, payment, lines,
                            subtotal, discount, coupon_code, shipping, total)
    return {"code": code, "order_no": order_no, "subtotal_cents": subtotal, "discount_cents": discount, "coupon_code": coupon_code,
            "shipping_cents": shipping, "total_cents": total, "status": "new"}

@app.post("/api/track")
async def track(request: Request):
    lang = lang_of(request)
    try: data = await request.json()
    except Exception: return JSONResponse({"detail": t(lang,"err_bad_data")}, status_code=400)
    user = current_user(request)
    if not user:
        return JSONResponse({"detail": t(lang,"err_login_first_short")}, status_code=401)
    raw_ref = data.get("order_no", data.get("code", ""))
    if raw_ref in ("", None): return JSONResponse({"detail": t(lang,"err_track_data")}, status_code=422)
    if rate_limited(f"track:{user['id']}:{client_ip(request)}", 20):
        return JSONResponse({"detail": t(lang,"err_attempts")}, status_code=429)
    kind, val = parse_order_ref(raw_ref)
    with closing(db()) as c:
        o = None
        if kind == "no":
            o = c.execute("SELECT * FROM orders WHERE order_no=?", (val,)).fetchone()
        elif kind == "code":  # الكود الطويل القديم بنفس شرط الملكية
            o = c.execute("SELECT * FROM orders WHERE code=?", (val,)).fetchone()
        if not o: return JSONResponse({"detail": t(lang,"order_not_found")}, status_code=404)
        if o["user_id"] != user["id"]:  # موجود بس بتاع عميل تاني: رسالة واضحة من غير أي تفاصيل
            return JSONResponse({"detail": t(lang,"order_not_yours")}, status_code=403)
        items = [{"product_name": r["product_name"] + (f" — {r['variant_label']}" if r["variant_label"] else ""),
                  "qty": r["qty"], "unit_price_cents": r["unit_price_cents"], "variant_label": r["variant_label"]}
                 for r in c.execute("SELECT product_name,qty,unit_price_cents,variant_label FROM order_items WHERE order_id=?", (o["id"],))]
    return {"order_no": o["order_no"], "status": o["status"], "status_label": status_label(o["status"], lang),
            "subtotal_cents": o["subtotal_cents"], "discount_cents": o["discount_cents"],
            "coupon_code": o["coupon_code"], "total_cents": o["total_cents"],
            "shipping_cents": o["shipping_cents"], "items": items}


# ---------- صفحات حساب العميل ----------
def _auth_page(request, title, body):
    with closing(db()) as c: store = setting(c, "store_name")
    resp = page(request, title, body, store, user=current_user(request))
    anon_csrf(request, resp)
    return resp

def _csrf_cookie(resp, token):
    resp.set_cookie("csrf_token", token, httponly=True, samesite="lax",
                    secure=os.environ.get("COOKIE_SECURE", "") == "1", max_age=60*60*12)
    return resp

@app.get("/register")
def register_page(request: Request, next: str = "/", error: str = ""):
    lang = lang_of(request)
    if current_user(request): return RedirectResponse(safe_next(next), status_code=303)
    token = request.cookies.get("csrf_token") or secrets.token_hex(16)
    msg = f'<div class="err">{esc(error)}</div>' if error else ""
    if dev_code_enabled():
        msg += '<div class="ok">وضع تطوير محلي: رمز التحقق هيظهر في صفحة التأكيد بدل الإيميل.</div>'
    elif not smtp_configured():
        msg += f'<div class="err">{t(lang,"email_not_active")}</div>'
    body = f"""<h1>{t(lang,'create_account')}</h1>{msg}
    <form method="post" action="/register" class="box">
    <input type="hidden" name="csrf" value="{token}"><input type="hidden" name="next" value="{esc(safe_next(next))}">
    <label>{t(lang,'full_name')} *</label><input name="name" required minlength="2" maxlength="100" autocomplete="name">
    <label>{t(lang,'mobile')} *</label><input name="phone" required inputmode="tel" placeholder="01xxxxxxxxx" autocomplete="tel">
    <label>{t(lang,'email')} *</label><input name="email" type="email" required maxlength="254" placeholder="name@example.com" autocomplete="email" dir="ltr">
    <label>{t(lang,'password_min')} *</label>{pw_field(lang, 'name="password" required minlength="8" autocomplete="new-password"')}
    <label>{t(lang,'password_confirm')} *</label>{pw_field(lang, 'name="password2" required minlength="8" autocomplete="new-password"')}
    <br><button class="btn">{t(lang,'create_account')}</button>
    <p class="muted">{t(lang,'have_account')} <a href="/login?next={quote(safe_next(next))}">{t(lang,'login')}</a></p></form>"""
    return _csrf_cookie(_auth_page(request, t(lang,"register"), body), token)

@app.post("/register")
def register(request: Request, csrf: str = Form(""), next: str = Form("/"), name: str = Form(...),
             phone: str = Form(...), email: str = Form(...),
             password: str = Form(...), password2: str = Form(...)):
    lang = lang_of(request)
    def fail(key):
        return RedirectResponse(f"/register?next={quote(safe_next(next))}&error={quote(t(lang,key))}", status_code=303)
    if not check_anon_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    if rate_limited(f"register:{client_ip(request)}", 20, 3600): return fail("err_attempts")
    name = name.strip()[:100]; phone_n = normalize_phone(phone); email_n = normalize_email(email)
    if len(name) < 2: return fail("err_name")
    if not phone_n: return fail("err_phone")
    if not email_n: return fail("err_email")
    if len(password) < 8 or len(password) > 128: return fail("err_password_len")
    if password != password2: return fail("err_password_match")
    with closing(db()) as c:
        existing = c.execute("SELECT * FROM users WHERE phone=? OR email=?", (phone_n, email_n)).fetchone()
        if existing:
            # حساب غير مؤكد بنفس البيانات: أكمل التأكيد بدل إنشاء مكرر
            if existing["phone"] == phone_n and existing["email"] == email_n and not existing["email_verified"]:
                uid = existing["id"]
            elif existing["phone"] == phone_n:
                return fail("err_phone_taken")
            else:
                return fail("err_email_taken")
        else:
            try:
                cur = c.execute("""INSERT INTO users(name,phone,email,email_verified,lang,password_hash,created_at)
                                   VALUES(?,?,?,0,?,?,?)""",
                                (name, phone_n, email_n, lang, hash_password(password),
                                 datetime.now(timezone.utc).isoformat()))
                c.commit(); uid = cur.lastrowid
            except sqlite3.IntegrityError:
                c.rollback(); return fail("err_email_taken")
    ok, err = create_and_send_code(uid, email_n, "verify", lang)
    warn = "" if ok else f"&error={quote(t(lang,err))}"
    return RedirectResponse(f"/verify-email?email={quote(email_n)}&next={quote(safe_next(next))}{warn}",
                            status_code=303)

@app.get("/verify-email")
def verify_email_page(request: Request, email: str = "", next: str = "/", error: str = "", msg: str = ""):
    lang = lang_of(request)
    token = request.cookies.get("csrf_token") or secrets.token_hex(16)
    note = (f'<div class="err">{esc(error)}</div>' if error else "") + \
           (f'<div class="ok">{esc(msg)}</div>' if msg else "")
    if dev_code_enabled():
        _dc = DEV_CODES.get((email, "verify"), "")
        note += ('<div class="ok">وضع تطوير محلي (DEV_EMAIL_CODE): رمز التحقق هو '
                 f'<b dir="ltr">{esc(_dc)}</b> — لا تفعّل الوضع ده عند النشر.</div>' if _dc else
                 '<div class="ok">وضع تطوير محلي مفعّل.</div>')
    elif not smtp_configured():
        note += f'<div class="err">{t(lang,"email_not_active")}</div>'
    body = f"""<h1>{t(lang,'verify_title')}</h1>{note}
    <form method="post" action="/verify-email" class="box">
    <input type="hidden" name="csrf" value="{token}"><input type="hidden" name="next" value="{esc(safe_next(next))}">
    <p>{t(lang,'verify_text')}</p>
    <label>{t(lang,'email')} *</label><input name="email" type="email" required value="{esc(email)}" dir="ltr" autocomplete="email">
    <label>{t(lang,'code')} *</label><input name="code" required inputmode="numeric" maxlength="6" pattern="[0-9]{{6}}" dir="ltr" autocomplete="one-time-code">
    <br><button class="btn">{t(lang,'verify_btn')}</button></form>
    <form method="post" action="/verify-email/resend" class="box">
    <input type="hidden" name="csrf" value="{token}"><input type="hidden" name="next" value="{esc(safe_next(next))}">
    <input type="hidden" name="email" value="{esc(email)}">
    <button class="btn btn2">{t(lang,'resend')}</button></form>"""
    return _csrf_cookie(_auth_page(request, t(lang,"verify_title"), body), token)

@app.post("/verify-email")
def verify_email(request: Request, csrf: str = Form(""), next: str = Form("/"),
                 email: str = Form(...), code: str = Form(...)):
    lang = lang_of(request)
    if not check_anon_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    email_n = normalize_email(email) or ""
    with closing(db()) as c:
        u = c.execute("SELECT * FROM users WHERE email=? OR pending_email=?",
                      (email_n, email_n)).fetchone() if email_n else None
    def fail(key):
        return RedirectResponse(f"/verify-email?email={quote(email_n)}&next={quote(safe_next(next))}&error={quote(t(lang,key))}",
                                status_code=303)
    if not u: return fail("err_code")
    ok, err = verify_email_code(u["id"], "verify", code)
    if not ok: return fail(err)
    with closing(db()) as c:
        try:
            if u["pending_email"] and u["pending_email"] == email_n:
                c.execute("UPDATE users SET email=?,pending_email='',email_verified=1,lang=? WHERE id=?",
                          (email_n, lang, u["id"]))
            else:
                c.execute("UPDATE users SET email_verified=1,lang=? WHERE id=?", (lang, u["id"]))
            c.commit()
        except sqlite3.IntegrityError:
            c.rollback(); return fail("err_email_taken")
    resp = RedirectResponse(safe_next(next), status_code=303)
    set_customer_cookie(resp, u["id"], u["session_version"] if "session_version" in u.keys() else 0)
    return resp

@app.post("/verify-email/resend")
def verify_email_resend(request: Request, csrf: str = Form(""), next: str = Form("/"),
                        email: str = Form("")):
    lang = lang_of(request)
    if not check_anon_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    email_n = normalize_email(email) or ""
    # رد موحّد: لا نكشف هل الإيميل مسجل أم لا
    if not smtp_configured() and not dev_code_enabled():
        return RedirectResponse(f"/verify-email?email={quote(email_n)}&next={quote(safe_next(next))}&error={quote(t(lang,'email_not_active'))}",
                                status_code=303)
    with closing(db()) as c:
        u = c.execute("SELECT * FROM users WHERE email=? OR pending_email=?",
                      (email_n, email_n)).fetchone() if email_n else None
    if u and not (u["email"] == email_n and u["email_verified"]):
        create_and_send_code(u["id"], email_n, "verify", lang)
    return RedirectResponse(f"/verify-email?email={quote(email_n)}&next={quote(safe_next(next))}&msg={quote(t(lang,'resend_sent'))}",
                            status_code=303)

@app.get("/login")
def login_customer_page(request: Request, next: str = "/", error: str = ""):
    lang = lang_of(request)
    if current_user(request): return RedirectResponse(safe_next(next), status_code=303)
    token = request.cookies.get("csrf_token") or secrets.token_hex(16)
    msg = f'<div class="err">{esc(error)}</div>' if error else ""
    body = f"""<h1>{t(lang,'login')}</h1>{msg}
    <form method="post" action="/login" class="box">
    <input type="hidden" name="csrf" value="{token}"><input type="hidden" name="next" value="{esc(safe_next(next))}">
    <label>{t(lang,'login_id')} *</label><input name="identifier" required placeholder="name@example.com / 01xxxxxxxxx" autocomplete="username">
    <label>{t(lang,'password')} *</label>{pw_field(lang, 'name="password" required autocomplete="current-password"')}
    <br><button class="btn">{t(lang,'enter')}</button>
    <p class="muted"><a href="/forgot-password">{t(lang,'forgot')}</a></p>
    <p class="muted">{t(lang,'no_account')} <a href="/register?next={quote(safe_next(next))}">{t(lang,'register')}</a></p></form>"""
    return _csrf_cookie(_auth_page(request, t(lang,"login"), body), token)

@app.post("/login")
def login_customer(request: Request, csrf: str = Form(""), next: str = Form("/"),
                   identifier: str = Form(""), phone: str = Form(""), password: str = Form(...)):
    lang = lang_of(request)
    def fail(key):
        return RedirectResponse(f"/login?next={quote(safe_next(next))}&error={quote(t(lang,key))}", status_code=303)
    if not check_anon_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    ident = (identifier or phone).strip()
    email_n = normalize_email(ident)
    phone_n = normalize_phone(ident) if not email_n else None
    key = f"{request.client.host if request.client else '?'}:{(email_n or phone_n or ident).lower()}"
    now = time.time()
    attempts = [x for x in _customer_login_attempts.get(key, []) if now - x < 600]
    if len(attempts) >= 10: return fail("err_attempts")
    with closing(db()) as c:
        if email_n:
            u = c.execute("SELECT * FROM users WHERE email=?", (email_n,)).fetchone()
        elif phone_n:
            u = c.execute("SELECT * FROM users WHERE phone=?", (phone_n,)).fetchone()
        else:
            u = None
    if len(password) > 128:
        attempts.append(now); _customer_login_attempts[key] = attempts
        return fail("err_login")
    if not u:
        verify_password(password, "pbkdf2$" + "00" * 16 + "$" + "00" * 32)
    if not u or not verify_password(password, u["password_hash"]):
        attempts.append(now); _customer_login_attempts[key] = attempts
        return fail("err_login")
    _customer_login_attempts.pop(key, None)
    if u["email"] and not u["email_verified"]:
        create_and_send_code(u["id"], u["email"], "verify", lang)
        return RedirectResponse(f"/verify-email?email={quote(u['email'])}&next={quote(safe_next(next))}&error={quote(t(lang,'verify_first'))}",
                                status_code=303)
    with closing(db()) as c:
        c.execute("UPDATE users SET lang=? WHERE id=?", (lang, u["id"])); c.commit()
    resp = RedirectResponse(safe_next(next), status_code=303)
    set_customer_cookie(resp, u["id"], u["session_version"] if "session_version" in u.keys() else 0)
    return resp

@app.get("/forgot-password")
def forgot_page(request: Request, error: str = "", msg: str = ""):
    lang = lang_of(request)
    token = request.cookies.get("csrf_token") or secrets.token_hex(16)
    note = (f'<div class="err">{esc(error)}</div>' if error else "") + \
           (f'<div class="ok">{esc(msg)}</div>' if msg else "")
    if not smtp_configured():
        note += f'<div class="err">{t(lang,"email_not_active")}</div>'
    body = f"""<h1>{t(lang,'forgot_title')}</h1>{note}
    <form method="post" action="/forgot-password" class="box">
    <input type="hidden" name="csrf" value="{token}">
    <p>{t(lang,'forgot_text')}</p>
    <label>{t(lang,'email')} *</label><input name="email" type="email" required dir="ltr" autocomplete="email">
    <br><button class="btn">{t(lang,'send_code')}</button>
    <p class="muted"><a href="/login">{t(lang,'login')}</a></p></form>"""
    return _csrf_cookie(_auth_page(request, t(lang,"forgot_title"), body), token)

@app.post("/forgot-password")
def forgot_submit(request: Request, csrf: str = Form(""), email: str = Form(...)):
    lang = lang_of(request)
    if not check_anon_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    email_n = normalize_email(email) or ""
    if not smtp_configured():
        return RedirectResponse(f"/forgot-password?error={quote(t(lang,'email_not_active'))}", status_code=303)
    with closing(db()) as c:
        u = c.execute("SELECT * FROM users WHERE email=? AND email_verified=1",
                      (email_n,)).fetchone() if email_n else None
    if u:
        create_and_send_code(u["id"], email_n, "reset", lang)
    # رد موحّد دائمًا حتى لا يتسرب وجود الحساب
    return RedirectResponse(f"/reset-password?email={quote(email_n)}&msg={quote(t(lang,'forgot_sent'))}",
                            status_code=303)

@app.get("/reset-password")
def reset_page(request: Request, email: str = "", error: str = "", msg: str = ""):
    lang = lang_of(request)
    token = request.cookies.get("csrf_token") or secrets.token_hex(16)
    note = (f'<div class="err">{esc(error)}</div>' if error else "") + \
           (f'<div class="ok">{esc(msg)}</div>' if msg else "")
    body = f"""<h1>{t(lang,'reset_title')}</h1>{note}
    <form method="post" action="/reset-password" class="box">
    <input type="hidden" name="csrf" value="{token}">
    <label>{t(lang,'email')} *</label><input name="email" type="email" required value="{esc(email)}" dir="ltr" autocomplete="email">
    <label>{t(lang,'code')} *</label><input name="code" required inputmode="numeric" maxlength="6" pattern="[0-9]{{6}}" dir="ltr" autocomplete="one-time-code">
    <label>{t(lang,'new_password')} *</label>{pw_field(lang, 'name="password" required minlength="8" autocomplete="new-password"')}
    <label>{t(lang,'password_confirm')} *</label>{pw_field(lang, 'name="password2" required minlength="8" autocomplete="new-password"')}
    <br><button class="btn">{t(lang,'save_password')}</button></form>"""
    return _csrf_cookie(_auth_page(request, t(lang,"reset_title"), body), token)

@app.post("/reset-password")
def reset_submit(request: Request, csrf: str = Form(""), email: str = Form(...),
                 code: str = Form(...), password: str = Form(...), password2: str = Form(...)):
    lang = lang_of(request)
    if not check_anon_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    email_n = normalize_email(email) or ""
    def fail(key):
        return RedirectResponse(f"/reset-password?email={quote(email_n)}&error={quote(t(lang,key))}", status_code=303)
    if len(password) < 8 or len(password) > 128: return fail("err_password_len")
    if password != password2: return fail("err_password_match")
    with closing(db()) as c:
        u = c.execute("SELECT * FROM users WHERE email=? AND email_verified=1",
                      (email_n,)).fetchone() if email_n else None
    if not u: return fail("err_code")
    ok, err = verify_email_code(u["id"], "reset", code)
    if not ok: return fail(err)
    with closing(db()) as c:
        c.execute("UPDATE users SET password_hash=?,session_version=session_version+1 WHERE id=?", (hash_password(password), u["id"]))
        c.execute("DELETE FROM email_codes WHERE user_id=?", (u["id"],))
        c.commit()
    return RedirectResponse(f"/login?error={quote(t(lang,'msg_password_changed'))}", status_code=303)

@app.post("/logout")
def logout_customer(request: Request, csrf: str = Form("")):
    if not check_anon_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    resp = RedirectResponse("/", status_code=303)
    resp.delete_cookie("customer_session")
    return resp

@app.get("/account")
def account_page(request: Request, msg: str = ""):
    lang = lang_of(request)
    user = current_user(request)
    if not user: return RedirectResponse("/login?next=/account", status_code=303)
    token = request.cookies.get("csrf_token") or secrets.token_hex(16)
    with closing(db()) as c:
        store = setting(c, "store_name")
        orders = c.execute("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 100", (user["id"],)).fetchall()
        my_addresses = c.execute("SELECT * FROM addresses WHERE user_id=? ORDER BY id", (user["id"],)).fetchall()
        reviewable = c.execute("""SELECT oi.product_id, oi.product_name, o.order_no, o.id order_id
            FROM orders o JOIN order_items oi ON oi.order_id=o.id
            JOIN products p ON p.id=oi.product_id AND p.published=1
            WHERE o.user_id=? AND o.status='delivered' AND oi.product_id IS NOT NULL
            AND NOT EXISTS (SELECT 1 FROM reviews r WHERE r.user_id=o.user_id
                            AND r.product_id=oi.product_id AND r.order_id=o.id)
            GROUP BY oi.product_id, o.id ORDER BY o.id DESC""", (user["id"],)).fetchall()
    trs = "".join(f"""<tr><td><a href="/account/orders/{o['id']}" dir="ltr">{esc(order_label(o['order_no']))}</a></td>
        <td>{esc(o['created_at'][:10])}</td><td>{money(o['total_cents'])}</td>
        <td>{esc(status_label(o['status'], lang))}</td>
        <td><a class="btn" href="/track?order_no={o['order_no']}">{t(lang,'track_btn')}</a>
        <button class="btn btn2" onclick="reorder({o['id']})">{t(lang,'reorder')}</button></td></tr>""" for o in orders)
    orders_html = (f'<div class="box"><table><tr><th>{t(lang,"order_code")}</th><th>{t(lang,"order_date")}</th><th>{t(lang,"total")}</th><th>{t(lang,"status")}</th><th></th></tr>{trs}</table></div>'
                   if orders else '<div class="box">'+empty_state("box", t(lang,"empty_orders_title"), t(lang,"empty_orders_text"), t(lang,"see_products"), "/")+'</div>')
    orders_html += f"""<script>const REORDER_OK={json.dumps(t(lang,'toast_reorder'), ensure_ascii=False)};
    const REORDER_BAD={json.dumps(t(lang,'reorder_unavailable'), ensure_ascii=False)};</script>""" + """<script>
    async function reorder(oid){let r=await fetch('/api/account/orders/'+oid+'/reorder',{method:'POST'});
      let j=await r.json().catch(()=>({}));
      if(r.ok&&j.items&&j.items.length){let c=getCart();
        j.items.forEach(i=>{let f=c.find(x=>x.id===i.id);
          if(f){f.qty=Math.min(i.stock,f.qty+i.qty);f.price=i.price;f.name=i.name;f.stock=i.stock}
          else c.push(i)});
        setCart(c);toast(REORDER_OK);setTimeout(()=>location.href='/cart',700)}
      else toast(j.detail||REORDER_BAD)}
    </script>"""
    note = f'<div class="ok">{esc(msg)}</div>' if msg else ""
    gov_opts = "".join(f'<option value="{esc(g)}" {"selected" if user["governorate"]==g else ""}>{esc(gov_label(g, lang))}</option>' for g in GOVERNORATES)
    if user["email"] and user["email_verified"]:
        email_html = f"""<div class="box"><h2>{t(lang,'email_section')}</h2>
        <span dir="ltr">{esc(user['email'])}</span> — <b style="color:#166534">{t(lang,'email_verified')}</b>
        <form method="post" action="/account/email">
        <input type="hidden" name="csrf" value="{token}">
        <label>{t(lang,'change_email')}</label><input name="email" type="email" dir="ltr" placeholder="name@example.com">
        <br><button class="btn btn2">{t(lang,'save_email')}</button></form></div>"""
    else:
        pending = user["pending_email"] or user["email"] or ""
        email_html = f"""<div class="box"><h2>{t(lang,'email_section')}</h2>
        <p>{t(lang,'add_email')}</p>
        <form method="post" action="/account/email">
        <input type="hidden" name="csrf" value="{token}">
        <label>{t(lang,'email')}</label><input name="email" type="email" required dir="ltr" value="{esc(pending)}" placeholder="name@example.com">
        <br><button class="btn">{t(lang,'save_email')}</button></form></div>"""
    body = f"""<h1>{t(lang,'account')}</h1>{note}
    <div class="box">{t(lang,'name_label')}: <b>{esc(user['name'])}</b><br>{t(lang,'mobile_plain')}: <span dir="ltr">{esc(user['phone'])}</span></div>
    {email_html}
    <h2>{t(lang,'my_orders')}</h2>{orders_html}
    <section class="box" id="rate-purchases"><h2>{icon("star",24)} {t(lang,'rate_purchases')}</h2>
    {('<p class="muted">'+t(lang,'rate_purchases_text')+'</p>'+''.join(
        f'<p><a class="btn btn2" href="/product/{r["product_id"]}#reviews">{icon("star",18)} {t(lang,"write_review")}: {esc(r["product_name"])} <span dir="ltr">{esc(order_label(r["order_no"]))}</span></a></p>'
        for r in reviewable)) if reviewable else '<p class="muted">'+t(lang,'rate_purchases_none')+'</p>'}
    <p><a href="/reviews">{t(lang,'all_reviews')}</a></p></section>
    <div class="box"><h2>{t(lang,'my_addresses')}</h2>
    {''.join(f'''<div class="addr-card"><b>{esc(a['label'] or t(lang,'default_address'))}</b><br>
      {esc(gov_label(a['governorate'], lang))} — {esc(a['city'])} — {esc(a['address'])}
      {('<br><span dir="ltr">'+esc(a['phone'])+'</span>') if a['phone'] else ''}
      <form method="post" action="/account/addresses/{a['id']}/delete" style="margin-top:8px">
      <input type="hidden" name="csrf" value="{token}">
      <button class="btn btn-sm btn-danger">{t(lang,'delete')}</button></form></div>''' for a in my_addresses)}
    <form method="post" action="/account/addresses">
    <input type="hidden" name="csrf" value="{token}">
    <h3>{t(lang,'add_address')}</h3>
    <label>{t(lang,'address_name')}</label><input name="label" maxlength="60">
    <label>{t(lang,'governorate')}</label><select name="governorate" required><option value="">{t(lang,'choose_gov')}</option>{gov_opts}</select>
    <label>{t(lang,'city')}</label><input name="city" required maxlength="100">
    <label>{t(lang,'address')}</label><textarea name="address" required maxlength="300"></textarea>
    <label>{t(lang,'mobile_plain')}</label><input name="phone" inputmode="tel" placeholder="01xxxxxxxxx">
    <br><button class="btn">{t(lang,'add_address')}</button></form></div>
    <form method="post" action="/account/address" class="box">
    <input type="hidden" name="csrf" value="{token}">
    <h2>{t(lang,'saved_address')}</h2>
    <label>{t(lang,'governorate')}</label><select name="governorate"><option value="">{t(lang,'choose_gov')}</option>{gov_opts}</select>
    <label>{t(lang,'city')}</label><input name="city" maxlength="100" value="{esc(user['city'])}">
    <label>{t(lang,'address')}</label><textarea name="address" maxlength="300">{esc(user['address'])}</textarea>
    <br><button class="btn">{t(lang,'save_address')}</button></form>
    <form method="post" action="/account/password" class="box">
    <input type="hidden" name="csrf" value="{token}">
    <h2>{t(lang,'change_password')}</h2>
    <label>{t(lang,'current_password')}</label>{pw_field(lang, 'name="current" required autocomplete="current-password"')}
    <label>{t(lang,'new_password')}</label>{pw_field(lang, 'name="new" required minlength="8" autocomplete="new-password"')}
    <br><button class="btn">{t(lang,'save_password')}</button></form>
    <form method="post" action="/logout"><input type="hidden" name="csrf" value="{token}">
    <button class="btn btn2">{t(lang,'logout')}</button></form>"""
    resp = page(request, t(lang,"account"), body, store, user=user)
    resp.set_cookie("csrf_token", token, httponly=True, samesite="lax",
                    secure=os.environ.get("COOKIE_SECURE", "") == "1", max_age=60*60*12)
    return resp

@app.get("/account/orders/{oid}")
def account_order_detail(request: Request, oid: int):
    lang = lang_of(request)
    user = current_user(request)
    if not user: return RedirectResponse("/login?next=/account", status_code=303)
    with closing(db()) as c:
        store = setting(c, "store_name")
        o = c.execute("SELECT * FROM orders WHERE id=? AND user_id=?", (oid, user["id"])).fetchone()
        if not o: return HTMLResponse(t(lang,"not_found"), status_code=404)
        items = c.execute("SELECT * FROM order_items WHERE order_id=?", (oid,)).fetchall()
        my_returns = c.execute("SELECT * FROM return_requests WHERE order_id=? AND user_id=? ORDER BY id DESC",
                               (oid, user["id"])).fetchall()
    token = request.cookies.get("csrf_token", "") or secrets.token_hex(16)
    rows = "".join(f"<tr><td>{esc(i['product_name'])}</td><td>{i['qty']}</td><td>{money(i['unit_price_cents'], lang)}</td><td>{money(i['unit_price_cents']*i['qty'], lang)}</td></tr>" for i in items)
    discount_html = f"{t(lang,'coupon_discount')} ({esc(o['coupon_code'])}): −{money(o['discount_cents'], lang)}<br>" if o['discount_cents'] else ""
    body = f"""<h1>{t(lang,'order')} <span dir="ltr">{esc(order_label(o['order_no']))}</span></h1><div class="box">
    {status_timeline(o['status'], lang)}
    {t(lang,'status')}: <b>{esc(status_label(o['status'], lang))}</b><br>
    {t(lang,'address_label')}: {esc(gov_label(o['governorate'], lang))} — {esc(o['city'])} — {esc(o['address'])}<br>
    {t(lang,'payment_label')}: {esc(pay_label(o['payment_method'], lang))}<br>
    {t(lang,'subtotal')}: {money(o['subtotal_cents'], lang)}<br>{discount_html}{t(lang,'shipping')}: {money(o['shipping_cents'], lang)}<br>
    {t(lang,'total')}: <b>{money(o['total_cents'], lang)}</b>
    <table><tr><th>{t(lang,'product')}</th><th>{t(lang,'qty')}</th><th>{t(lang,'price')}</th><th>{t(lang,'total')}</th></tr>{rows}</table></div>
    <a class="btn" href="/track?order_no={o['order_no']}">{t(lang,'track_btn')}</a>
    <button class="btn btn2" onclick="reorder({o['id']})">{t(lang,'reorder')}</button>
    <a class="btn btn2" href="/account/orders/{o['id']}/invoice">{t(lang,'invoice')}</a>
    <a class="btn btn2" href="/account">{t(lang,'back_account')}</a>
    {(''.join(f'<p><a class="btn btn2 btn-sm" href="/product/{i["product_id"]}">{t(lang,"write_review")}: {esc(i["product_name"])}</a></p>' for i in items if i['product_id']) if o['status']=='delivered' else '')}
    {''.join(f'<div class="box"><b>{t(lang,"return_status")}:</b> {esc((RETURN_STATUSES if lang=="ar" else RETURN_STATUSES_EN).get(r["status"], r["status"]))} — {esc(t(lang,"kind_"+r["kind"]))}<br>{esc(r["reason"])}</div>' for r in my_returns)}
    {(f'''<form method="post" action="/account/orders/{o['id']}/return" class="box">
    <input type="hidden" name="csrf" value="{token}">
    <h2>{t(lang,'return_request')}</h2>
    <label>{t(lang,'return_kind')}</label>
    <select name="kind"><option value="return">{t(lang,'kind_return')}</option>
    <option value="exchange">{t(lang,'kind_exchange')}</option></select>
    <label>{t(lang,'return_reason')} *</label><textarea name="reason" required maxlength="1000"></textarea>
    <br><button class="btn">{t(lang,'send_request')}</button></form>''' if o['status']=='delivered' else '')}
    <script>const REORDER_OK={json.dumps(t(lang,'toast_reorder'), ensure_ascii=False)};
    const REORDER_BAD={json.dumps(t(lang,'reorder_unavailable'), ensure_ascii=False)};</script>
    <script>
    async function reorder(oid){{let r=await fetch('/api/account/orders/'+oid+'/reorder',{{method:'POST'}});
      let j=await r.json().catch(()=>({{}}));
      if(r.ok&&j.items&&j.items.length){{let c=getCart();
        j.items.forEach(i=>{{let f=c.find(x=>x.id===i.id);
          if(f){{f.qty=Math.min(i.stock,f.qty+i.qty);f.price=i.price;f.name=i.name;f.stock=i.stock}}else c.push(i)}});
        setCart(c);toast(REORDER_OK);setTimeout(()=>location.href='/cart',700)}}
      else toast(j.detail||REORDER_BAD)}}
    </script>"""
    resp = page(request, t(lang,"order"), body, store, user=user)
    if not request.cookies.get("csrf_token"):
        resp.set_cookie("csrf_token", token, httponly=True, samesite="lax",
                        secure=os.environ.get("COOKIE_SECURE", "") == "1", max_age=60*60*12)
    return resp

@app.post("/account/email")
def account_email(request: Request, csrf: str = Form(""), email: str = Form(...)):
    lang = lang_of(request)
    user = current_user(request)
    if not user: return RedirectResponse("/login?next=/account", status_code=303)
    if not check_anon_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    email_n = normalize_email(email)
    if not email_n:
        return RedirectResponse(f"/account?msg={quote(t(lang,'err_email'))}", status_code=303)
    with closing(db()) as c:
        other = c.execute("SELECT id FROM users WHERE (email=? OR pending_email=?) AND id<>?",
                          (email_n, email_n, user["id"])).fetchone()
        if other:
            return RedirectResponse(f"/account?msg={quote(t(lang,'err_email_taken'))}", status_code=303)
        if user["email"] == email_n and user["email_verified"]:
            return RedirectResponse(f"/account?msg={quote(t(lang,'email_verified'))}", status_code=303)
        c.execute("UPDATE users SET pending_email=? WHERE id=?", (email_n, user["id"]))
        c.commit()
    ok, err = create_and_send_code(user["id"], email_n, "verify", lang)
    warn = "" if ok else f"&error={quote(t(lang,err))}"
    return RedirectResponse(f"/verify-email?email={quote(email_n)}&next=/account{warn}", status_code=303)

@app.post("/account/password")
def account_password(request: Request, csrf: str = Form(""), current: str = Form(...), new: str = Form(...)):
    from urllib.parse import quote as _q
    lang = lang_of(request)
    user = current_user(request)
    if not user: return RedirectResponse("/login?next=/account", status_code=303)
    if not check_anon_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    with closing(db()) as c:
        u = c.execute("SELECT password_hash FROM users WHERE id=?", (user["id"],)).fetchone()
        if not verify_password(current, u["password_hash"]):
            return RedirectResponse(f"/account?msg={_q(t(lang,'err_current_password'))}", status_code=303)
        if len(new) < 8 or len(new) > 128:
            return RedirectResponse(f"/account?msg={_q(t(lang,'err_password_len'))}", status_code=303)
        c.execute("UPDATE users SET password_hash=?,session_version=session_version+1 WHERE id=?", (hash_password(new), user["id"]))
        c.commit()
        ver = c.execute("SELECT session_version FROM users WHERE id=?", (user["id"],)).fetchone()[0]
    resp = RedirectResponse(f"/account?msg={_q(t(lang,'msg_password_changed'))}", status_code=303)
    set_customer_cookie(resp, user["id"], ver)
    return resp

@app.post("/account/address")
def account_address(request: Request, csrf: str = Form(""), governorate: str = Form(""),
                    city: str = Form(""), address: str = Form("")):
    from urllib.parse import quote as _q
    lang = lang_of(request)
    user = current_user(request)
    if not user: return RedirectResponse("/login?next=/account", status_code=303)
    if not check_anon_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    governorate = governorate.strip() if governorate.strip() in GOVERNORATES else ""
    city, address = city.strip()[:100], address.strip()[:300]
    with closing(db()) as c:
        c.execute("UPDATE users SET governorate=?,city=?,address=? WHERE id=?",
                  (governorate, city, address, user["id"]))
        if address:
            first = c.execute("SELECT id FROM addresses WHERE user_id=? ORDER BY id LIMIT 1",
                              (user["id"],)).fetchone()
            if first:
                c.execute("UPDATE addresses SET governorate=?,city=?,address=? WHERE id=?",
                          (governorate, city, address, first["id"]))
            else:
                c.execute("""INSERT INTO addresses(user_id,label,governorate,city,address,phone,created_at)
                    VALUES(?,?,?,?,?,?,?)""", (user["id"], "العنوان الأساسي", governorate, city,
                    address, user["phone"], datetime.now(timezone.utc).isoformat()))
        c.commit()
    return RedirectResponse(f"/account?msg={_q(t(lang,'msg_address_saved'))}", status_code=303)

@app.post("/api/account/orders/{oid}/reorder")
def reorder(request: Request, oid: int):
    lang = lang_of(request)
    user = current_user(request)
    if not user: return JSONResponse({"detail": t(lang,"err_login_first_short")}, status_code=401)
    with closing(db()) as c:
        o = c.execute("SELECT id FROM orders WHERE id=? AND user_id=?", (oid, user["id"])).fetchone()
        if not o: return JSONResponse({"detail": t(lang,"not_found")}, status_code=404)
        items = []
        for i in c.execute("SELECT product_id,variant_id,qty FROM order_items WHERE order_id=?", (oid,)):
            if not i["product_id"]: continue
            p = c.execute("SELECT * FROM products WHERE id=? AND published=1", (i["product_id"],)).fetchone()
            if not p: continue
            v = resolve_variant(c, p, i["variant_id"] or 0)
            if v and v["stock"] > 0:
                nm = p["name"] + (f" — {variant_label(v)}" if variant_label(v) else "")
                items.append({"id": p["id"], "variant_id": v["id"], "name": nm, "price": v["price_cents"],
                              "stock": v["stock"], "qty": min(i["qty"], v["stock"])})
        c.commit()
    if not items:
        return JSONResponse({"detail": t(lang,"reorder_unavailable")}, status_code=409)
    return {"items": items}


# ---------- لوحة التحكم ----------
def sign(msg): return hmac.new(SECRET_KEY.encode(), msg.encode(), hashlib.sha256).hexdigest()
def make_session():
    exp = str(int(time.time()) + 60 * 60 * 12)
    return f"{exp}.{sign('session:' + exp)}"
def valid_session(request):
    v = request.cookies.get("admin_session", "")
    if "." not in v: return False
    exp, sig = v.rsplit(".", 1)
    return exp.isdigit() and int(exp) > time.time() and hmac.compare_digest(sig, sign("session:" + exp))
def csrf_token(request): return sign("csrf:" + request.cookies.get("admin_session", ""))
def check_csrf(request, token):
    return valid_session(request) and hmac.compare_digest(str(token or ""), csrf_token(request))
def admin_guard(request):
    return None if valid_session(request) else RedirectResponse("/admin/login", status_code=303)

@app.get("/admin/login")
def login_page(error: str = ""):
    msg = '<div class="err">كلمة السر غير صحيحة</div>' if error else ""
    if not ADMIN_PASSWORD:
        msg += '<div class="err">لوحة التحكم معطلة: عيّن متغير البيئة ADMIN_PASSWORD أولًا (راجع README).</div>'
    return layout("دخول الإدارة", f"""<h1>دخول لوحة التحكم</h1>{msg}
    <form method="post" action="/admin/login" class="box"><label>كلمة السر</label>
    {pw_field('ar', 'name="password" required autocomplete="current-password"')}<br><button class="btn">دخول</button></form>""", "الإدارة", account=False)

@app.post("/admin/login")
def login(request: Request, password: str = Form(...)):
    ip = request.client.host if request.client else "?"
    now = time.time(); attempts = [t for t in _login_attempts.get(ip, []) if now - t < 600]
    if len(attempts) >= 10:
        return HTMLResponse("محاولات كثيرة، حاول بعد 10 دقائق", status_code=429)
    if not ADMIN_PASSWORD or len(password) > 256 or not hmac.compare_digest(password.encode(), ADMIN_PASSWORD.encode()):
        attempts.append(now); _login_attempts[ip] = attempts
        return RedirectResponse("/admin/login?error=1", status_code=303)
    _login_attempts.pop(ip, None)
    r = RedirectResponse("/admin", status_code=303)
    r.set_cookie("admin_session", make_session(), httponly=True, samesite="lax",
                 secure=os.environ.get("COOKIE_SECURE", "") == "1", max_age=60 * 60 * 12)
    return r

@app.post("/admin/logout")
def logout(request: Request, csrf: str = Form("")):
    if not check_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    r = RedirectResponse("/", status_code=303); r.delete_cookie("admin_session"); return r

# ---------- إعداد كلمة سر الأدمن برابط لمرة واحدة ----------
_ADMIN_SETUP_FILE = BASE / ".admin_setup_token.json"
_admin_setup_attempts: dict[str, list[float]] = {}
_admin_setup_lock = threading.Lock()

def _admin_setup_valid(token: str) -> bool:
    try:
        data = json.loads(_ADMIN_SETUP_FILE.read_text())
        return (
            bool(token)
            and float(data.get("expires_at", 0)) > time.time()
            and hmac.compare_digest(
                hashlib.sha256(token.encode()).hexdigest(),
                str(data.get("token_hash", "")),
            )
        )
    except Exception:
        return False

def _admin_setup_rate_limited(request: Request) -> bool:
    ip = request.client.host if request.client else "?"
    now = time.time()
    attempts = [t for t in _admin_setup_attempts.get(ip, []) if now - t < 600]
    if len(attempts) >= 20:
        _admin_setup_attempts[ip] = attempts
        return True
    attempts.append(now)
    _admin_setup_attempts[ip] = attempts
    return False

def _admin_setup_page(token: str, error: str = ""):
    msg = f'<div class="err">{esc(error)}</div>' if error else ""
    resp = layout("تعيين كلمة سر الإدارة", f"""<h1>تعيين كلمة سر لوحة التحكم</h1>{msg}
    <p>اختار كلمة سر جديدة (10 حروف على الأقل). الرابط ده لمرة واحدة وهيبطل بعد الحفظ.</p>
    <form method="post" action="/admin/setup" class="box">
    <input type="hidden" name="token" value="{esc(token)}">
    <label>كلمة السر الجديدة</label>
    {pw_field('ar', 'name="password" required minlength="10" maxlength="128" autocomplete="new-password"')}<br>
    <label>تأكيد كلمة السر</label>
    {pw_field('ar', 'name="password2" required minlength="10" maxlength="128" autocomplete="new-password"')}<br>
    <button class="btn">حفظ كلمة السر</button></form>""", "الإدارة", account=False)
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp

def _admin_setup_invalid():
    resp = HTMLResponse("الرابط غير صالح أو منتهي.", status_code=400)
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp

@app.get("/admin/setup")
def admin_setup_form(request: Request, token: str = ""):
    if _admin_setup_rate_limited(request):
        return HTMLResponse("محاولات كثيرة، حاول بعد 10 دقائق", status_code=429)
    if not _admin_setup_valid(token):
        return _admin_setup_invalid()
    return _admin_setup_page(token)

@app.post("/admin/setup")
def admin_setup_submit(request: Request, token: str = Form(""),
                       password: str = Form(""), password2: str = Form("")):
    global ADMIN_PASSWORD
    if _admin_setup_rate_limited(request):
        return HTMLResponse("محاولات كثيرة، حاول بعد 10 دقائق", status_code=429)
    with _admin_setup_lock:
        if not _admin_setup_valid(token):
            return _admin_setup_invalid()
        if len(password) < 10 or len(password) > 128 or any(ord(ch) < 32 for ch in password):
            return _admin_setup_page(token, "كلمة السر لازم تكون من 10 إلى 128 حرف.")
        if password != password2:
            return _admin_setup_page(token, "كلمتا السر مش متطابقتين.")
        env_path = BASE / ".env"
        lines = env_path.read_text().splitlines()
        quoted = '"' + password.replace("\\", "\\\\").replace('"', '\\"') + '"'
        new_lines, replaced = [], False
        for line in lines:
            if line.startswith("ADMIN_PASSWORD="):
                new_lines.append(f"ADMIN_PASSWORD={quoted}")
                replaced = True
            else:
                new_lines.append(line)
        if not replaced:
            new_lines.append(f"ADMIN_PASSWORD={quoted}")
        tmp = env_path.with_name(".env.tmp-setup")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            with os.fdopen(fd, "w") as fh:
                fh.write("\n".join(new_lines) + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, env_path)
            os.chmod(env_path, 0o600)
        finally:
            if tmp.exists():
                tmp.unlink()
        _ADMIN_SETUP_FILE.unlink(missing_ok=True)
        ADMIN_PASSWORD = password
    resp = RedirectResponse("/admin/login", status_code=303)
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp

def admin_layout(request, title, body):
    csrf = csrf_token(request)
    nav = f"""<div class="box"><a class="chip" href="/admin">الرئيسية</a><a class="chip" href="/admin/products">المنتجات</a>
    <a class="chip" href="/admin/orders">الطلبات</a><a class="chip" href="/admin/coupons">الكوبونات</a><a class="chip" href="/admin/customers">العملاء</a><a class="chip" href="/admin/returns">الاسترجاع</a><a class="chip" href="/admin/reviews">التقييمات</a><a class="chip" href="/admin/analytics">التحليلات</a><a class="chip" href="/admin/settings">الإعدادات والشحن</a>
    <form method="post" action="/admin/logout" style="display:inline"><input type="hidden" name="csrf" value="{csrf}">
    <button class="chip">تسجيل خروج</button></form></div>"""
    return layout(title, nav + body, "لوحة التحكم", account=False)

@app.get("/admin")
def admin_home(request: Request):
    if (g := admin_guard(request)): return g
    cairo = ZoneInfo("Africa/Cairo")
    today_start = datetime.now(cairo).replace(hour=0, minute=0, second=0, microsecond=0)
    today_utc = today_start.astimezone(timezone.utc).isoformat()
    with closing(db()) as c:
        q = lambda sql, a=(): c.execute(sql, a).fetchone()[0]
        sales_today = q("SELECT COALESCE(SUM(total_cents),0) FROM orders WHERE status<>'cancelled' AND created_at>=?", (today_utc,))
        sales_total = q("SELECT COALESCE(SUM(total_cents),0) FROM orders WHERE status<>'cancelled'")
        orders_today = q("SELECT COUNT(*) FROM orders WHERE created_at>=?", (today_utc,))
        counts = {k: q("SELECT COUNT(*) FROM orders WHERE status=?", (k,)) for k in STATUSES}
        customers = q("SELECT COUNT(*) FROM users")
        top = c.execute("""SELECT oi.product_name, SUM(oi.qty) qty, SUM(oi.qty*oi.unit_price_cents) rev
            FROM order_items oi JOIN orders o ON o.id=oi.order_id WHERE o.status<>'cancelled'
            GROUP BY oi.product_name ORDER BY qty DESC LIMIT 5""").fetchall()
        low = c.execute("""SELECT name,stock FROM products WHERE published=1 AND stock<=3
                           ORDER BY stock ASC, id DESC""").fetchall()
    top_rows = "".join(f"<tr><td>{esc(t['product_name'])}</td><td>{t['qty']}</td><td>{money(t['rev'])}</td></tr>" for t in top) or '<tr><td colspan="3">لسه مفيش مبيعات</td></tr>'
    low_rows = "".join(f"<tr><td>{esc(t['name'])}</td><td>{t['stock']}</td></tr>" for t in low) or '<tr><td colspan="2">المخزون تمام ✓</td></tr>'
    status_chips = "".join(f'<a class="chip" href="/admin/orders?status={k}">{v}: {counts[k]}</a>' for k, v in STATUSES.items())
    body = f"""<h1>لوحة التحكم 📊</h1>
    <div class="stats">
    <div class="stat"><div class="num">{money(sales_today)}</div><div class="lbl">مبيعات النهارده<small>من غير الطلبات الملغية</small></div></div>
    <div class="stat"><div class="num">{money(sales_total)}</div><div class="lbl">إجمالي المبيعات<small>من غير الطلبات الملغية</small></div></div>
    <div class="stat"><div class="num">{orders_today}</div><div class="lbl">طلبات النهارده</div></div>
    <div class="stat"><div class="num">{customers}</div><div class="lbl">عميل مسجل</div></div>
    </div>
    <div class="box"><h3>الطلبات حسب الحالة</h3>{status_chips}
    <p><a class="btn btn2" href="/admin/orders/export.csv">⬇ تصدير الطلبات CSV</a></p></div>
    <div class="box"><h3>أفضل المنتجات مبيعًا</h3><table><tr><th>المنتج</th><th>الكمية المباعة</th><th>الإيراد</th></tr>{top_rows}</table></div>
    <div class="box"><h3>منتجات مخزونها قليل أو خلص</h3><table><tr><th>المنتج</th><th>المخزون</th></tr>{low_rows}</table></div>"""
    return admin_layout(request, "لوحة التحكم", body)

@app.get("/admin/coupons")
def admin_coupons(request: Request, msg: str = ""):
    if (g := admin_guard(request)): return g
    csrf = csrf_token(request)
    with closing(db()) as c:
        rows = c.execute("SELECT * FROM coupons ORDER BY id DESC").fetchall()
    trs = ""
    for cp in rows:
        val = f"{cp['value']}%" if cp["kind"] == "percent" else money(cp["value"])
        trs += f"""<tr><td><b dir="ltr">{esc(cp['code'])}</b></td><td>{val}</td>
        <td>{money(cp['min_subtotal_cents'])}</td><td>{esc(cp['expires_at'] or '—')}</td>
        <td>{cp['used_count']}{' / '+str(cp['max_uses']) if cp['max_uses'] else ''}{f"<br><small>لكل عميل: {cp['max_uses_per_customer']}</small>" if cp['max_uses_per_customer'] else ''}</td>
        <td>{'مفعّل' if cp['active'] else 'موقوف'}</td>
        <td><form method="post" action="/admin/coupons/{cp['id']}/toggle" style="display:inline">
        <input type="hidden" name="csrf" value="{csrf}"><button>{'إيقاف' if cp['active'] else 'تفعيل'}</button></form>
        <form method="post" action="/admin/coupons/{cp['id']}/delete" style="display:inline" onsubmit="return confirm('حذف الكوبون؟')">
        <input type="hidden" name="csrf" value="{csrf}"><button class="btn-danger">حذف</button></form></td></tr>"""
    note = f'<div class="ok">{esc(msg)}</div>' if msg else ""
    body = f"""<h1>كوبونات الخصم 🎟️</h1>{note}
    <form method="post" action="/admin/coupons" class="box"><input type="hidden" name="csrf" value="{csrf}">
    <h3>كوبون جديد</h3>
    <label>الكود *</label><input name="code" required maxlength="40" placeholder="مثال: BEAUTY10" style="text-transform:uppercase">
    <label>نوع الخصم</label><select name="kind"><option value="percent">نسبة مئوية %</option><option value="fixed">مبلغ ثابت بالجنيه</option></select>
    <label>قيمة الخصم *</label><input name="value" type="number" step="0.01" min="0" required>
    <label>حد أدنى لقيمة الطلب بالجنيه (0 = بدون حد)</label><input name="min_subtotal" type="number" step="0.01" min="0" value="0">
    <label>تاريخ الانتهاء (اختياري)</label><input name="expires_at" type="date">
    <label>حد الاستخدام (0 = بدون حد)</label><input name="max_uses" type="number" min="0" value="0">
    <label>حد الاستخدام لكل عميل (0 = بدون حد)</label><input name="max_uses_per_customer" type="number" min="0" value="0">
    <br><button class="btn">إضافة الكوبون</button></form>
    <div class="box"><table><tr><th>الكود</th><th>الخصم</th><th>حد أدنى</th><th>ينتهي</th><th>الاستخدام</th><th>الحالة</th><th></th></tr>{trs or '<tr><td colspan="7">لسه مفيش كوبونات</td></tr>'}</table></div>"""
    return admin_layout(request, "الكوبونات", body)

@app.post("/admin/coupons")
def admin_coupon_create(request: Request, csrf: str = Form(""), code: str = Form(...), kind: str = Form("percent"),
                        value: float = Form(...), min_subtotal: float = Form(0),
                        expires_at: str = Form(""), max_uses: int = Form(0),
                        max_uses_per_customer: int = Form(0)):
    from urllib.parse import quote as _q
    if not check_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    code = re.sub(r"[^A-Z0-9_-]", "", code.strip().upper())[:40]
    if (not code or kind not in ("percent", "fixed") or not math.isfinite(value)
            or not math.isfinite(min_subtotal) or value <= 0 or min_subtotal < 0 or max_uses < 0 or max_uses_per_customer < 0):
        return RedirectResponse(f"/admin/coupons?msg={_q('بيانات الكوبون غير صالحة')}", status_code=303)
    if kind == "percent" and value > 100:
        return RedirectResponse(f"/admin/coupons?msg={_q('النسبة لا تتجاوز 100%')}", status_code=303)
    val = int(value) if kind == "percent" else int(round(value * 100))
    exp = expires_at.strip()
    if exp:
        try: datetime.strptime(exp, "%Y-%m-%d")
        except ValueError:
            return RedirectResponse(f"/admin/coupons?msg={_q('تاريخ الانتهاء غير صالح')}", status_code=303)
    with closing(db()) as c:
        if c.execute("SELECT 1 FROM coupons WHERE code=?", (code,)).fetchone():
            return RedirectResponse(f"/admin/coupons?msg={_q('الكود ده موجود قبل كده')}", status_code=303)
        c.execute("""INSERT INTO coupons(code,kind,value,min_subtotal_cents,expires_at,max_uses,
                     max_uses_per_customer,active,created_at)
                     VALUES(?,?,?,?,?,?,?,?,1,?)""",
                  (code, kind, val, int(round(min_subtotal * 100)), exp, max_uses,
                   max_uses_per_customer, datetime.now(timezone.utc).isoformat()))
        c.commit()
    return RedirectResponse(f"/admin/coupons?msg={_q('اتضاف الكوبون بنجاح')}", status_code=303)

@app.post("/admin/coupons/{cid}/toggle")
def admin_coupon_toggle(request: Request, cid: int, csrf: str = Form("")):
    if not check_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    with closing(db()) as c:
        c.execute("UPDATE coupons SET active=1-active WHERE id=?", (cid,)); c.commit()
    return RedirectResponse("/admin/coupons", status_code=303)

@app.post("/admin/coupons/{cid}/delete")
def admin_coupon_delete(request: Request, cid: int, csrf: str = Form("")):
    if not check_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    with closing(db()) as c:
        c.execute("DELETE FROM coupons WHERE id=?", (cid,)); c.commit()
    return RedirectResponse("/admin/coupons", status_code=303)

@app.get("/admin/customers")
def admin_customers(request: Request):
    if (g := admin_guard(request)): return g
    with closing(db()) as c:
        rows = c.execute("""SELECT u.name,u.phone,u.created_at,
            COUNT(o.id) orders_count,
            COALESCE(SUM(CASE WHEN o.status<>'cancelled' THEN o.total_cents ELSE 0 END),0) spent
            FROM users u LEFT JOIN orders o ON o.user_id=u.id
            GROUP BY u.id ORDER BY spent DESC, u.id DESC""").fetchall()
    trs = "".join(f"""<tr><td>{esc(r['name'])}</td><td dir="ltr">{esc(r['phone'])}</td>
        <td>{r['orders_count']}</td><td>{money(r['spent'])}</td><td>{esc(r['created_at'][:10])}</td></tr>""" for r in rows)
    body = f"""<h1>العملاء 👥</h1><div class="box">
    <table><tr><th>الاسم</th><th>الموبايل</th><th>عدد الطلبات</th><th>إجمالي مشترياته</th><th>مسجل من</th></tr>
    {trs or '<tr><td colspan="5">لسه مفيش عملاء مسجلين</td></tr>'}</table></div>"""
    return admin_layout(request, "العملاء", body)

@app.get("/admin/orders/export.csv")
def admin_orders_csv(request: Request):
    if (g := admin_guard(request)): return g
    with closing(db()) as c:
        rows = c.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
        items = {}
        for i in c.execute("SELECT order_id,product_name,qty FROM order_items"):
            items.setdefault(i["order_id"], []).append(f"{i['product_name']} x{i['qty']}")
    def csv_safe(v):
        v = str(v)
        return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["order_no","code","created_at","customer","phone","governorate","city","address","items",
                "subtotal_egp","discount_egp","coupon","shipping_egp","total_egp","payment","status"])
    for o in rows:
        w.writerow([o["order_no"], o["code"], o["created_at"], csv_safe(o["customer_name"]), o["phone"], o["governorate"],
                    csv_safe(o["city"]), csv_safe(o["address"]), csv_safe(" | ".join(items.get(o["id"], []))),
                    o["subtotal_cents"]/100, o["discount_cents"]/100, o["coupon_code"],
                    o["shipping_cents"]/100, o["total_cents"]/100,
                    PAYMENTS.get(o["payment_method"], o["payment_method"]),
                    STATUSES.get(o["status"], o["status"])])
    return PlainTextResponse("﻿" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": "attachment; filename=alkhuraisi-orders.csv"})

@app.get("/admin/products")
def admin_products(request: Request):
    if (g := admin_guard(request)): return g
    csrf = csrf_token(request)
    with closing(db()) as c:
        rows = c.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
        trs = ""
        for p in rows:
            trs += f"""<tr><td>{p['id']}</td><td>{esc(p['name'])}{' <span class="sample-tag">تجريبي للمعاينة</span>' if p['is_sample'] else ''}</td><td>{esc(p['category'])}</td><td>{money(p['price_cents'])}</td>
            <td>{p['stock']}</td><td>{'منشور' if p['published'] else 'مسودة/مخفي'}</td>
            <td><a href="/admin/products/{p['id']}/edit">تعديل</a>
            <form method="post" action="/admin/products/{p['id']}/toggle" style="display:inline"><input type="hidden" name="csrf" value="{csrf}">
            <button>{'إخفاء' if p['published'] else 'نشر'}</button></form>
            <form method="post" action="/admin/products/{p['id']}/delete" style="display:inline" onsubmit="return confirm('حذف المنتج نهائيًا؟')">
            <input type="hidden" name="csrf" value="{csrf}"><button class="btn-danger">حذف</button></form></td></tr>"""
    with closing(db()) as c:
        n_sample = c.execute("SELECT COUNT(*) FROM products WHERE is_sample=1").fetchone()[0]
    sample_html = (f'''<form method="post" action="/admin/products/delete-samples" style="display:inline"
        onsubmit="return confirm('حذف كل المنتجات التجريبية ({n_sample}) نهائيًا؟')">
        <input type="hidden" name="csrf" value="{csrf}">
        <button class="btn btn-danger">حذف المنتجات التجريبية ({n_sample})</button></form>'''
        if n_sample else "")
    return admin_layout(request, "المنتجات", f"""<h1>المنتجات</h1><a class="btn" href="/admin/products/new">+ منتج جديد</a> {sample_html}
    <p class="muted">المنتجات الموسومة «تجريبي للمعاينة» ليست مخزونًا حقيقيًا — احذفها دفعة واحدة قبل إضافة منتجاتك الحقيقية.</p>
    <div class="box"><table><tr><th>#</th><th>الاسم</th><th>التصنيف</th><th>السعر</th><th>المخزون</th><th>الحالة</th><th></th></tr>{trs}</table></div>""")

def product_form(request, p=None):
    csrf = csrf_token(request)
    action = f"/admin/products/{p['id']}/edit" if p else "/admin/products/new"
    imgs_html = ""
    variants_text = ""
    if p:
        with closing(db()) as c:
            imgs = images_for(c, p["id"])
            variants_text = "\n".join(
                f"{v['shade_name']}|{v['shade_hex']}|{v['size_label']}|{v['price_cents']/100:g}|{v['stock']}|{v['sku']}"
                for v in variants_for(c, p["id"]))
        imgs_html = '<div class="thumbs">' + "".join(f'<img src="/static/uploads/{esc(i)}">' for i in imgs) + "</div>"
    return admin_layout(request, "منتج", f"""<h1>{'تعديل منتج' if p else 'منتج جديد'}</h1>{imgs_html}
    <form method="post" action="{action}" enctype="multipart/form-data" class="box">
    <input type="hidden" name="csrf" value="{csrf}">
    <label>اسم المنتج *</label><input name="name" required maxlength="200" value="{esc(p['name']) if p else ''}">
    <label>الوصف</label><textarea name="description" maxlength="2000">{esc(p['description']) if p else ''}</textarea>
    <label>التصنيف</label><input name="category" maxlength="80" value="{esc(p['category']) if p else 'عناية بالبشرة'}" list="cats">
    <label>البراند (اختياري)</label><input name="brand" maxlength="80" value="{esc(p['brand']) if p and 'brand' in p.keys() else ''}" placeholder="اسم البراند كما على العبوة">
    <label>مكونات بارزة (وسوم قصيرة بفاصلة، للفلترة)</label><input name="ingredient_tags" maxlength="300" value="{esc(p['ingredient_tags']) if p and 'ingredient_tags' in p.keys() else ''}" placeholder="نياسيناميد، هيالورونيك أسيد">
    <datalist id="cats"><option value="عناية بالبشرة"><option value="عناية بالشعر"><option value="مكياج"><option value="عطور"></datalist>
    <label>نوع البشرة المناسب</label><input name="skin_type" maxlength="60" value="{esc(p['skin_type']) if p else ''}" placeholder="جافة / دهنية / مختلطة / حساسة / كل الأنواع">
    <label>نوع الشعر المناسب</label><input name="hair_type" maxlength="60" value="{esc(p['hair_type']) if p else ''}" placeholder="جاف / تالف / دهني">
    <label>المشكلة المستهدفة</label><input name="concern" maxlength="60" value="{esc(p['concern']) if p else ''}" placeholder="جفاف / حبوب / بهتان / تقصف">
    <label>المكونات (INCI كما على العبوة)</label><textarea name="ingredients" maxlength="3000">{esc(p['ingredients']) if p else ''}</textarea>
    <label>طريقة الاستخدام</label><textarea name="usage" maxlength="2000">{esc(p['usage']) if p else ''}</textarea>
    <label>تحذيرات</label><textarea name="warnings" maxlength="2000">{esc(p['warnings']) if p else ''}</textarea>
    <label>السعر بالجنيه * (لو مفيش درجات تحت)</label><input name="price" type="number" step="0.01" min="0" required value="{(p['price_cents']/100) if p else ''}">
    <label>المخزون * (لو مفيش درجات تحت)</label><input name="stock" type="number" min="0" required value="{p['stock'] if p else 0}">
    <label>الدرجات/الأحجام (variants) — سطر لكل درجة بصيغة: الدرجة|#اللون|الحجم|السعر بالجنيه|المخزون|SKU</label>
    <textarea name="variants" rows="5" dir="ltr" placeholder="وردي فاتح|#e88ca0||190|8|LIP-P1">{esc(variants_text)}</textarea>
    <p class="muted">لو كتبت درجات هنا، هي المعتمدة للسعر والمخزون وبتستبدل الدرجات الحالية عند الحفظ. سيبها فاضية لمنتج بسعر ومخزون واحد.</p>
    <label style="font-weight:400"><input type="checkbox" name="published" value="1" style="width:auto" {'checked' if p and p['published'] else ''}> منشور في المتجر</label>
    <label>صورة جديدة (JPG/PNG/WebP، حتى 5MB)</label><input type="file" name="image" accept="image/jpeg,image/png,image/webp">
    <br><button class="btn">حفظ</button></form>""")

@app.get("/admin/products/new")
def admin_product_new(request: Request):
    if (g := admin_guard(request)): return g
    return product_form(request)

@app.get("/admin/products/{pid}/edit")
def admin_product_edit(request: Request, pid: int):
    if (g := admin_guard(request)): return g
    with closing(db()) as c:
        p = c.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    if not p: return HTMLResponse("غير موجود", status_code=404)
    return product_form(request, p)

async def save_image(image):
    if image is None or not getattr(image, "filename", ""): return None
    data = await image.read(MAX_IMAGE + 1)
    if len(data) > MAX_IMAGE: raise ValueError("الصورة أكبر من 5MB")
    if data.startswith(b"\xff\xd8\xff"): ext = ".jpg"
    elif data.startswith(b"\x89PNG\r\n\x1a\n"): ext = ".png"
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP": ext = ".webp"
    else: raise ValueError("نوع الصورة غير مدعوم (JPG/PNG/WebP فقط)")
    fn = secrets.token_hex(16) + ext
    (UPLOAD_DIR / fn).write_bytes(data)
    return fn

async def product_save(request, pid, csrf, name, description, category, price, stock, published, image,
                       skin_type="", hair_type="", concern="", ingredients="", usage="", warnings="",
                       variants="", brand="", ingredient_tags=""):
    if not check_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    name = name.strip()[:200]; category = category.strip()[:80] or "عناية بالبشرة"
    if (not name or not math.isfinite(price) or price < 0 or price > 10_000_000
            or stock < 0 or stock > 1_000_000):
        return HTMLResponse("بيانات غير صالحة", status_code=422)
    parsed_variants = []
    for line in str(variants or "").splitlines():
        line = line.strip()
        if not line: continue
        parts = [x.strip() for x in line.split("|")]
        while len(parts) < 6: parts.append("")
        shade, hexv, size, vprice, vstock, sku = parts[:6]
        if hexv and not re.fullmatch(r"#[0-9a-fA-F]{6}", hexv):
            return HTMLResponse("لون درجة غير صالح (مثال: #e88ca0)", status_code=422)
        try:
            vp = float(vprice); vs_ = int(vstock)
        except ValueError:
            return HTMLResponse("سعر أو مخزون درجة غير صالح", status_code=422)
        if not math.isfinite(vp) or vp < 0 or vs_ < 0 or vs_ > 1_000_000:
            return HTMLResponse("سعر أو مخزون درجة غير صالح", status_code=422)
        parsed_variants.append((shade[:60], hexv.lower(), size[:40],
                                int(round(vp * 100)), vs_, sku[:60]))
    try: fn = await save_image(image)
    except ValueError as e: return HTMLResponse(esc(e), status_code=422)
    cents = int(round(price * 100))
    old_stock = None
    with closing(db()) as c:
        if pid is not None:
            r = c.execute("SELECT stock FROM products WHERE id=?", (pid,)).fetchone()
            old_stock = r[0] if r else None
        fields = (name, description.strip()[:2000], category, cents, stock, 1 if published else 0,
                  skin_type.strip()[:60], hair_type.strip()[:60], concern.strip()[:60],
                  ingredients.strip()[:3000], usage.strip()[:2000], warnings.strip()[:2000],
                  brand.strip()[:80], ", ".join(split_tags(ingredient_tags)))
        if pid is None:
            cur = c.execute("""INSERT INTO products(name,description,category,price_cents,stock,published,
                skin_type,hair_type,concern,ingredients,usage,warnings,brand,ingredient_tags,created_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                fields + (datetime.now(timezone.utc).isoformat(),))
            pid = cur.lastrowid
        else:
            c.execute("""UPDATE products SET name=?,description=?,category=?,price_cents=?,stock=?,published=?,
                skin_type=?,hair_type=?,concern=?,ingredients=?,usage=?,warnings=?,brand=?,ingredient_tags=? WHERE id=?""",
                fields + (pid,))
        if parsed_variants:
            c.execute("DELETE FROM product_variants WHERE product_id=?", (pid,))
            for i, (shade, hexv, size, vp, vs_, sku) in enumerate(parsed_variants):
                c.execute("""INSERT INTO product_variants(product_id,shade_name,shade_hex,size_label,price_cents,stock,sku,sort)
                             VALUES(?,?,?,?,?,?,?,?)""", (pid, shade, hexv, size, vp, vs_, sku or f"SKU-{pid}-{i+1}", i))
            sync_product_aggregate(c, pid)
        else:
            vs_now = variants_for(c, pid)
            if len(vs_now) <= 1:
                if vs_now:
                    c.execute("UPDATE product_variants SET price_cents=?,stock=? WHERE id=?",
                              (cents, stock, vs_now[0]["id"]))
                else:
                    c.execute("""INSERT INTO product_variants(product_id,price_cents,stock,sku,sort)
                                 VALUES(?,?,?,?,0)""", (pid, cents, stock, f"SKU-{pid}"))
                sync_product_aggregate(c, pid)
        if fn:
            c.execute("UPDATE product_images SET sort=sort+1 WHERE product_id=?", (pid,))
            c.execute("INSERT INTO product_images(product_id,filename,sort) VALUES(?,?,0)", (pid, fn))
        new_stock = c.execute("SELECT stock FROM products WHERE id=?", (pid,)).fetchone()[0]
        c.commit()
    if old_stock == 0 and new_stock > 0:
        process_stock_alerts(pid)
    return RedirectResponse("/admin/products", status_code=303)

@app.post("/admin/products/new")
async def admin_product_create(request: Request, csrf: str = Form(""), name: str = Form(...), description: str = Form(""),
        category: str = Form("عناية بالبشرة"), price: float = Form(...), stock: int = Form(...),
        published: str = Form(""), image: UploadFile = File(None),
        skin_type: str = Form(""), hair_type: str = Form(""), concern: str = Form(""),
        ingredients: str = Form(""), usage: str = Form(""), warnings: str = Form(""),
        variants: str = Form(""), brand: str = Form(""), ingredient_tags: str = Form("")):
    return await product_save(request, None, csrf, name, description, category, price, stock, published, image,
                             skin_type, hair_type, concern, ingredients, usage, warnings, variants,
                             brand, ingredient_tags)

@app.post("/admin/products/{pid}/edit")
async def admin_product_update(request: Request, pid: int, csrf: str = Form(""), name: str = Form(...), description: str = Form(""),
        category: str = Form("عناية بالبشرة"), price: float = Form(...), stock: int = Form(...),
        published: str = Form(""), image: UploadFile = File(None),
        skin_type: str = Form(""), hair_type: str = Form(""), concern: str = Form(""),
        ingredients: str = Form(""), usage: str = Form(""), warnings: str = Form(""),
        variants: str = Form(""), brand: str = Form(""), ingredient_tags: str = Form("")):
    return await product_save(request, pid, csrf, name, description, category, price, stock, published, image,
                             skin_type, hair_type, concern, ingredients, usage, warnings, variants,
                             brand, ingredient_tags)

@app.post("/admin/products/delete-samples")
def admin_delete_samples(request: Request, csrf: str = Form("")):
    if not check_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    with closing(db()) as c:
        ids = [r[0] for r in c.execute("SELECT id FROM products WHERE is_sample=1")]
        imgs = []
        for pid in ids:
            imgs += images_for(c, pid)
        c.execute("DELETE FROM products WHERE is_sample=1")
        c.commit()
    for fn in imgs:
        if not fn.startswith("sample-"):  # صور المعاينة الحرة تبقى للرجوع لمصادرها
            (UPLOAD_DIR / Path(fn).name).unlink(missing_ok=True)
    return RedirectResponse("/admin/products", status_code=303)

@app.post("/admin/products/{pid}/toggle")
def admin_product_toggle(request: Request, pid: int, csrf: str = Form("")):
    if not check_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    with closing(db()) as c:
        c.execute("UPDATE products SET published=1-published WHERE id=?", (pid,)); c.commit()
    return RedirectResponse("/admin/products", status_code=303)

@app.post("/admin/products/{pid}/delete")
def admin_product_delete(request: Request, pid: int, csrf: str = Form("")):
    if not check_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    with closing(db()) as c:
        imgs = images_for(c, pid)
        c.execute("DELETE FROM products WHERE id=?", (pid,)); c.commit()
    for fn in imgs:
        if not fn.startswith("seed-"):
            (UPLOAD_DIR / Path(fn).name).unlink(missing_ok=True)
    return RedirectResponse("/admin/products", status_code=303)

@app.get("/admin/orders")
def admin_orders(request: Request, status: str = ""):
    if (g := admin_guard(request)): return g
    with closing(db()) as c:
        sql, args = "SELECT * FROM orders", []
        if status in STATUSES: sql += " WHERE status=?"; args.append(status)
        rows = c.execute(sql + " ORDER BY id DESC LIMIT 200", args).fetchall()
        trs = "".join(f"""<tr><td><a href="/admin/orders/{o['id']}" dir="ltr"><b>{esc(order_label(o['order_no']))}</b></a><br><small class="muted" dir="ltr">{esc(o['code'])}</small></td><td>{esc(o['customer_name'])}</td>
            <td dir="ltr">{esc(o['phone'])}</td><td>{esc(o['governorate'])}</td><td>{money(o['total_cents'])}</td>
            <td>{esc(PAYMENTS.get(o['payment_method'], o['payment_method']))}</td><td>{esc(STATUSES.get(o['status'], o['status']))}</td>
            <td>{esc(o['created_at'][:16].replace('T',' '))}</td></tr>""" for o in rows)
    chips = '<a class="chip" href="/admin/orders">الكل</a>' + "".join(
        f'<a class="chip" href="/admin/orders?status={k}">{v}</a>' for k, v in STATUSES.items())
    return admin_layout(request, "الطلبات", f"""<h1>الطلبات</h1>{chips}
    <div class="box"><table><tr><th>رقم الطلب</th><th>العميل</th><th>الموبايل</th><th>المحافظة</th><th>الإجمالي</th><th>الدفع</th><th>الحالة</th><th>التاريخ UTC</th></tr>{trs}</table></div>""")

@app.get("/admin/orders/{oid}")
def admin_order_detail(request: Request, oid: int):
    if (g := admin_guard(request)): return g
    csrf = csrf_token(request)
    with closing(db()) as c:
        o = c.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
        if not o: return HTMLResponse("غير موجود", status_code=404)
        items = c.execute("SELECT * FROM order_items WHERE order_id=?", (oid,)).fetchall()
    rows = "".join(f"<tr><td>{esc(i['product_name'])}{' — ' + esc(i['variant_label']) if i['variant_label'] else ''}</td><td>{i['qty']}</td><td>{money(i['unit_price_cents'])}</td><td>{money(i['unit_price_cents']*i['qty'])}</td></tr>" for i in items)
    opts = "".join(f'<option value="{k}" {"selected" if o["status"]==k else ""}>{v}</option>' for k, v in STATUSES.items())
    return admin_layout(request, "طلب", f"""<h1>طلب <span dir="ltr">{esc(order_label(o['order_no']))}</span></h1><div class="box">
    <small class="muted">مرجع داخلي: <span dir="ltr">{esc(o['code'])}</span></small><br>
    الاسم: {esc(o['customer_name'])}<br>الموبايل: <span dir="ltr">{esc(o['phone'])}</span><br>
    العنوان: {esc(o['governorate'])} — {esc(o['city'])} — {esc(o['address'])}<br>
    ملاحظات: {esc(o['notes'])}<br>الدفع: {esc(PAYMENTS.get(o['payment_method'], o['payment_method']))}<br>
    المجموع: {money(o['subtotal_cents'])}{f" − خصم {money(o['discount_cents'])} ({esc(o['coupon_code'])})" if o['discount_cents'] else ''} + شحن {money(o['shipping_cents'])} = <b>{money(o['total_cents'])}</b>
    <table><tr><th>المنتج</th><th>الكمية</th><th>السعر</th><th>الإجمالي</th></tr>{rows}</table></div>
    <form method="post" action="/admin/orders/{oid}/status" class="box"><input type="hidden" name="csrf" value="{csrf}">
    <label>حالة الطلب</label><select name="status">{opts}</select>
    <p class="muted">إلغاء الطلب يرجّع الكمية للمخزون مرة واحدة، والطلب الملغي لا يمكن تغيير حالته بعدها.</p>
    <button class="btn">حفظ الحالة</button></form>
    <p><a class="btn btn2" href="/admin/orders/{oid}/label">🖨 بوليصة شحن للطباعة</a></p>""")

@app.post("/admin/orders/{oid}/status")
def admin_order_status(request: Request, oid: int, csrf: str = Form(""), status: str = Form(...)):
    if not check_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    if status not in STATUSES: return HTMLResponse("حالة غير صالحة", status_code=422)
    res = apply_order_status(oid, status, strict=False)
    if not res["ok"]:
        if res["error"] == "not_found": return HTMLResponse("غير موجود", status_code=404)
        return HTMLResponse("الطلب الملغي لا يمكن تغيير حالته", status_code=409)
    return RedirectResponse(f"/admin/orders/{oid}", status_code=303)

@app.get("/admin/settings")
async def admin_settings(request: Request):
    if (g := admin_guard(request)): return g
    csrf = csrf_token(request)
    with closing(db()) as c:
        s = {k: setting(c, k) for k in ["store_name", "vodafone_number", "instapay_number", "whatsapp_number"]}
        s["free_shipping_threshold"] = free_shipping_threshold(c) / 100
        govs = c.execute("SELECT * FROM governorates ORDER BY name").fetchall()
        page_texts = {(slug, lg): trust_page_text(c, slug, lg)
                      for slug in TRUST_PAGES for lg in ("ar", "en")}
        tg_admin = paired_admin_id(c)
    page_fields = "".join(
        f'<label>{t("ar","pages_"+slug)} (عربي)</label>'
        f'<textarea name="page::{slug}::ar" rows="5" maxlength="8000">{esc(page_texts[(slug,"ar")])}</textarea>'
        f'<label>{t("en","pages_"+slug)} (English)</label>'
        f'<textarea name="page::{slug}::en" rows="5" maxlength="8000" dir="ltr">{esc(page_texts[(slug,"en")])}</textarea>'
        for slug in TRUST_PAGES)
    pair_msg = request.query_params.get("pair", "")
    if tg_admin:
        tg_html = f"""<div class="box"><h2>🤖 بوت أدمن تيليجرام</h2>
        <p>الحساب مربوط ✓ (معرّف تيليجرام: <span dir="ltr">{tg_admin}</span>)</p>
        <form method="post" action="/admin/telegram/unpair">
        <input type="hidden" name="csrf" value="{csrf}">
        <button class="btn btn-danger">فك الربط</button></form></div>"""
    else:
        tg_html = f"""<div class="box"><h2>🤖 بوت أدمن تيليجرام</h2>
        <p>لسه مفيش حساب مربوط. ولّد كود ربط وابعه للبوت بوت تيليجرام الجديد الخاص بالخريصي (يُنشأ عند النشر) في محادثة خاصة:
        <code dir="ltr">/pair CODE</code> — الكود صالح 10 دقائق ولمرة واحدة.</p>
        {f'<div class="ok">كود الربط: <b dir="ltr" style="font-size:22px">{esc(pair_msg)}</b><br>ابعت للبوت: <code dir="ltr">/pair {esc(pair_msg)}</code></div>' if pair_msg else ''}
        <form method="post" action="/admin/telegram/pair-code">
        <input type="hidden" name="csrf" value="{csrf}">
        <button class="btn">توليد كود ربط</button></form></div>"""
    gov_rows = "".join(f"""<tr><td>{esc(g['name'])}</td>
        <td><input type="number" step="0.01" min="0" name="fee::{esc(g['name'])}" value="{g['fee_cents']/100}"></td>
        <td><input type="checkbox" name="active::{esc(g['name'])}" value="1" style="width:auto" {'checked' if g['active'] else ''}> توصيل متاح</td></tr>""" for g in govs)
    return admin_layout(request, "الإعدادات", f"""<h1>إعدادات المتجر</h1>
    <form method="post" action="/admin/settings" class="box"><input type="hidden" name="csrf" value="{csrf}">
    <label>اسم المتجر</label><input name="store_name" maxlength="100" value="{esc(s['store_name'])}">
    <label>رقم فودافون كاش (اتركه فارغًا إن لم يتوفر)</label><input name="vodafone_number" maxlength="30" value="{esc(s['vodafone_number'])}">
    <label>رقم/حساب إنستا باي (اتركه فارغًا إن لم يتوفر)</label><input name="instapay_number" maxlength="60" value="{esc(s['instapay_number'])}">
    <label>رقم واتساب (اختياري)</label><input name="whatsapp_number" maxlength="30" value="{esc(s['whatsapp_number'])}">
    <label>حد الشحن المجاني بالجنيه (0 = مقفول)</label>
    <input name="free_shipping_threshold" type="number" step="0.01" min="0" value="{s['free_shipping_threshold']:g}">
    <p class="muted">لو إجمالي الطلب بعد خصم الكوبون وصل للحد ده أو عدّاه، الشحن بيبقى مجاني تلقائيًا وبيظهر شريط تقدم في السلة. سيبه 0 لحد ما تحدد حد حقيقي يناسب هامشك.</p>
    <h2>رسوم الشحن حسب المحافظة</h2>
    <p class="muted">القيم الحالية (50 ج.م) تجريبية للمعاينة فقط وغير معتمدة — حدّد رسوم التوصيل الحقيقية هنا قبل الإطلاق، ووسائل الدفع (فودافون/إنستاباي/واتساب) فاضية لحد ما تدخل أرقامك.</p>
    <table><tr><th>المحافظة</th><th>رسوم الشحن بالجنيه</th><th></th></tr>{gov_rows}</table>
    <h2>نصوص صفحات الثقة والسياسات</h2>
    <p class="muted">دي مسودات مبنية على تشغيل المتجر الفعلي — راجعها وعدّلها بنفسك قبل الاعتماد عليها.</p>
    {page_fields}
    <br><button class="btn">حفظ الإعدادات</button></form>
    {tg_html}""")

@app.post("/admin/settings")
async def admin_settings_save(request: Request):
    form = await request.form()
    if not check_csrf(request, form.get("csrf", "")): return HTMLResponse("CSRF", status_code=403)
    with closing(db()) as c:
        for k in ["store_name", "vodafone_number", "instapay_number", "whatsapp_number"]:
            v = str(form.get(k, "")).strip()[:100]
            if k == "store_name" and not v: v = "الخريصي"
            c.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, v))
        try:
            _thr = float(form.get("free_shipping_threshold") or 0)
            if math.isfinite(_thr):
                c.execute("""INSERT INTO settings(key,value) VALUES('free_shipping_threshold_cents',?)
                             ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
                          (str(max(0, min(int(round(_thr * 100)), 100_000_000))),))
        except (TypeError, ValueError):
            pass
        for g in GOVERNORATES:
            raw = form.get(f"fee::{g}")
            try:
                raw_f = float(raw)
                if not math.isfinite(raw_f): continue
                fee = max(0, min(int(round(raw_f * 100)), 10_000_000))
            except (TypeError, ValueError): continue
            active = 1 if form.get(f"active::{g}") else 0
            c.execute("UPDATE governorates SET fee_cents=?,active=? WHERE name=?", (fee, active, g))
        for slug in TRUST_PAGES:
            for lg in ("ar", "en"):
                v = str(form.get(f"page::{slug}::{lg}", "")).strip()[:8000]
                c.execute("""INSERT INTO settings(key,value) VALUES(?,?)
                    ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
                    (f"page_{slug}_{lg}", v))
        c.commit()
    return RedirectResponse("/admin/settings", status_code=303)



# ---------- صفحات الثقة وPWA ----------
@app.get("/reviews")
def all_reviews_page(request: Request):
    lang = lang_of(request)
    with closing(db()) as c:
        store = setting(c, "store_name")
        rows = c.execute("""SELECT r.rating,r.comment,r.created_at,r.product_id,
            p.name product_name,p.published,u.name FROM reviews r
            JOIN products p ON p.id=r.product_id JOIN users u ON u.id=r.user_id
            WHERE r.hidden=0 ORDER BY r.id DESC LIMIT 100""").fetchall()
        agg = c.execute("SELECT COALESCE(AVG(rating),0),COUNT(*) FROM reviews WHERE hidden=0").fetchone()
    user = current_user(request)
    if rows:
        def _item(r):
            pname = esc(r["product_name"])
            if r["published"]:
                pname = f'<a href="/product/{r["product_id"]}#reviews">{pname}</a>'
            return (f'<div class="review">{stars_html(r["rating"], 1, lang)}'
                    f'<b>{esc(r["name"].split()[0])}</b> '
                    f'<span class="verified-badge">{t(lang,"verified_purchase")}</span>'
                    f'<div>{pname}</div><div>{esc(r["comment"])}</div>'
                    f'<small class="muted">{esc(r["created_at"][:10])}</small></div>')
        items = "".join(_item(r) for r in rows)
        content = f'<div class="box">{stars_html(float(agg[0]), int(agg[1]), lang)}{items}</div>'
    else:
        cta_label = t(lang, "rate_purchases") if user else t(lang, "login_to_review")
        cta_href = "/account#rate-purchases" if user else "/login?next=/reviews"
        content = ('<div class="box">' + empty_state("star", t(lang, "all_reviews_empty_title"),
                   t(lang, "all_reviews_empty_text"), cta_label, cta_href) + '</div>')
    body = (f'<h1>{icon("star",28)} {t(lang,"reviews")}</h1>'
            f'<p class="muted">{t(lang,"reviews_intro")}</p>{content}')
    return page(request, t(lang, "reviews"), body, store, user=user)

@app.get("/pages/{slug}")
def trust_page(request: Request, slug: str):
    lang = lang_of(request)
    if slug not in TRUST_PAGES:
        return HTMLResponse(t(lang, "not_found"), status_code=404)
    with closing(db()) as c:
        store = setting(c, "store_name")
        text = trust_page_text(c, slug, lang)
    paras = "".join(f"<p>{esc(p)}</p>" for p in text.split("\n\n") if p.strip())
    links = "".join(f'<a class="chip {"on" if x == slug else ""}" href="/pages/{x}">{t(lang,"pages_"+x)}</a>'
                    for x in TRUST_PAGES)
    body = f"<h1>{t(lang,'pages_'+slug)}</h1><div>{links}</div>" \
           f'<div class="box policy-body">{paras}</div>'
    return page(request, t(lang, "pages_"+slug), body, store, user=current_user(request))

@app.get("/offline")
def offline_page(request: Request):
    lang = lang_of(request)
    with closing(db()) as c: store = setting(c, "store_name")
    body = (f'<div class="box empty-state">{feather_deco()}'
            f'<div class="brand-mark-lg">{logo_svg(88)}</div>'
            f'<h1>{t(lang,"offline_title")}</h1><p class="muted">{t(lang,"offline_text")}</p>'
            f'<a class="btn" href="/">{t(lang,"home")}</a></div>')
    return page(request, t(lang, "offline_title"), body, store, user=current_user(request))

@app.get("/sw.js")
def service_worker():
    js = """
const CACHE='alkhuraisi-store-v1';
const STATIC=['/offline','/manifest.webmanifest','/static/fonts/cairo-arabic.woff2','/static/fonts/cairo-latin.woff2','/static/og-home.png','/static/brand/logo.svg','/static/brand/icon-192.png'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(CACHE).then(c=>c.addAll(STATIC)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{
  const req=e.request;
  if(req.method!=='GET')return;  // لا كاش لأي تعديل أبدًا
  const url=new URL(req.url);
  if(url.origin!==self.location.origin)return;
  if(url.pathname.startsWith('/static/')){  // ثابت: كاش أولًا
    e.respondWith(caches.match(req).then(hit=>hit||fetch(req).then(r=>{
      if(r.ok){const copy=r.clone();caches.open(CACHE).then(c=>c.put(req,copy))}return r})));
    return;
  }
  if(req.mode==='navigate'){  // صفحات: شبكة أولًا، وصفحة أوفلاين بهوية المتجر عند الانقطاع
    e.respondWith(fetch(req).catch(()=>caches.match('/offline')));
  }
});
"""
    return PlainTextResponse(js, media_type="application/javascript",
                             headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"})

# ---------- تقييمات موثقة وتنبيه توفر ----------
@app.post("/product/{pid}/review")
def submit_review(request: Request, pid: int, csrf: str = Form(""), order_id: int = Form(...),
                  rating: int = Form(...), comment: str = Form("")):
    from urllib.parse import quote as _q
    lang = lang_of(request)
    user = current_user(request)
    if not user: return RedirectResponse(f"/login?next=/product/{pid}", status_code=303)
    if not check_anon_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    if rating < 1 or rating > 5:
        return RedirectResponse(f"/product/{pid}?msg={_q(t(lang,'err_bad_data'))}", status_code=303)
    if rate_limited(f"review:{user['id']}", 10, 3600):
        return RedirectResponse(f"/product/{pid}?msg={_q(t(lang,'err_attempts'))}", status_code=303)
    with closing(db()) as c:
        # التقييم بس لطلب اتسلّم فعلًا وفيه المنتج، ومرة واحدة لكل منتج في الطلب
        ok = c.execute("""SELECT 1 FROM orders o JOIN order_items oi ON oi.order_id=o.id
            WHERE o.id=? AND o.user_id=? AND o.status='delivered' AND oi.product_id=?""",
            (order_id, user["id"], pid)).fetchone()
        if not ok:
            return RedirectResponse(f"/product/{pid}?msg={_q(t(lang,'review_not_eligible'))}", status_code=303)
        try:
            c.execute("""INSERT INTO reviews(product_id,user_id,order_id,rating,comment,created_at)
                         VALUES(?,?,?,?,?,?)""",
                      (pid, user["id"], order_id, rating, comment.strip()[:1000],
                       datetime.now(timezone.utc).isoformat()))
            c.commit()
        except sqlite3.IntegrityError:
            return RedirectResponse(f"/product/{pid}?msg={_q(t(lang,'review_not_eligible'))}", status_code=303)
    return RedirectResponse(f"/product/{pid}?msg={_q(t(lang,'review_done'))}", status_code=303)

@app.post("/product/{pid}/notify")
def notify_me(request: Request, pid: int, csrf: str = Form("")):
    from urllib.parse import quote as _q
    lang = lang_of(request)
    user = current_user(request)
    if not user: return RedirectResponse(f"/login?next=/product/{pid}", status_code=303)
    if not check_anon_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    with closing(db()) as c:
        p = c.execute("SELECT stock FROM products WHERE id=? AND published=1", (pid,)).fetchone()
        if not p: return HTMLResponse(t(lang, "not_found"), status_code=404)
        if p["stock"] <= 0:
            c.execute("INSERT OR IGNORE INTO stock_alerts(user_id,product_id,created_at) VALUES(?,?,?)",
                      (user["id"], pid, datetime.now(timezone.utc).isoformat()))
            c.commit()
    return RedirectResponse(f"/product/{pid}?msg={_q(t(lang,'notify_done'))}", status_code=303)

# ---------- دفتر العناوين ----------
@app.post("/account/addresses")
def address_add(request: Request, csrf: str = Form(""), label: str = Form(""),
                governorate: str = Form(""), city: str = Form(""), address: str = Form(""),
                phone: str = Form("")):
    from urllib.parse import quote as _q
    lang = lang_of(request)
    user = current_user(request)
    if not user: return RedirectResponse("/login?next=/account", status_code=303)
    if not check_anon_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    gov = governorate.strip() if governorate.strip() in GOVERNORATES else ""
    city, address = city.strip()[:100], address.strip()[:300]
    if not gov or len(city) < 2 or len(address) < 5:
        return RedirectResponse(f"/account?msg={_q(t(lang,'err_address'))}", status_code=303)
    with closing(db()) as c:
        n = c.execute("SELECT COUNT(*) FROM addresses WHERE user_id=?", (user["id"],)).fetchone()[0]
        if n >= 20:
            return RedirectResponse(f"/account?msg={_q(t(lang,'err_bad_data'))}", status_code=303)
        c.execute("""INSERT INTO addresses(user_id,label,governorate,city,address,phone,created_at)
                     VALUES(?,?,?,?,?,?,?)""",
                  (user["id"], label.strip()[:60] or "العنوان الأساسي", gov, city, address,
                   normalize_phone(phone) or "", datetime.now(timezone.utc).isoformat()))
        c.commit()
    return RedirectResponse(f"/account?msg={_q(t(lang,'msg_address_saved'))}", status_code=303)

@app.post("/account/addresses/{aid}/delete")
def address_delete(request: Request, aid: int, csrf: str = Form("")):
    user = current_user(request)
    if not user: return RedirectResponse("/login?next=/account", status_code=303)
    if not check_anon_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    with closing(db()) as c:
        c.execute("DELETE FROM addresses WHERE id=? AND user_id=?", (aid, user["id"]))
        c.commit()
    return RedirectResponse("/account", status_code=303)

# ---------- استرجاع/استبدال وفاتورة العميل ----------
@app.post("/account/orders/{oid}/return")
def return_request_create(request: Request, oid: int, csrf: str = Form(""),
                          kind: str = Form("return"), reason: str = Form(...)):
    from urllib.parse import quote as _q
    lang = lang_of(request)
    user = current_user(request)
    if not user: return RedirectResponse("/login?next=/account", status_code=303)
    if not check_anon_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    if kind not in ("return", "exchange") or len(reason.strip()) < 3:
        return RedirectResponse(f"/account/orders/{oid}?msg={_q(t(lang,'err_bad_data'))}", status_code=303)
    if rate_limited(f"return:{user['id']}", 10, 3600):
        return RedirectResponse(f"/account/orders/{oid}", status_code=303)
    with closing(db()) as c:
        o = c.execute("SELECT status FROM orders WHERE id=? AND user_id=?", (oid, user["id"])).fetchone()
        if not o: return HTMLResponse(t(lang, "not_found"), status_code=404)
        if o["status"] != "delivered":
            return RedirectResponse(f"/account/orders/{oid}", status_code=303)
        now = datetime.now(timezone.utc).isoformat()
        c.execute("""INSERT INTO return_requests(order_id,user_id,kind,reason,status,created_at,updated_at)
                     VALUES(?,?,?,?,'pending',?,?)""",
                  (oid, user["id"], kind, reason.strip()[:1000], now, now))
        c.commit()
    return RedirectResponse(f"/account/orders/{oid}?msg={_q(t(lang,'return_sent'))}", status_code=303)

def _invoice_body(lang, store, o, items, title):
    rows = "".join(f"<tr><td>{esc(i['product_name'])}{' — ' + esc(i['variant_label']) if i['variant_label'] else ''}</td><td>{i['qty']}</td>"
                   f"<td>{money(i['unit_price_cents'], lang)}</td>"
                   f"<td>{money(i['unit_price_cents']*i['qty'], lang)}</td></tr>" for i in items)
    discount_html = (f"{t(lang,'coupon_discount')} ({esc(o['coupon_code'])}): −{money(o['discount_cents'], lang)}<br>"
                     if o["discount_cents"] else "")
    return f"""<div class="invoice-head">{logo_svg(58)}<div><h1>{esc(title)}</h1><div class="invoice-store">{esc(store)}</div></div></div><div class="box">
    <p>{t(lang,'order_code')}: <b dir="ltr">{esc(order_label(o['order_no']))}</b><br>
    {t(lang,'order_date')}: {esc(o['created_at'][:10])}<br>
    {t(lang,'name_label')}: {esc(o['customer_name'])}<br>
    {t(lang,'mobile_plain')}: <span dir="ltr">{esc(o['phone'])}</span><br>
    {t(lang,'address_label')}: {esc(gov_label(o['governorate'], lang))} — {esc(o['city'])} — {esc(o['address'])}<br>
    {t(lang,'payment_label')}: {esc(pay_label(o['payment_method'], lang))}</p>
    <table><tr><th>{t(lang,'product')}</th><th>{t(lang,'qty')}</th><th>{t(lang,'price')}</th><th>{t(lang,'total')}</th></tr>{rows}</table>
    <p>{t(lang,'subtotal')}: {money(o['subtotal_cents'], lang)}<br>{discount_html}
    {t(lang,'shipping')}: {money(o['shipping_cents'], lang)}<br>
    {t(lang,'total')}: <b style="font-size:22px">{money(o['total_cents'], lang)}</b></p></div>
    <button class="btn no-print" onclick="window.print()">{t(lang,'print')}</button>"""

@app.get("/account/orders/{oid}/invoice")
def account_invoice(request: Request, oid: int):
    lang = lang_of(request)
    user = current_user(request)
    if not user: return RedirectResponse("/login?next=/account", status_code=303)
    with closing(db()) as c:
        store = setting(c, "store_name")
        o = c.execute("SELECT * FROM orders WHERE id=? AND user_id=?", (oid, user["id"])).fetchone()
        if not o: return HTMLResponse(t(lang, "not_found"), status_code=404)
        items = c.execute("SELECT * FROM order_items WHERE order_id=?", (oid,)).fetchall()
    return page(request, t(lang, "invoice"),
                _invoice_body(lang, store, o, items, t(lang, "invoice")), store, user=user)

@app.get("/admin/orders/{oid}/label")
def admin_shipping_label(request: Request, oid: int):
    if (g := admin_guard(request)): return g
    with closing(db()) as c:
        store = setting(c, "store_name")
        o = c.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
        if not o: return HTMLResponse("غير موجود", status_code=404)
        items = c.execute("SELECT * FROM order_items WHERE order_id=?", (oid,)).fetchall()
    due = money(o["total_cents"]) if o["payment_method"] == "cod" else "مدفوع / تحويل — " + money(o["total_cents"])
    body = _invoice_body("ar", store, o, items, "بوليصة شحن")
    body += f'<div class="box"><h2>المطلوب عند الاستلام: {esc(due)}</h2></div>'
    return admin_layout(request, "بوليصة شحن", body)

# ---------- أدمن: استرجاع، تقييمات، تحليلات ----------
@app.get("/admin/returns")
def admin_returns(request: Request):
    if (g := admin_guard(request)): return g
    csrf = csrf_token(request)
    with closing(db()) as c:
        rows = c.execute("""SELECT rr.*,o.order_no,u.name,u.email FROM return_requests rr
            JOIN orders o ON o.id=rr.order_id JOIN users u ON u.id=rr.user_id
            ORDER BY rr.id DESC LIMIT 200""").fetchall()
    trs = ""
    for r in rows:
        opts = "".join(f'<option value="{k}" {"selected" if r["status"]==k else ""}>{v}</option>'
                       for k, v in RETURN_STATUSES.items())
        trs += f"""<tr><td dir="ltr">{esc(order_label(r['order_no']))}</td><td>{esc(r['name'])}</td>
        <td>{'استرجاع' if r['kind']=='return' else 'استبدال'}</td><td>{esc(r['reason'])}</td>
        <td>{esc(r['created_at'][:10])}</td>
        <td><form method="post" action="/admin/returns/{r['id']}/status">
        <input type="hidden" name="csrf" value="{csrf}"><select name="status">{opts}</select>
        <button>حفظ</button></form></td></tr>"""
    body = f"""<h1>طلبات الاسترجاع والاستبدال</h1><div class="box">
    <table><tr><th>رقم الطلب</th><th>العميل</th><th>النوع</th><th>السبب</th><th>التاريخ</th><th>الحالة</th></tr>
    {trs or '<tr><td colspan="6">لسه مفيش طلبات استرجاع</td></tr>'}</table></div>"""
    return admin_layout(request, "الاسترجاع", body)

@app.post("/admin/returns/{rid}/status")
def admin_return_status(request: Request, rid: int, csrf: str = Form(""), status: str = Form(...)):
    if not check_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    if status not in RETURN_STATUSES: return HTMLResponse("حالة غير صالحة", status_code=422)
    with closing(db()) as c:
        r = c.execute("""SELECT rr.*,o.order_no,u.email,u.email_verified,u.lang FROM return_requests rr
            JOIN orders o ON o.id=rr.order_id JOIN users u ON u.id=rr.user_id WHERE rr.id=?""",
            (rid,)).fetchone()
        if not r: return HTMLResponse("غير موجود", status_code=404)
        changed = r["status"] != status
        c.execute("UPDATE return_requests SET status=?,updated_at=? WHERE id=?",
                  (status, datetime.now(timezone.utc).isoformat(), rid))
        c.commit()
    if changed and r["email"] and r["email_verified"]:
        lang = r["lang"] if r["lang"] in ("ar", "en") else "ar"
        label = (RETURN_STATUSES if lang == "ar" else RETURN_STATUSES_EN)[status]
        ref = order_label(r["order_no"])
        subject = (f"تحديث طلب الاسترجاع لطلبك {ref}" if lang == "ar"
                   else f"Your return request for order {ref} was updated")
        text = (f"حالة طلب الاسترجاع/الاستبدال لطلبك {ref} بقت: {label}\n{SITE_URL}/account"
                if lang == "ar" else
                f"Your return/exchange request for order {ref} is now: {label}\n{SITE_URL}/account")
        inner = f"<p>{esc(text.split(chr(10))[0])}</p>"
        send_email_async(r["email"], subject, text,
                         email_shell(lang, inner, t(lang, "account"), f"{SITE_URL}/account"))
    return RedirectResponse("/admin/returns", status_code=303)

@app.get("/admin/reviews")
def admin_reviews(request: Request):
    if (g := admin_guard(request)): return g
    csrf = csrf_token(request)
    with closing(db()) as c:
        rows = c.execute("""SELECT r.*,p.name product_name,u.name user_name,o.order_no FROM reviews r
            JOIN products p ON p.id=r.product_id JOIN users u ON u.id=r.user_id
            JOIN orders o ON o.id=r.order_id ORDER BY r.id DESC LIMIT 200""").fetchall()
    trs = ""
    for r in rows:
        trs += f"""<tr><td>{esc(r['product_name'])}</td><td>{esc(r['user_name'])}</td>
        <td dir="ltr">{esc(order_label(r['order_no']))}</td><td>{'★'*r['rating']}</td>
        <td>{esc(r['comment'])}</td><td>{'مخفي' if r['hidden'] else 'ظاهر'}</td>
        <td><form method="post" action="/admin/reviews/{r['id']}/toggle" style="display:inline">
        <input type="hidden" name="csrf" value="{csrf}"><button>{'إظهار' if r['hidden'] else 'إخفاء'}</button></form>
        <form method="post" action="/admin/reviews/{r['id']}/delete" style="display:inline"
        onsubmit="return confirm('حذف التقييم؟')"><input type="hidden" name="csrf" value="{csrf}">
        <button class="btn-danger">حذف</button></form></td></tr>"""
    body = f"""<h1>تقييمات العملاء ⭐</h1><div class="box">
    <table><tr><th>المنتج</th><th>العميل</th><th>الطلب</th><th>النجوم</th><th>التعليق</th><th>الحالة</th><th></th></tr>
    {trs or '<tr><td colspan="7">لسه مفيش تقييمات</td></tr>'}</table></div>"""
    return admin_layout(request, "التقييمات", body)

@app.post("/admin/reviews/{rid}/toggle")
def admin_review_toggle(request: Request, rid: int, csrf: str = Form("")):
    if not check_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    with closing(db()) as c:
        c.execute("UPDATE reviews SET hidden=1-hidden WHERE id=?", (rid,)); c.commit()
    return RedirectResponse("/admin/reviews", status_code=303)

@app.post("/admin/reviews/{rid}/delete")
def admin_review_delete(request: Request, rid: int, csrf: str = Form("")):
    if not check_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    with closing(db()) as c:
        c.execute("DELETE FROM reviews WHERE id=?", (rid,)); c.commit()
    return RedirectResponse("/admin/reviews", status_code=303)

@app.get("/admin/analytics")
def admin_analytics(request: Request, days: int = 7):
    if (g := admin_guard(request)): return g
    days = 30 if days == 30 else 7
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    with closing(db()) as c:
        views = c.execute("""SELECT p.name,COUNT(*) n FROM analytics_events e
            JOIN products p ON p.id=e.product_id
            WHERE e.kind='product_view' AND e.created_at>=?
            GROUP BY e.product_id ORDER BY n DESC LIMIT 20""", (since,)).fetchall()
        carts = c.execute("""SELECT p.name,COUNT(*) n FROM analytics_events e
            JOIN products p ON p.id=e.product_id
            WHERE e.kind='add_to_cart' AND e.created_at>=?
            GROUP BY e.product_id ORDER BY n DESC LIMIT 20""", (since,)).fetchall()
        zero = c.execute("""SELECT query,COUNT(*) n FROM analytics_events
            WHERE kind='search_zero' AND created_at>=? AND query<>''
            GROUP BY query ORDER BY n DESC LIMIT 20""", (since,)).fetchall()
    def tbl(title, rows):
        trs = "".join(f"<tr><td>{esc(r[0])}</td><td>{r[1]}</td></tr>" for r in rows) \
            or '<tr><td colspan="2">لسه مفيش بيانات</td></tr>'
        return f'<div class="box"><h3>{title}</h3><table>{trs}</table></div>'
    body = f"""<h1>تحليلات المتجر 📈</h1>
    <p><a class="chip {'on' if days==7 else ''}" href="/admin/analytics?days=7">آخر 7 أيام</a>
    <a class="chip {'on' if days==30 else ''}" href="/admin/analytics?days=30">آخر 30 يوم</a></p>
    <p class="muted">بيانات داخلية بس: من غير تتبع خارجي ومن غير تخزين IP.</p>
    {tbl('مشاهدات المنتجات', views)}{tbl('إضافات للسلة', carts)}
    {tbl('كلمات بحث بلا نتائج', zero)}"""
    return admin_layout(request, "التحليلات", body)

# ---------- API خفيف: تحليلات + منتجات مختصرة (شوفت ده قبل كده) ----------
@app.post("/api/analytics/event")
async def analytics_event(request: Request):
    try: data = await request.json()
    except Exception: return JSONResponse({"ok": False}, status_code=400)
    if data.get("kind") != "add_to_cart":
        return JSONResponse({"ok": False}, status_code=422)
    try: pid = int(data.get("product_id"))
    except Exception: return JSONResponse({"ok": False}, status_code=422)
    if rate_limited(f"analytics:{client_ip(request)}", 120, 600):
        return JSONResponse({"ok": False}, status_code=429)
    with closing(db()) as c:
        exists = c.execute("SELECT 1 FROM products WHERE id=? AND published=1", (pid,)).fetchone()
    if exists: record_event("add_to_cart", product_id=pid)
    return {"ok": True}

@app.get("/api/search/suggest")
def search_suggest(request: Request, q: str = ""):
    """اقتراحات بحث فورية: منتجات مطابقة (اسم/براند/مشكلة/مكون) + كلمات مرتبطة.
    بحث عربي مطبّع مع مرادفات، ومن غير أي بيانات عميل."""
    if rate_limited(f"suggest:{client_ip(request)}", 180, 600):
        return JSONResponse({"items": [], "terms": []}, status_code=429)
    terms = search_terms(q)
    if not terms or len(terms[0]) < 2:
        return {"items": [], "terms": []}
    with closing(db()) as c:
        rows = c.execute("SELECT * FROM products WHERE published=1 ORDER BY (stock>0) DESC, id DESC").fetchall()
        matched = [r for r in rows if search_match(product_search_text(r), q)][:6]
        items = []
        for r in matched:
            imgs = [f for f in images_for(c, r["id"]) if (UPLOAD_DIR / f).exists()]
            items.append({"id": r["id"], "name": r["name"], "category": r["category"],
                          "brand": r["brand"] if "brand" in r.keys() else "",
                          "price_cents": r["price_cents"], "is_sample": bool(r["is_sample"]),
                          "image": imgs[0] if imgs else ""})
        vocab = set()
        for r in rows:
            for val in (r["concern"], r["category"]):
                if val:
                    vocab.add(val)
            vocab.update(split_tags(r["ingredient_tags"]))
        rel = [v for v in sorted(vocab) if any(t in normalize_ar(v) for t in terms)][:6]
    return {"items": items, "terms": rel}

@app.get("/api/products/brief")
def products_brief(ids: str = ""):
    wanted = []
    for part in ids.split(",")[:12]:
        try:
            pid = int(part)
            if pid > 0 and pid not in wanted: wanted.append(pid)
        except ValueError:
            continue
    items = []
    with closing(db()) as c:
        for pid in wanted:
            p = c.execute("SELECT * FROM products WHERE id=? AND published=1", (pid,)).fetchone()
            if not p: continue
            imgs = [f for f in images_for(c, pid) if (UPLOAD_DIR / f).exists()]
            avg, count = rating_summary(c, pid)
            vs = variants_for(c, pid)
            single = vs[0] if len(vs) == 1 else None
            items.append({"id": pid, "name": p["name"], "price_cents": p["price_cents"],
                          "stock": p["stock"], "image": imgs[0] if imgs else "",
                          "is_sample": bool(p["is_sample"]), "category": p["category"],
                          "variant_count": len(vs),
                          "variant_id": single["id"] if single else 0,
                          "variant_price_cents": single["price_cents"] if single else p["price_cents"],
                          "variant_stock": single["stock"] if single else p["stock"],
                          "variant_label": variant_label(single) if single else "",
                          "rating_avg": round(avg, 1), "rating_count": count})
    return {"items": items}

# ---------- ربط بوت أدمن تيليجرام ----------
@app.post("/admin/telegram/pair-code")
def admin_pair_code(request: Request, csrf: str = Form("")):
    if not check_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(8))
    with closing(db()) as c:
        c.execute("DELETE FROM pair_codes WHERE used=1 OR expires_at<?",
                  (datetime.now(timezone.utc).isoformat(),))
        c.execute("INSERT INTO pair_codes(code_hash,expires_at,used,created_at) VALUES(?,?,0,?)",
                  (hashlib.sha256(code.encode()).hexdigest(),
                   (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(),
                   datetime.now(timezone.utc).isoformat()))
        c.commit()
    return RedirectResponse(f"/admin/settings?pair={code}", status_code=303)

@app.post("/admin/telegram/unpair")
def admin_unpair(request: Request, csrf: str = Form("")):
    if not check_csrf(request, csrf): return HTMLResponse("CSRF", status_code=403)
    with closing(db()) as c:
        c.execute("DELETE FROM telegram_admin WHERE id=1"); c.commit()
    return RedirectResponse("/admin/settings", status_code=303)

# ---------- API داخلي لبوت الأدمن (localhost + سر، مش معرّض للإنترنت) ----------
def _internal_ok(request):
    secret = os.environ.get("INTERNAL_BOT_SECRET", "")
    given = request.headers.get("x-internal-secret", "")
    return bool(secret) and hmac.compare_digest(given, secret)

def _bot_admin_ok(c, tgid):
    try: tgid = int(tgid)
    except (TypeError, ValueError): return False
    return paired_admin_id(c) == tgid

def _order_payload(c, o):
    items = [dict(r) for r in c.execute(
        "SELECT product_id,product_name,unit_price_cents,qty FROM order_items WHERE order_id=?",
        (o["id"],))]
    return {"id": o["id"], "order_no": o["order_no"], "status": o["status"],
            "customer_name": o["customer_name"], "phone": o["phone"],
            "governorate": o["governorate"], "city": o["city"], "address": o["address"],
            "notes": o["notes"], "payment_method": o["payment_method"],
            "subtotal_cents": o["subtotal_cents"], "discount_cents": o["discount_cents"],
            "coupon_code": o["coupon_code"], "shipping_cents": o["shipping_cents"],
            "total_cents": o["total_cents"], "created_at": o["created_at"], "items": items}

@app.post("/internal/bot/pair")
async def internal_pair(request: Request):
    if not _internal_ok(request): return JSONResponse({"ok": False}, status_code=403)
    try: data = await request.json()
    except Exception: return JSONResponse({"ok": False}, status_code=400)
    code = str(data.get("code", "")).strip().upper()
    try: tgid = int(data.get("telegram_user_id"))
    except (TypeError, ValueError): return JSONResponse({"ok": False}, status_code=422)
    if rate_limited(f"pair:{tgid}", 10, 3600):
        return JSONResponse({"ok": False, "error": "rate"}, status_code=429)
    code_hash = hashlib.sha256(code.encode()).hexdigest()
    with closing(db()) as c:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute("""SELECT id FROM pair_codes WHERE code_hash=? AND used=0 AND expires_at>?
                           ORDER BY id DESC LIMIT 1""",
                        (code_hash, datetime.now(timezone.utc).isoformat())).fetchone()
        if not row:
            c.rollback(); return JSONResponse({"ok": False, "error": "bad_code"}, status_code=422)
        cur = c.execute("UPDATE pair_codes SET used=1 WHERE id=? AND used=0", (row["id"],))
        if cur.rowcount != 1:
            c.rollback(); return JSONResponse({"ok": False, "error": "bad_code"}, status_code=422)
        c.execute("""INSERT INTO telegram_admin(id,telegram_user_id,paired_at) VALUES(1,?,?)
                     ON CONFLICT(id) DO UPDATE SET telegram_user_id=excluded.telegram_user_id,
                     paired_at=excluded.paired_at""",
                  (tgid, datetime.now(timezone.utc).isoformat()))
        c.commit()
    audit_bot(tgid, "pair", "")
    return {"ok": True}

@app.get("/internal/bot/me")
def internal_me(request: Request, telegram_user_id: int = 0):
    if not _internal_ok(request): return JSONResponse({"ok": False}, status_code=403)
    with closing(db()) as c:
        return {"ok": True, "paired": _bot_admin_ok(c, telegram_user_id)}

@app.get("/internal/bot/orders")
def internal_orders(request: Request, telegram_user_id: int = 0, scope: str = "pending"):
    if not _internal_ok(request): return JSONResponse({"ok": False}, status_code=403)
    with closing(db()) as c:
        if not _bot_admin_ok(c, telegram_user_id):
            return JSONResponse({"ok": False}, status_code=403)
        if scope == "today":
            cairo = ZoneInfo("Africa/Cairo")
            start = datetime.now(cairo).replace(hour=0, minute=0, second=0, microsecond=0)
            rows = c.execute("SELECT * FROM orders WHERE created_at>=? ORDER BY id DESC LIMIT 30",
                             (start.astimezone(timezone.utc).isoformat(),)).fetchall()
        else:
            rows = c.execute("""SELECT * FROM orders WHERE status IN ('new','confirmed','preparing')
                                ORDER BY id ASC LIMIT 30""").fetchall()
        return {"ok": True, "orders": [_order_payload(c, o) for o in rows]}

@app.get("/internal/bot/order/{order_no}")
def internal_order(request: Request, order_no: int, telegram_user_id: int = 0):
    if not _internal_ok(request): return JSONResponse({"ok": False}, status_code=403)
    with closing(db()) as c:
        if not _bot_admin_ok(c, telegram_user_id):
            return JSONResponse({"ok": False}, status_code=403)
        o = c.execute("SELECT * FROM orders WHERE order_no=?", (order_no,)).fetchone()
        if not o: return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)
        return {"ok": True, "order": _order_payload(c, o)}

@app.post("/internal/bot/order/{order_no}/status")
async def internal_order_status(request: Request, order_no: int):
    if not _internal_ok(request): return JSONResponse({"ok": False}, status_code=403)
    try: data = await request.json()
    except Exception: return JSONResponse({"ok": False}, status_code=400)
    tgid = data.get("telegram_user_id")
    status = str(data.get("status", ""))
    with closing(db()) as c:
        if not _bot_admin_ok(c, tgid):
            return JSONResponse({"ok": False}, status_code=403)
        o = c.execute("SELECT id FROM orders WHERE order_no=?", (order_no,)).fetchone()
        if not o: return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)
        oid = o["id"]
    res = apply_order_status(oid, status, strict=True)
    audit_bot(tgid, "order_status", f"#{order_no} -> {status} ok={res['ok']} changed={res.get('changed')}")
    if not res["ok"]:
        return JSONResponse({"ok": False, "error": res["error"],
                             "order": _order_payload_safe(order_no)}, status_code=409)
    return {"ok": True, "changed": res["changed"], "order": _order_payload_safe(order_no)}

def _order_payload_safe(order_no):
    with closing(db()) as c:
        o = c.execute("SELECT * FROM orders WHERE order_no=?", (order_no,)).fetchone()
        return _order_payload(c, o) if o else None

@app.get("/internal/bot/products")
def internal_products(request: Request, telegram_user_id: int = 0):
    if not _internal_ok(request): return JSONResponse({"ok": False}, status_code=403)
    with closing(db()) as c:
        if not _bot_admin_ok(c, telegram_user_id):
            return JSONResponse({"ok": False}, status_code=403)
        rows = c.execute("SELECT id,name,price_cents,stock,published FROM products ORDER BY id DESC LIMIT 100").fetchall()
        return {"ok": True, "products": [dict(r) for r in rows]}

@app.post("/internal/bot/product/{pid}/stock")
async def internal_product_stock(request: Request, pid: int):
    if not _internal_ok(request): return JSONResponse({"ok": False}, status_code=403)
    try: data = await request.json()
    except Exception: return JSONResponse({"ok": False}, status_code=400)
    tgid = data.get("telegram_user_id")
    with closing(db()) as c:
        if not _bot_admin_ok(c, tgid):
            return JSONResponse({"ok": False}, status_code=403)
        c.execute("BEGIN IMMEDIATE")
        p = c.execute("SELECT stock FROM products WHERE id=?", (pid,)).fetchone()
        if not p:
            c.rollback(); return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)
        old = p["stock"]
        if data.get("set") is not None:
            try: new = int(data["set"])
            except (TypeError, ValueError):
                c.rollback(); return JSONResponse({"ok": False, "error": "bad_qty"}, status_code=422)
        else:
            try: delta = int(data.get("delta", 0))
            except (TypeError, ValueError):
                c.rollback(); return JSONResponse({"ok": False, "error": "bad_qty"}, status_code=422)
            if delta == 0 or abs(delta) > 100000:
                c.rollback(); return JSONResponse({"ok": False, "error": "bad_qty"}, status_code=422)
            new = old + delta
        if new < 0 or new > 1000000:
            c.rollback(); return JSONResponse({"ok": False, "error": "bad_qty"}, status_code=422)
        _p = c.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
        _v = ensure_variant(c, _p)
        c.execute("UPDATE product_variants SET stock=? WHERE id=?", (new, _v["id"]))
        sync_product_aggregate(c, pid)
        row = c.execute("SELECT id,name,price_cents,stock,published FROM products WHERE id=?", (pid,)).fetchone()
        c.commit()
    audit_bot(tgid, "product_stock", f"product {pid}: {old} -> {new}")
    if old == 0 and new > 0:
        process_stock_alerts(pid)
    return {"ok": True, "product": dict(row)}

@app.post("/internal/bot/product/{pid}/price")
async def internal_product_price(request: Request, pid: int):
    if not _internal_ok(request): return JSONResponse({"ok": False}, status_code=403)
    try: data = await request.json()
    except Exception: return JSONResponse({"ok": False}, status_code=400)
    tgid = data.get("telegram_user_id")
    try: cents = int(data.get("price_cents"))
    except (TypeError, ValueError):
        return JSONResponse({"ok": False, "error": "bad_price"}, status_code=422)
    if cents < 0 or cents > 1000000000:
        return JSONResponse({"ok": False, "error": "bad_price"}, status_code=422)
    with closing(db()) as c:
        if not _bot_admin_ok(c, tgid):
            return JSONResponse({"ok": False}, status_code=403)
        _p = c.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
        if not _p:
            c.rollback(); return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)
        _v = ensure_variant(c, _p)
        c.execute("UPDATE product_variants SET price_cents=? WHERE id=?", (cents, _v["id"]))
        sync_product_aggregate(c, pid)
        cur = c.execute("SELECT 1 FROM products WHERE id=?", (pid,))
        if cur.rowcount != 1:
            c.rollback(); return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)
        row = c.execute("SELECT id,name,price_cents,stock,published FROM products WHERE id=?", (pid,)).fetchone()
        c.commit()
    audit_bot(tgid, "product_price", f"product {pid}: {cents}")
    return {"ok": True, "product": dict(row)}

@app.post("/internal/bot/product/{pid}/toggle")
async def internal_product_toggle(request: Request, pid: int):
    if not _internal_ok(request): return JSONResponse({"ok": False}, status_code=403)
    try: data = await request.json()
    except Exception: return JSONResponse({"ok": False}, status_code=400)
    tgid = data.get("telegram_user_id")
    with closing(db()) as c:
        if not _bot_admin_ok(c, tgid):
            return JSONResponse({"ok": False}, status_code=403)
        cur = c.execute("UPDATE products SET published=1-published WHERE id=?", (pid,))
        if cur.rowcount != 1:
            c.rollback(); return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)
        row = c.execute("SELECT id,name,price_cents,stock,published FROM products WHERE id=?", (pid,)).fetchone()
        c.commit()
    audit_bot(tgid, "product_toggle", f"product {pid}: published={row['published']}")
    if row["published"] and row["stock"] > 0:
        process_stock_alerts(pid)
    return {"ok": True, "product": dict(row)}

@app.get("/internal/bot/stats")
def internal_stats(request: Request, telegram_user_id: int = 0):
    if not _internal_ok(request): return JSONResponse({"ok": False}, status_code=403)
    cairo = ZoneInfo("Africa/Cairo")
    start = datetime.now(cairo).replace(hour=0, minute=0, second=0, microsecond=0)
    today_utc = start.astimezone(timezone.utc).isoformat()
    with closing(db()) as c:
        if not _bot_admin_ok(c, telegram_user_id):
            return JSONResponse({"ok": False}, status_code=403)
        q = lambda sql, a=(): c.execute(sql, a).fetchone()[0]
        low = [dict(r) for r in c.execute(
            "SELECT name,stock FROM products WHERE published=1 AND stock<=3 ORDER BY stock,id")]
        return {"ok": True,
                "sales_today_cents": q("SELECT COALESCE(SUM(total_cents),0) FROM orders WHERE status<>'cancelled' AND created_at>=?", (today_utc,)),
                "orders_today": q("SELECT COUNT(*) FROM orders WHERE created_at>=?", (today_utc,)),
                "pending": q("SELECT COUNT(*) FROM orders WHERE status='new'"),
                "sales_total_cents": q("SELECT COALESCE(SUM(total_cents),0) FROM orders WHERE status<>'cancelled'"),
                "orders_total": q("SELECT COUNT(*) FROM orders"),
                "low_stock": low}


@app.get("/robots.txt")
def robots():
    return PlainTextResponse(f"User-agent: *\nAllow: /\nDisallow: /admin\nDisallow: /account\nDisallow: /checkout\nSitemap: {SITE_URL}/sitemap.xml\n")

@app.get("/sitemap.xml")
def sitemap():
    with closing(db()) as c:
        ids = [r[0] for r in c.execute("SELECT id FROM products WHERE published=1 ORDER BY id")]
    urls = ["/", "/quiz", "/wishlist", "/track", "/reviews"] + [f"/pages/{x}" for x in TRUST_PAGES] + [f"/product/{i}" for i in ids]
    def entry(u):
        alt = "".join(f'<xhtml:link rel="alternate" hreflang="{l}" href="{SITE_URL}{u}?lang={l}"/>'
                      for l in ("ar", "en"))
        return f"<url><loc>{SITE_URL}{u}</loc>{alt}</url>"
    body = "".join(entry(u) for u in urls)
    return PlainTextResponse(f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        f'xmlns:xhtml="http://www.w3.org/1999/xhtml">{body}</urlset>',
        media_type="application/xml")

@app.get("/manifest.webmanifest")
def manifest():
    with closing(db()) as c: store = setting(c, "store_name")
    return JSONResponse({"name": store, "short_name": store, "id": "/", "scope": "/", "start_url": "/", "display": "standalone",
                         "dir": "rtl", "lang": "ar", "background_color": "#fff7f8", "theme_color": "#e2607f",
                         "icons": [{"src": "/static/brand/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"}, {"src": "/static/brand/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"}, {"src": "/static/brand/logo.svg", "sizes": "any", "type": "image/svg+xml", "purpose": "any"}]})

@app.get("/healthz")
def healthz(): return {"ok": True}

@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    if request.url.path.startswith("/api/"):
        return JSONResponse({"detail": "not found"}, status_code=exc.status_code)
    lang = lang_of(request)
    try:
        with closing(db()) as c: store = setting(c, "store_name")
    except Exception:
        store = "الخريصي"
    if exc.status_code == 404:
        body = (f'<div class="box empty-state">{feather_deco()}'
                f'<div class="brand-mark-lg">{logo_svg(88)}</div>'
                f'<h1>{t(lang,"page_not_found")}</h1><p class="muted">{t(lang,"page_not_found_text")}</p>'
                f'<a class="btn" href="/">{t(lang,"home")}</a></div>')
        resp = page(request, t(lang, "page_not_found"), body, store, user=current_user(request))
        resp.status_code = 404
        return resp
    return PlainTextResponse("Error", status_code=exc.status_code)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8000")))

