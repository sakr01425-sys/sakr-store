"""اختبارات متجر «الخريصي» (منتجات تجريبية، variants، فلاتر، كويز).

نفس بيئة test_store: قاعدة الاختبار المشتركة تُنشأ عند الاستيراد.
كل اختبار ينشئ بياناته بنفسه بأسماء/إيميلات/أكواد فريدة، ولا يعتمد على
ترتيب اختبارات الملفات الأخرى. اختبار حذف المنتجات التجريبية آخر اختبار
في الملف عمدًا لأنه يمسح المزروعات.
"""
import os, re, sqlite3, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_store import store, SENT_EMAILS  # noqa: F401  (SENT_EMAILS لنمط المجلد)
from fastapi.testclient import TestClient

DB = os.environ["DB_PATH"]
_seq = [0]

CATEGORIES = ("عناية بالبشرة", "عناية بالشعر", "مكياج", "عطور", "عناية بالجسم")


def _db(sql, args=()):
    with sqlite3.connect(DB) as c:
        r = c.execute(sql, args).fetchall()
        c.commit()
        return r


def _one(sql, args=()):
    rows = _db(sql, args)
    return rows[0] if rows else None


def _next():
    _seq[0] += 1
    return _seq[0]


def make_user():
    """عميل مؤكد الإيميل بجلسة جاهزة (نفس أسلوب test_store_features محليًا)."""
    n = _next()
    email = f"cosmetics{n}@test.example"
    phone = f"0127777{n:04d}"
    _db("""INSERT INTO users(name,phone,password_hash,created_at,email,email_verified,lang)
           VALUES(?,?,?,?,?,1,'ar')""",
        (f"عميلة خريصي {n}", phone, store.hash_password("test-pass-123"),
         "2026-01-01", email))
    uid = _one("SELECT id FROM users WHERE email=?", (email,))[0]
    c = TestClient(store.app)
    c.cookies.set("customer_session", store.make_customer_session(uid, 0))
    c.cookies.set("csrf_token", "testcsrf")
    return uid, c, phone


def make_product(name, category="عناية بالبشرة", price=10000, stock=0,
                 skin_type="", hair_type="", concern="", is_sample=0, published=1):
    _db("""INSERT INTO products(name,description,category,price_cents,stock,published,
           created_at,skin_type,hair_type,concern,ingredients,usage,warnings,is_sample)
           VALUES(?,?,?,?,?,?, '2026-01-01',?,?,?,'مكونات اختبار','طريقة استخدام','تحذير اختبار',?)""",
        (name, "وصف " + name, category, price, stock, published,
         skin_type, hair_type, concern, is_sample))
    return _one("SELECT MAX(id) FROM products")[0]


def make_variant(pid, price=10000, stock=5, shade_name="", shade_hex="",
                 size_label="", sort=1, active=1):
    n = _next()
    _db("""INSERT INTO product_variants(product_id,shade_name,shade_hex,size_label,
           price_cents,stock,sku,sort,active)
           VALUES(?,?,?,?,?,?,?,?,?)""",
        (pid, shade_name, shade_hex, size_label, price, stock,
         f"COS-TEST-{n}", sort, active))
    return _one("SELECT MAX(id) FROM product_variants")[0]


def make_cosmetic(name, variants, **product_kw):
    """منتج + variants؛ مخزون المنتج = مجموع مخزون الـvariants من البداية."""
    product_kw.setdefault("stock", sum(v.get("stock", 5) for v in variants))
    pid = make_product(name, **product_kw)
    vids = [make_variant(pid, sort=i + 1, **v) for i, v in enumerate(variants)]
    return pid, vids


def variant_stock(vid):
    return _one("SELECT stock FROM product_variants WHERE id=?", (vid,))[0]


def product_stock(pid):
    return _one("SELECT stock FROM products WHERE id=?", (pid,))[0]


def order_payload(phone, items, **extra):
    payload = {"customer_name": "عميلة خريصي", "phone": phone,
               "governorate": "القاهرة", "city": "مدينة نصر",
               "address": "شارع الاختبار رقم 1", "notes": "",
               "payment_method": "cod", "items": items}
    payload.update(extra)
    return payload


def admin_client():
    c = TestClient(store.app)
    r = c.post("/admin/login", data={"password": "test-admin-pass"},
               follow_redirects=False)
    assert r.status_code == 303
    return c


def admin_csrf(c, *paths):
    for path in paths or ("/admin/products",):
        m = re.search(r'name="csrf" value="([^"]+)"', c.get(path).text)
        if m:
            return m.group(1)
    raise AssertionError(f"no csrf token on {paths}")


# ---------- المنتجات التجريبية المزروعة ----------
def test_seeded_sample_catalog_shape():
    rows = _db("SELECT id,category FROM products WHERE is_sample=1")
    assert 22 <= len(rows) <= 26, rows  # كتالوج تجريبي موسّع ~24 منتجًا
    assert set(CATEGORIES) <= {r[1] for r in rows}
    from collections import Counter
    per_cat = Counter(r[1] for r in rows)
    for cat in CATEGORIES:  # تنوع حقيقي: كل قسم ممثل بعدة منتجات
        assert per_cat[cat] >= 3, (cat, per_cat)
    # براند/مكونات بارزة/استخدام/تحذيرات مملوءة في أغلب الكتالوج التجريبي
    filled = _one("""SELECT COUNT(*) FROM products WHERE is_sample=1
                     AND brand<>'' AND ingredient_tags<>''
                     AND usage<>'' AND warnings<>'' AND ingredients<>''""")[0]
    assert filled >= len(rows) - 2, filled
    # كريم أساس بدرجات متعددة لها hex (درجات واقعية)
    fnd = _one("""SELECT COUNT(*) FROM product_variants v
                  JOIN products p ON p.id=v.product_id
                  WHERE p.is_sample=1 AND p.name LIKE '%أساس%' AND v.shade_hex<>''""")[0]
    assert fnd >= 3, fnd
    for pid, _cat in rows:
        n = _one("SELECT COUNT(*) FROM product_variants WHERE product_id=? AND active=1",
                 (pid,))[0]
        assert n >= 1, f"sample product {pid} has no variant"
    # منتج واحد على الأقل (أحمر شفاه/ملمع) بعدة درجات لها shade_hex
    multi = _one("""SELECT product_id, COUNT(*) FROM product_variants
                    WHERE shade_hex<>'' GROUP BY product_id
                    HAVING COUNT(*)>=2 ORDER BY COUNT(*) DESC LIMIT 1""")
    assert multi, "no multi-shade sample product"


def test_home_shows_brand_sample_label_and_categories():
    html = TestClient(store.app).get("/").text
    assert "الخريصي" in html
    assert "تجريبي للمعاينة" in html
    # بانر النشر التجريبي، لا صياغة «معاينة محلية»
    assert "نسخة تجريبية — المنتجات المعروضة للمعاينة فقط وليست للبيع بعد" in html
    assert "معاينة محلية" not in html
    for cat in CATEGORIES:
        assert cat in html, cat


def test_sample_product_page_shows_shade_swatches_and_label():
    row = _one("""SELECT p.id FROM products p
                  JOIN product_variants v ON v.product_id=p.id
                  WHERE p.is_sample=1 AND v.shade_hex<>''
                  GROUP BY p.id HAVING COUNT(v.id)>=2 LIMIT 1""")
    assert row, "no seeded multi-shade product"
    pid = row[0]
    shades = _db("""SELECT shade_name,shade_hex FROM product_variants
                    WHERE product_id=? AND shade_hex<>''""", (pid,))
    html = TestClient(store.app).get(f"/product/{pid}").text
    assert "تجريبي للمعاينة" in html
    for shade_name, shade_hex in shades:
        assert shade_hex.lower() in html.lower(), shade_hex
        if shade_name:
            assert shade_name in html, shade_name
    assert "swatch" in html.lower() or shades[0][1].lower() in html.lower()


# ---------- فلاتر الرئيسية والبحث ----------
def test_home_filters_by_category_skin_and_concern():
    # قيم الفلاتر من المزروعات نفسها حتى لا نفترض مفردات (عربي/إنجليزي)
    seed = _one("""SELECT category,skin_type,concern FROM products
                   WHERE is_sample=1 AND skin_type<>'' AND concern<>''
                   LIMIT 1""")
    assert seed, "seeded products need skin_type and concern values"
    cat, skin, concern = seed
    pid, _ = make_cosmetic(
        "خريصي-اختبار-منتج-فلترة",
        [{"price": 9000, "stock": 3}],
        category=cat, skin_type=skin, concern=concern)
    make_cosmetic(
        "خريصي-اختبار-منتج-تحكم-فلترة",
        [{"price": 9000, "stock": 3}],
        category="قسم-تحكم-خريصي", skin_type="نوع-تحكم-خريصي",
        concern="مشكلة-تحكم-خريصي")
    guest = TestClient(store.app)
    for params in ({"cat": cat}, {"skin": skin}, {"concern": concern}):
        html = guest.get("/", params=params).text
        assert "خريصي-اختبار-منتج-فلترة" in html, params
        assert ">خريصي-اختبار-منتج-تحكم-فلترة</a>" not in html, params


def test_home_arabic_search():
    make_cosmetic("زبدة الشيا الخريصي الفريدة",
                  [{"price": 8000, "stock": 3}], category="عناية بالبشرة")
    make_cosmetic("خريصي-اختبار-منتج-لا-يظهر-في-البحث",
                  [{"price": 8000, "stock": 3}], category="عناية بالبشرة")
    guest = TestClient(store.app)
    html = guest.get("/", params={"q": "الشيا"}).text
    assert "زبدة الشيا الخريصي الفريدة" in html
    assert ">خريصي-اختبار-منتج-لا-يظهر-في-البحث</a>" not in html


# ---------- السلة: السعر والمخزون من الـvariant ----------
def test_cart_check_uses_variant_price_stock_and_shade_name():
    # سعر المنتج مختلف عمدًا عن سعر الـvariant لإثبات مصدر السعر
    pid, (v1, v2) = make_cosmetic(
        "خريصي-اختبار-أحمر-شفاه-سلة",
        [{"price": 12300, "stock": 4, "shade_name": "وردي فاتح",
          "shade_hex": "#e8a0b4"},
         {"price": 14500, "stock": 2, "shade_name": "أحمر غامق",
          "shade_hex": "#8b1a2b"}],
        category="مكياج", price=11100)
    guest = TestClient(store.app)
    r = guest.post("/api/cart/check", json={"items": [
        {"product_id": pid, "variant_id": v2, "qty": 99}]})
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    assert len(items) == 1
    item = items[0]
    assert item["id"] == pid and item["variant_id"] == v2
    assert item["price"] == 14500 and item["stock"] == 2
    assert item["qty"] == 2  # الكمية مقصوصة على مخزون الـvariant
    assert "خريصي-اختبار-أحمر-شفاه-سلة" in item["name"]
    assert "أحمر غامق" in item["name"]  # الاسم يشمل الدرجة


def test_cart_check_default_variant_is_first_available():
    pid, (v_out, v_in) = make_cosmetic(
        "خريصي-اختبار-ملمع-افتراضي",
        [{"price": 7000, "stock": 0, "shade_name": "شفاف", "shade_hex": "#f5f5f5"},
         {"price": 7500, "stock": 3, "shade_name": "خوخي", "shade_hex": "#f2b28c"}],
        category="مكياج", price=7000)
    r = TestClient(store.app).post(
        "/api/cart/check", json={"items": [{"product_id": pid, "qty": 1}]})
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    assert len(items) == 1
    assert items[0]["variant_id"] == v_in  # أول متاح، لا أول واحد وخلاص
    assert items[0]["price"] == 7500 and items[0]["stock"] == 3


# ---------- الطلبات والـvariants ----------
def test_order_variant_server_price_deduction_sync_and_label():
    _uid, c, phone = make_user()
    pid, (v1, v2) = make_cosmetic(
        "خريصي-اختبار-سيروم-طلب",
        [{"price": 20000, "stock": 5, "size_label": "30 مل"},
         {"price": 30000, "stock": 7, "size_label": "50 مل"}],
        category="عناية بالبشرة", price=99900)
    assert product_stock(pid) == 12
    # price مرسل من العميل يجب تجاهله تمامًا
    r = c.post("/api/orders", json=order_payload(phone, [
        {"product_id": pid, "variant_id": v1, "qty": 2, "price": 1}]))
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["subtotal_cents"] == 40000
    assert j["total_cents"] == j["subtotal_cents"] - j.get("discount_cents", 0) \
        + j["shipping_cents"]
    assert variant_stock(v1) == 3 and variant_stock(v2) == 7
    assert product_stock(pid) == 10  # متزامن مع مجموع الـvariants
    item = _one("""SELECT oi.variant_id,oi.variant_label,oi.unit_price_cents,oi.qty
                   FROM order_items oi JOIN orders o ON o.id=oi.order_id
                   WHERE o.order_no=?""", (j["order_no"],))
    assert item[0] == v1 and "30 مل" in item[1]
    assert item[2] == 20000 and item[3] == 2


def test_order_over_variant_stock_409_without_deduction():
    uid, c, phone = make_user()
    pid, (v1, v2) = make_cosmetic(
        "خريصي-اختبار-كريم-تجاوز-مخزون",
        [{"price": 10000, "stock": 2, "shade_name": "فاتح", "shade_hex": "#f1d7c4"},
         {"price": 10000, "stock": 10, "shade_name": "غامق", "shade_hex": "#a9744f"}],
        category="مكياج")
    orders_before = _one("SELECT COUNT(*) FROM orders WHERE user_id=?", (uid,))[0]
    # الكمية أكبر من مخزون الدرجة المطلوبة رغم أن مخزون المنتج الكلي يكفي
    r = c.post("/api/orders", json=order_payload(phone, [
        {"product_id": pid, "variant_id": v1, "qty": 3}]))
    assert r.status_code == 409, r.text
    assert variant_stock(v1) == 2 and variant_stock(v2) == 10
    assert product_stock(pid) == 12
    assert _one("SELECT COUNT(*) FROM orders WHERE user_id=?", (uid,))[0] == orders_before


def test_order_idempotency_same_key_no_second_deduction():
    _uid, c, phone = make_user()
    pid, (v1,) = make_cosmetic(
        "خريصي-اختبار-عطر-تكرار",
        [{"price": 25000, "stock": 4, "size_label": "100 مل"}],
        category="عطور")
    payload = order_payload(
        phone, [{"product_id": pid, "variant_id": v1, "qty": 1}],
        idempotency_key="cosmetics-idem-variant-001")
    r1 = c.post("/api/orders", json=payload)
    assert r1.status_code == 200, r1.text
    r2 = c.post("/api/orders", json=payload)
    assert r2.status_code == 200, r2.text
    assert r2.json()["order_no"] == r1.json()["order_no"]
    assert variant_stock(v1) == 3 and product_stock(pid) == 3  # خصم واحد فقط
    n = _one("SELECT COUNT(*) FROM orders WHERE idempotency_key=?",
             ("cosmetics-idem-variant-001",))[0]
    assert n == 1


def test_admin_cancel_restores_variant_stock():
    _uid, c, phone = make_user()
    pid, (v1, v2) = make_cosmetic(
        "خريصي-اختبار-ماسك-إلغاء",
        [{"price": 15000, "stock": 6, "size_label": "عبوة صغيرة"},
         {"price": 22000, "stock": 4, "size_label": "عبوة كبيرة"}],
        category="عناية بالشعر")
    r = c.post("/api/orders", json=order_payload(phone, [
        {"product_id": pid, "variant_id": v2, "qty": 2}]))
    assert r.status_code == 200, r.text
    assert variant_stock(v2) == 2 and product_stock(pid) == 8
    oid = _one("SELECT id FROM orders WHERE order_no=?", (r.json()["order_no"],))[0]
    ac = admin_client()
    r = ac.post(f"/admin/orders/{oid}/status",
                data={"csrf": admin_csrf(ac, f"/admin/orders/{oid}",
                                         "/admin/products", "/admin/coupons"),
                      "status": "cancelled"},
                follow_redirects=False)
    assert r.status_code in (200, 303), r.text
    assert variant_stock(v2) == 4 and variant_stock(v1) == 6  # رجع للدرجة نفسها
    assert product_stock(pid) == 10


# ---------- كويز نوع البشرة ----------
def test_quiz_page_and_routine_with_cosmetic_disclaimer():
    # منتجات بمفردات عربية وإنجليزية حتى يعمل أيًّا كانت قيم التخزين
    make_cosmetic("خريصي-اختبار-مرطب-كويز",
                  [{"price": 12000, "stock": 3}],
                  category="عناية بالبشرة", skin_type="جافة", concern="جفاف")
    make_cosmetic("خريصي-اختبار-مرطب-كويز-بديل",
                  [{"price": 12000, "stock": 3}],
                  category="عناية بالبشرة", skin_type="dry", concern="dryness")
    guest = TestClient(store.app)
    r = guest.get("/quiz")
    assert r.status_code == 200 and "بشرة" in r.text
    html = ""
    for params in ({"skin": "جافة", "concern": "جفاف"},
                   {"skin": "dry", "concern": "dryness"},
                   {"skin": "dry", "concern": "جفاف"},
                   {"skin": "جافة", "concern": "dryness"}):
        html = guest.get("/quiz", params=params).text
        if "روتين" in html:
            break
    assert "روتين" in html
    assert any(s in html for s in (
        "إرشاد تجميلي", "مش تشخيص", "ليس تشخيص", "لا يغني", "إرشادي")), \
        "quiz routine needs a cosmetic-guidance disclaimer"


# ---------- كوبون بحد لكل عميل ----------
def test_coupon_max_uses_per_customer_one():
    _uid, c, phone = make_user()
    pid, (v1,) = make_cosmetic(
        "خريصي-اختبار-منتج-كوبون-شخصي",
        [{"price": 20000, "stock": 10}], category="عناية بالبشرة")
    _db("""INSERT INTO coupons(code,kind,value,min_subtotal_cents,expires_at,max_uses,
           max_uses_per_customer,used_count,active,created_at)
           VALUES('COSMETIC1PER','percent',10,0,'',0,1,0,1,'2026-01-01')""")
    payload = order_payload(phone, [{"product_id": pid, "variant_id": v1, "qty": 1}],
                            coupon_code="COSMETIC1PER")
    r = c.post("/api/orders", json=payload)
    assert r.status_code == 200, r.text
    assert r.json()["discount_cents"] == 2000
    # الطلب الثاني لنفس العميل: مرفوض، أو مقبول من غير خصم
    r = c.post("/api/orders", json=payload)
    if r.status_code == 200:
        assert r.json()["discount_cents"] == 0, r.text
    else:
        assert r.status_code == 422, r.text


# ---------- تتبع طلب عميل آخر ----------
def test_track_other_customer_variant_order_403_no_details():
    _uid, c, phone = make_user()
    pid, (v1,) = make_cosmetic(
        "خريصي-اختبار-منتج-تتبع-سري",
        [{"price": 18000, "stock": 3, "shade_name": "درجة سرية",
          "shade_hex": "#123456"}], category="مكياج")
    r = c.post("/api/orders", json=order_payload(phone, [
        {"product_id": pid, "variant_id": v1, "qty": 1}]))
    assert r.status_code == 200, r.text
    order_no = r.json()["order_no"]
    assert c.post("/api/track", json={"order_no": order_no}).status_code == 200
    _uid2, other, _phone2 = make_user()
    r = other.post("/api/track", json={"order_no": order_no})
    assert r.status_code == 403
    body = r.json()
    assert "items" not in body and "total_cents" not in body
    assert "خريصي-اختبار-منتج-تتبع-سري" not in r.text
    assert "درجة سرية" not in r.text


# ---------- الهوية: لا أثر لـSakr Store ----------
def test_no_sakr_store_branding_anywhere():
    guest = TestClient(store.app)
    pid = _one("SELECT id FROM products WHERE is_sample=1 ORDER BY id LIMIT 1")[0]
    for path in ("/", f"/product/{pid}", "/manifest.webmanifest", "/sw.js"):
        text = guest.get(path).text
        assert "Sakr Store" not in text, path
        assert "sakr-store" not in text, path
        assert "sakr store" not in text.lower(), path
    man = guest.get("/manifest.webmanifest").json()
    assert "الخريصي" in (man.get("name", "") + man.get("short_name", ""))


# ---------- إصلاحات بصرية: أقسام/صورة سيروم/شوفت ده قبل كده ----------
def test_visual_fixes_cat_tiles_serum_image_and_recent_cards():
    guest = TestClient(store.app)
    html = guest.get("/").text
    # كروت الأقسام: نص الوصف كتلة تلتف داخل الكارت على الموبايل
    assert ".cat-tile .ct-p{display:block" in html
    assert "grid-template-columns:repeat(2,minmax(0,1fr))" in html
    # صورة السيروم قطّارة موجودة فعليًا، وكل صور المنتجات التجريبية ملفات حقيقية
    serum = [p for p in store.SAMPLE_PRODUCTS if p[0] == "سيروم إشراقة"]
    assert serum and serum[0][3] == "sample-serum-dropper.jpg"
    for name, _d, _c, img, *_rest in store.SAMPLE_PRODUCTS:
        assert (store.UPLOAD_DIR / img).exists(), (name, img)
    assert "sample-serum-dropper.jpg" in html
    # «شوفت ده قبل كده»: سعر تجريبي وزر موحّد حسب الـvariants
    assert "اختاري الدرجة" in html and "أضف للسلة" in html
    assert "i.is_sample" in html and "addRecentBtn" in html
    pid = _one("SELECT id FROM products WHERE is_sample=1 AND name='سيروم إشراقة'")[0]
    item = guest.get(f"/api/products/brief?ids={pid}").json()["items"][0]
    assert item["is_sample"] is True
    assert item["image"] == "sample-serum-dropper.jpg"
    assert item["variant_count"] >= 2  # سيروم بحجمين => زر «اختاري الدرجة»
    single = _one("""SELECT p.id FROM products p JOIN product_variants v
                     ON v.product_id=p.id WHERE p.is_sample=1
                     GROUP BY p.id HAVING COUNT(v.id)=1 LIMIT 1""")[0]
    item1 = guest.get(f"/api/products/brief?ids={single}").json()["items"][0]
    assert item1["variant_count"] == 1 and item1["variant_id"] > 0
    assert item1["variant_stock"] >= 0 and item1["variant_price_cents"] > 0


# ---------- حذف التجريبي: آخر اختبار في الملف عمدًا ----------

# ---------- مزايا مستفادة من متاجر تجميل حقيقية (2026-12-29) ----------
def test_home_concern_tiles_and_trust_strip():
    c = TestClient(store.app)
    html = c.get("/").text
    assert "تسوقي حسب المشكلة" in html
    assert 'href="/?concern=' in html
    assert "trust-strip" in html and "الدفع عند الاستلام" in html
    assert "استرجاع واستبدال" in html


def test_brand_ingredient_hair_filters_and_card():
    n = _next()
    pid, _ = make_cosmetic(
        f"سيروم براند اختبار {n}",
        [{"price": 30000, "stock": 4, "size_label": "30 مل"},
         {"price": 45000, "stock": 3, "size_label": "50 مل"}],
        category="عناية بالبشرة", concern="بهتان")
    _db("UPDATE products SET brand=?, ingredient_tags=?, hair_type=? WHERE id=?",
        (f"براند{n}", "نياسيناميد، هيالورونيك", "جاف", pid))
    c = TestClient(store.app)
    for url in (f"/?brand=براند{n}", "/?ingredient=نياسيناميد", "/?hair=جاف"):
        html = c.get(url).text
        assert f"سيروم براند اختبار {n}" in html, url
    html = c.get(f"/?brand=براند{n}").text
    assert f"براند{n}" in html and "ابتداءً من" in html and "+2 أحجام" in html
    assert "اختاري الحجم" in html
    # فلتر براند غير موجود لا يُظهر المنتج
    assert f"سيروم براند اختبار {n}" not in c.get("/?brand=براند-غير-موجود").text


def test_search_suggest_api_and_synonyms():
    n = _next()
    pid, _ = make_cosmetic(f"غسول اقتراح اختبار {n}",
                           [{"price": 15000, "stock": 5}])
    c = TestClient(store.app)
    j = c.get("/api/search/suggest", params={"q": "غسول اقتراح"}).json()
    assert any(i["id"] == pid for i in j["items"]), j
    # مرادف مصري: منظف -> غسول
    j2 = c.get("/api/search/suggest", params={"q": "منظف اقتراح"}).json()
    assert any(i["id"] == pid for i in j2["items"]), j2
    assert c.get("/api/search/suggest", params={"q": "غ"}).json() == {"items": [], "terms": []}


def test_product_page_sticky_add_faq_and_ingredient_chips():
    n = _next()
    pid, _ = make_cosmetic(
        f"أحمر ثابت اختبار {n}",
        [{"price": 19000, "stock": 5, "shade_name": "وردي", "shade_hex": "#e88ca0"}],
        category="مكياج")
    _db("UPDATE products SET brand=?, ingredient_tags=? WHERE id=?",
        (f"براندثابت{n}", "فيتامين هـ", pid))
    html = TestClient(store.app).get(f"/product/{pid}").text
    assert 'id="stickyAdd"' in html and 'id="stickyAddBtn"' in html
    assert "#mobileCartBar{display:none!important}" in html
    assert "أسئلة سريعة" in html and "التوصيل والدفع إزاي؟" in html
    assert "ing-chips" in html and "فيتامين هـ" in html
    assert f"براندثابت{n}" in html


def test_free_shipping_threshold_server_side_and_cart_ui():
    n = _next()
    pid, vids = make_cosmetic(f"منتج شحن مجاني {n}",
                              [{"price": 60000, "stock": 5}])
    uid, c, phone = make_user()
    fee = _one("SELECT fee_cents FROM governorates WHERE name='القاهرة'")[0]
    try:
        _db("INSERT INTO settings(key,value) VALUES('free_shipping_threshold_cents','50000')"
            " ON CONFLICT(key) DO UPDATE SET value='50000'")
        # واجهة السلة: شريط تقدم + إضافات مقترحة
        cart_html = c.get("/cart").text
        assert "FREE_SHIP=50000" in cart_html and "ship-progress" in cart_html
        assert "كمّلي روتينك" in cart_html and 'id="crossSell"' in cart_html
        # فوق الحد: شحن مجاني من السيرفر مهما قال المتصفح
        r = c.post("/api/orders", json=order_payload(
            phone, [{"product_id": pid, "variant_id": vids[0], "qty": 1}],
            idempotency_key=f"freeship-{n}"))
        assert r.status_code == 200, r.text
        assert r.json()["shipping_cents"] == 0, r.json()
        # تحت الحد: رسم المحافظة كما هو
        _db("INSERT INTO settings(key,value) VALUES('free_shipping_threshold_cents','70000')"
            " ON CONFLICT(key) DO UPDATE SET value='70000'")
        r2 = c.post("/api/orders", json=order_payload(
            phone, [{"product_id": pid, "variant_id": vids[0], "qty": 1}],
            idempotency_key=f"paidship-{n}"))
        assert r2.status_code == 200, r2.text
        assert r2.json()["shipping_cents"] == fee, r2.json()
    finally:
        _db("INSERT INTO settings(key,value) VALUES('free_shipping_threshold_cents','0')"
            " ON CONFLICT(key) DO UPDATE SET value='0'")


def test_admin_settings_shows_free_shipping_field():
    c = admin_client()
    html = c.get("/admin/settings").text
    assert 'name="free_shipping_threshold"' in html
    assert "حد الشحن المجاني" in html


def test_zz_admin_delete_samples_last_removes_only_samples():
    sample_pid, _ = make_cosmetic(
        "خريصي-اختبار-تجريبي-للحذف",
        [{"price": 5000, "stock": 2}], category="عطور", is_sample=1)
    keep_pid, (keep_vid,) = make_cosmetic(
        "خريصي-اختبار-حقيقي-يبقى-بعد-حذف-التجريبي",
        [{"price": 5000, "stock": 2}], category="عطور", is_sample=0)
    ac = admin_client()
    page = ac.get("/admin/products")
    assert page.status_code == 200
    assert "/admin/products/delete-samples" in page.text
    r = ac.post("/admin/products/delete-samples",
                data={"csrf": admin_csrf(ac, "/admin/products")},
                follow_redirects=False)
    assert r.status_code in (200, 303), r.text
    assert _one("SELECT COUNT(*) FROM products WHERE id=?", (sample_pid,))[0] == 0
    assert _one("SELECT COUNT(*) FROM products WHERE is_sample=1")[0] == 0
    # المنتج غير التجريبي ودرجته باقيان كما هما
    assert _one("SELECT COUNT(*) FROM products WHERE id=?", (keep_pid,))[0] == 1
    assert variant_stock(keep_vid) == 2
