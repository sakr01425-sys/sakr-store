"""اختبارات إضافات المتجر وبوت الأدمن (نفس بيئة test_store، قاعدة اختبار فقط)."""
import hashlib, os, re, sqlite3, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_store import store, SENT_EMAILS
from fastapi.testclient import TestClient

os.environ["INTERNAL_BOT_SECRET"] = "test-internal-secret"
DB = os.environ["DB_PATH"]
_seq = [0]

def _db(sql, args=()):
    with sqlite3.connect(DB) as c:
        r = c.execute(sql, args).fetchall(); c.commit(); return r

def _one(sql, args=()):
    rows = _db(sql, args)
    return rows[0] if rows else None

def make_user(email=None):
    _seq[0] += 1
    n = _seq[0]
    email = email or f"feat{n}@test.example"
    uid = _db("""INSERT INTO users(name,phone,password_hash,created_at,email,email_verified,lang)
                 VALUES(?,?,?,?,?,1,'ar')""",
              (f"عميل ميزة {n}", f"0100000{n:04d}", store.hash_password("test-pass-123"),
               "2026-01-01", email))
    uid = _one("SELECT id FROM users WHERE email=?", (email,))[0]
    c = TestClient(store.app)
    c.cookies.set("customer_session", store.make_customer_session(uid, 0))
    c.cookies.set("csrf_token", "testcsrf")
    return uid, c

def make_product(name, price=10000, stock=5, published=1):
    _db("""INSERT INTO products(name,description,category,price_cents,stock,published,created_at)
           VALUES(?,?,'عام',?,?,?,'2026-01-01')""", (name, "وصف " + name, price, stock, published))
    return _one("SELECT MAX(id) FROM products")[0]

def make_order(uid, pid, status="new", qty=1, coupon_id=None, coupon_code=""):
    _seq[0] += 1
    no = (_one("SELECT COALESCE(MAX(order_no),0) FROM orders")[0] or 0) + 1
    _db("""INSERT INTO orders(code,order_no,customer_name,phone,governorate,city,address,notes,
           payment_method,subtotal_cents,shipping_cents,total_cents,status,created_at,user_id,
           discount_cents,coupon_code,coupon_id)
           VALUES(?,?,?,'01000000000','القاهرة','مدينة','عنوان تفصيلي هنا','','cod',10000,5000,15000,?,
                  '2026-01-01',?,0,?,?)""",
        (f"ORD-FEAT-{_seq[0]}", no, "عميل ميزة", status, uid, coupon_code, coupon_id))
    oid = _one("SELECT MAX(id) FROM orders")[0]
    _db("INSERT INTO order_items(order_id,product_id,product_name,unit_price_cents,qty) VALUES(?,?,?,10000,?)",
        (oid, pid, "منتج", qty))
    return oid, no

def admin_client():
    c = TestClient(store.app)
    r = c.post("/admin/login", data={"password": "test-admin-pass"}, follow_redirects=False)
    assert r.status_code == 303
    return c

def admin_csrf(c, path="/admin/settings"):
    return re.search(r'name="csrf" value="([^"]+)"', c.get(path).text).group(1)

# ---------- صفحات الثقة ----------
def test_trust_pages_bilingual_and_footer():
    guest = TestClient(store.app)
    for slug in ("about", "shipping", "returns", "privacy", "terms", "faq"):
        assert guest.get(f"/pages/{slug}").status_code == 200, slug
        assert guest.get(f"/pages/{slug}?lang=en").status_code == 200, slug
    assert guest.get("/pages/nope").status_code == 404
    home = guest.get("/").text
    assert "/pages/shipping" in home and "/pages/privacy" in home
    assert "/pages/faq" in guest.get("/sitemap.xml").text
    # نصوص من غير وعود مخترعة بمدد توصيل
    ship = guest.get("/pages/shipping").text
    assert "رسوم التوصيل بتظهر عند إتمام الطلب" in ship

# ---------- بحث عربي ----------
def test_arabic_search_normalization_and_zero_analytics():
    pid = make_product("طعمية سخنة ٢", stock=3)
    guest = TestClient(store.app)
    for q in ("طعميه", "طَعْمِيَّة", "طعميه 2", "طعمية"):
        assert "طعمية سخنة" in guest.get("/", params={"q": q}).text, q
    guest.get("/", params={"q": "حاجة مش موجودة خالص"})
    assert _one("SELECT COUNT(*) FROM analytics_events WHERE kind='search_zero'")[0] >= 1

# ---------- تقييمات موثقة ----------
def test_verified_reviews_only_after_delivery():
    uid, c = make_user()
    pid = make_product("منتج تقييم", stock=5)
    oid, _ = make_order(uid, pid, status="shipped")
    r = c.post(f"/product/{pid}/review",
               data={"csrf": "testcsrf", "order_id": oid, "rating": 5, "comment": "حلو"},
               follow_redirects=False)
    assert _one("SELECT COUNT(*) FROM reviews WHERE product_id=?", (pid,))[0] == 0
    _db("UPDATE orders SET status='delivered' WHERE id=?", (oid,))
    r = c.post(f"/product/{pid}/review",
               data={"csrf": "testcsrf", "order_id": oid, "rating": 5,
                     "comment": "<script>alert(1)</script> ممتاز"},
               follow_redirects=False)
    assert r.status_code == 303
    assert _one("SELECT COUNT(*) FROM reviews WHERE product_id=?", (pid,))[0] == 1
    # تكرار لنفس الطلب/المنتج مرفوض
    c.post(f"/product/{pid}/review",
           data={"csrf": "testcsrf", "order_id": oid, "rating": 1, "comment": "تاني"},
           follow_redirects=False)
    assert _one("SELECT COUNT(*) FROM reviews WHERE product_id=?", (pid,))[0] == 1
    page = TestClient(store.app).get(f"/product/{pid}").text
    assert "شراء موثّق" in page and "aggregateRating" in page
    assert "<script>alert(1)</script>" not in page  # XSS مهرب
    # منتج من غير تقييمات: لا نجوم ولا JSON-LD تقييم
    pid2 = make_product("منتج بلا تقييم", stock=5)
    page2 = TestClient(store.app).get(f"/product/{pid2}").text
    assert "aggregateRating" not in page2
    # عميل تاني ما يقيمش بطلب مش بتاعه
    uid2, c2 = make_user()
    c2.post(f"/product/{pid}/review",
            data={"csrf": "testcsrf", "order_id": oid, "rating": 5, "comment": "x"},
            follow_redirects=False)
    assert _one("SELECT COUNT(*) FROM reviews WHERE user_id=?", (uid2,))[0] == 0
    # الأدمن يخفي التقييم فيختفي من الصفحة
    ac = admin_client()
    rid = _one("SELECT id FROM reviews WHERE product_id=?", (pid,))[0]
    ac.post(f"/admin/reviews/{rid}/toggle", data={"csrf": admin_csrf(ac, "/admin/reviews")},
            follow_redirects=False)
    assert "aggregateRating" not in TestClient(store.app).get(f"/product/{pid}").text

# ---------- علّمني لما يتوفر ----------
def test_stock_alert_email_once_when_restocked():
    uid, c = make_user()
    pid = make_product("منتج نافد", stock=0)
    for _ in range(2):  # اشتراك مكرر ما يعملش صفين
        c.post(f"/product/{pid}/notify", data={"csrf": "testcsrf"}, follow_redirects=False)
    assert _one("SELECT COUNT(*) FROM stock_alerts WHERE product_id=?", (pid,))[0] == 1
    ac = admin_client()
    token = admin_csrf(ac, f"/admin/products/{pid}/edit")
    before = len(SENT_EMAILS)
    ac.post(f"/admin/products/{pid}/edit",
            data={"csrf": token, "name": "منتج نافد", "description": "", "category": "عام",
                  "price": "100", "stock": "5", "published": "1"},
            follow_redirects=False)
    time.sleep(0.3)
    sent = [m for m in SENT_EMAILS[before:] if "منتج نافد" in m["subject"]]
    assert len(sent) == 1
    assert _one("SELECT COUNT(*) FROM stock_alerts WHERE product_id=?", (pid,))[0] == 0
    assert store.process_stock_alerts(pid) == 0  # مفيش إرسال مكرر

# ---------- فاتورة وبوليصة ----------
def test_invoice_owner_only_and_admin_label():
    uid, c = make_user()
    pid = make_product("منتج فاتورة")
    oid, no = make_order(uid, pid)
    r = c.get(f"/account/orders/{oid}/invoice")
    assert r.status_code == 200 and f"#{no}" in r.text
    _, other = make_user()
    assert other.get(f"/account/orders/{oid}/invoice").status_code == 404
    ac = admin_client()
    r = ac.get(f"/admin/orders/{oid}/label")
    assert r.status_code == 200 and "المطلوب عند الاستلام" in r.text
    assert TestClient(store.app).get(f"/admin/orders/{oid}/label",
                                      follow_redirects=False).status_code == 303

# ---------- كوبون لكل عميل ----------
def test_coupon_per_customer_limit_and_cancel_returns():
    uid, c = make_user()
    pid = make_product("منتج كوبون شخصي", stock=10)
    _db("""INSERT INTO coupons(code,kind,value,min_subtotal_cents,expires_at,max_uses,
           max_uses_per_customer,used_count,active,created_at)
           VALUES('PERCUST','percent',10,0,'',0,1,0,1,'2026-01-01')""")
    payload = {"customer_name": "عميل ميزة", "phone": "01000000001", "governorate": "القاهرة",
               "city": "مدينة", "address": "عنوان تفصيلي هنا", "notes": "",
               "payment_method": "cod", "coupon_code": "PERCUST",
               "items": [{"product_id": pid, "qty": 1}]}
    r = c.post("/api/orders", json=payload)
    assert r.status_code == 200, r.text
    order_no = r.json()["order_no"]
    # وصل لحده الشخصي: فحص الكوبون والطلب التاني مرفوضين برسالة واضحة
    r = c.post("/api/coupons/check", json={"code": "PERCUST", "subtotal_cents": 10000})
    assert r.status_code == 422 and "حدك الشخصي" in r.json()["detail"]
    r = c.post("/api/orders", json=payload)
    assert r.status_code == 422 and "حدك الشخصي" in r.json()["detail"]
    # إلغاء الطلب يرجّع الاستخدام
    oid = _one("SELECT id FROM orders WHERE order_no=?", (order_no,))[0]
    ac = admin_client()
    ac.post(f"/admin/orders/{oid}/status",
            data={"csrf": admin_csrf(ac, f"/admin/orders/{oid}"), "status": "cancelled"},
            follow_redirects=False)
    r = c.post("/api/orders", json=payload)
    assert r.status_code == 200, r.text

# ---------- عناوين متعددة ----------
def test_address_book_ownership_and_checkout():
    uid, c = make_user()
    r = c.post("/account/addresses",
               data={"csrf": "testcsrf", "label": "الشغل", "governorate": "الجيزة",
                     "city": "الدقي", "address": "شارع التحرير 5", "phone": "01000000002"},
               follow_redirects=False)
    assert r.status_code == 303
    aid = _one("SELECT id FROM addresses WHERE user_id=?", (uid,))[0]
    assert "الشغل" in c.get("/checkout").text
    _, other = make_user()
    other.post(f"/account/addresses/{aid}/delete", data={"csrf": "testcsrf"},
               follow_redirects=False)
    assert _one("SELECT COUNT(*) FROM addresses WHERE id=?", (aid,))[0] == 1  # بتاع غيره ما يتمسحش
    # حفظ عنوان من إتمام الطلب
    pid = make_product("منتج عنوان", stock=5)
    r = c.post("/api/orders", json={
        "customer_name": "عميل ميزة", "phone": "01000000002", "governorate": "القاهرة",
        "city": "نصر", "address": "شارع جديد 9", "notes": "", "payment_method": "cod",
        "save_address": "1", "address_label": "بيت ماما",
        "items": [{"product_id": pid, "qty": 1}]})
    assert r.status_code == 200, r.text
    assert _one("SELECT COUNT(*) FROM addresses WHERE user_id=? AND label='بيت ماما'", (uid,))[0] == 1

# ---------- استرجاع ----------
def test_return_request_flow():
    uid, c = make_user()
    pid = make_product("منتج استرجاع")
    oid, _ = make_order(uid, pid, status="shipped")
    c.post(f"/account/orders/{oid}/return",
           data={"csrf": "testcsrf", "kind": "return", "reason": "مش مناسب"},
           follow_redirects=False)
    assert _one("SELECT COUNT(*) FROM return_requests WHERE order_id=?", (oid,))[0] == 0
    _db("UPDATE orders SET status='delivered' WHERE id=?", (oid,))
    c.post(f"/account/orders/{oid}/return",
           data={"csrf": "testcsrf", "kind": "exchange", "reason": "عايز مقاس تاني"},
           follow_redirects=False)
    rid = _one("SELECT id FROM return_requests WHERE order_id=?", (oid,))[0]
    _, other = make_user()
    assert other.post(f"/account/orders/{oid}/return",
                      data={"csrf": "testcsrf", "kind": "return", "reason": "x y z"},
                      follow_redirects=False).status_code == 404
    before = len(SENT_EMAILS)
    ac = admin_client()
    ac.post(f"/admin/returns/{rid}/status",
            data={"csrf": admin_csrf(ac, "/admin/returns"), "status": "accepted"},
            follow_redirects=False)
    time.sleep(0.3)
    assert _one("SELECT status FROM return_requests WHERE id=?", (rid,))[0] == "accepted"
    assert any("استرجاع" in m["subject"] for m in SENT_EMAILS[before:])

# ---------- تحليلات وPWA ----------
def test_analytics_and_pwa():
    pid = make_product("منتج تحليلات", stock=5)
    guest = TestClient(store.app)
    guest.get(f"/product/{pid}")
    assert guest.post("/api/analytics/event",
                      json={"kind": "add_to_cart", "product_id": pid}).status_code == 200
    assert _one("SELECT COUNT(*) FROM analytics_events WHERE kind='product_view' AND product_id=?",
                (pid,))[0] >= 1
    cols = [r[1] for r in _db("PRAGMA table_info(analytics_events)")]
    assert "ip" not in cols
    ac = admin_client()
    assert "منتج تحليلات" in ac.get("/admin/analytics?days=7").text
    sw = guest.get("/sw.js")
    assert sw.status_code == 200 and "alkhuraisi-store-v1" in sw.text and "method!=='GET'" in sw.text
    assert guest.get("/offline").status_code == 200
    man = guest.get("/manifest.webmanifest").json()
    assert man["scope"] == "/" and any("maskable" in i["purpose"] for i in man["icons"])
    brief = guest.get(f"/api/products/brief?ids={pid},999999").json()
    assert [i["id"] for i in brief["items"]] == [pid]

# ---------- API بوت الأدمن الداخلي ----------
def _internal():
    c = TestClient(store.app)
    c.headers.update({"X-Internal-Secret": "test-internal-secret"})
    return c

def test_internal_bot_api_pairing_and_transitions():
    guest = TestClient(store.app)
    assert guest.get("/internal/bot/orders?telegram_user_id=1").status_code == 403
    api = _internal()
    # غير مربوط: مرفوض
    _db("DELETE FROM telegram_admin")
    assert api.get("/internal/bot/orders?telegram_user_id=555").status_code == 403
    # كود غلط مرفوض، والصح يربط مرة واحدة
    assert api.post("/internal/bot/pair",
                    json={"telegram_user_id": 555, "code": "WRONG123"}).status_code == 422
    code = "TESTCODE"
    _db("INSERT INTO pair_codes(code_hash,expires_at,used,created_at) VALUES(?,?,0,?)",
        (hashlib.sha256(code.encode()).hexdigest(), "2999-01-01", "2026-01-01"))
    r = api.post("/internal/bot/pair", json={"telegram_user_id": 555, "code": code})
    assert r.status_code == 200 and r.json()["ok"]
    assert api.post("/internal/bot/pair",
                    json={"telegram_user_id": 999, "code": code}).status_code == 422  # لمرة واحدة
    assert api.get("/internal/bot/me?telegram_user_id=555").json()["paired"] is True
    assert api.get("/internal/bot/me?telegram_user_id=999").json()["paired"] is False
    # انتقالات صارمة + ضغطة مكررة ما تعملش حاجة مرتين
    uid, _ = make_user()
    pid = make_product("منتج بوت", stock=4)
    oid, no = make_order(uid, pid, status="new", qty=2)
    _db("UPDATE products SET stock=2 WHERE id=?", (pid,))
    r = api.post(f"/internal/bot/order/{no}/status",
                 json={"telegram_user_id": 555, "status": "delivered"})
    assert r.status_code == 409  # قفزة غير مسموحة
    r = api.post(f"/internal/bot/order/{no}/status",
                 json={"telegram_user_id": 555, "status": "confirmed"})
    assert r.json()["changed"] is True
    r = api.post(f"/internal/bot/order/{no}/status",
                 json={"telegram_user_id": 555, "status": "confirmed"})
    assert r.json()["changed"] is False  # مكررة: لا تنفيذ تاني
    r = api.post(f"/internal/bot/order/{no}/status",
                 json={"telegram_user_id": 555, "status": "cancelled"})
    assert r.json()["changed"] is True
    assert _one("SELECT stock FROM products WHERE id=?", (pid,))[0] == 4  # رجع مرة واحدة
    r = api.post(f"/internal/bot/order/{no}/status",
                 json={"telegram_user_id": 555, "status": "cancelled"})
    assert r.json()["changed"] is False
    assert _one("SELECT stock FROM products WHERE id=?", (pid,))[0] == 4  # ما رجعش تاني
    # مخزون وسعر بحدود
    assert api.post(f"/internal/bot/product/{pid}/stock",
                    json={"telegram_user_id": 555, "delta": -99}).status_code == 422
    r = api.post(f"/internal/bot/product/{pid}/stock",
                 json={"telegram_user_id": 555, "delta": 5})
    assert r.json()["product"]["stock"] == 9
    assert api.post(f"/internal/bot/product/{pid}/price",
                    json={"telegram_user_id": 555, "price_cents": -1}).status_code == 422
    assert _one("SELECT COUNT(*) FROM bot_audit WHERE telegram_user_id=555")[0] >= 4
    stats = api.get("/internal/bot/stats?telegram_user_id=555").json()
    assert stats["ok"] and "sales_today_cents" in stats

# ---------- منطق بوت تيليجرام بمحاكاة ----------
def test_admin_bot_logic_with_fakes():
    import admin_bot
    sent = []
    def fake_tg(method, payload):
        sent.append((method, payload))
        return {"ok": True, "result": {}}
    class FakeStore:
        paired = {555}
        def is_paired(self, tgid): return tgid in self.paired
        def pair(self, tgid, code):
            if code == "GOODCODE":
                self.paired.add(tgid); return 200, {"ok": True}
            return 422, {"ok": False}
        def orders(self, tgid, scope="pending"): return 200, {"orders": []}
        def order(self, tgid, no):
            return 200, {"ok": True, "order": {
                "order_no": no, "status": "new", "customer_name": "عميل", "phone": "01",
                "governorate": "القاهرة", "city": "مدينة", "address": "عنوان", "notes": "",
                "payment_method": "cod", "subtotal_cents": 10000, "discount_cents": 0,
                "coupon_code": "", "shipping_cents": 5000, "total_cents": 15000,
                "items": [{"product_name": "منتج", "qty": 1, "unit_price_cents": 10000}]}}
        def set_status(self, tgid, no, status):
            o = self.order(tgid, no)[1]["order"]; o["status"] = status
            return 200, {"ok": True, "changed": True, "order": o}
        def products(self, tgid): return 200, {"products": []}
    bot = admin_bot.AdminBot("fake-token", FakeStore(), tg_call=fake_tg)
    def msg(tgid, text):
        return {"message": {"from": {"id": tgid}, "chat": {"id": tgid, "type": "private"},
                            "text": text}}
    def cb(tgid, data):
        return {"callback_query": {"id": "1", "from": {"id": tgid}, "data": data,
                "message": {"message_id": 10, "chat": {"id": tgid, "type": "private"}}}}
    # غير مربوط: صمت تام
    bot.handle_update(msg(999, "/start"))
    bot.handle_update(cb(999, "m:pending"))
    assert not [p for m, p in sent if m == "sendMessage"]
    # ربط بكود صح
    bot.handle_update(msg(777, "/pair GOODCODE"))
    assert any("اتربط" in p.get("text", "") for m, p in sent if m == "sendMessage")
    # إلغاء يطلب تأكيد تاني قبل التنفيذ
    sent.clear()
    bot.handle_update(cb(777, "o:7:cancelled"))
    texts = [p.get("text", "") for m, p in sent if m in ("editMessageText", "sendMessage")]
    assert any("متأكد" in t for t in texts)
    bot.handle_update(cb(777, "oc:7"))
    texts = [p.get("text", "") for m, p in sent if m in ("editMessageText", "sendMessage")]
    assert any("ملغي" in t for t in texts)
    # بحث برقم طلب
    sent.clear()
    bot.handle_update(msg(777, "7"))
    assert any("طلب #7" in p.get("text", "") for m, p in sent if m == "sendMessage")

# ---------- نسخ احتياطي ومراقبة ----------
def test_backup_and_monitor_scripts(tmp_path=None):
    import tempfile, backup_store, monitor_store
    with tempfile.TemporaryDirectory() as td:
        backup_store.BACKUP_DIR = Path(td)
        assert backup_store.main() == 0
        files = list(Path(td).glob("store-*.db"))
        assert len(files) == 1
        with sqlite3.connect(files[0]) as c:
            assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    alerts = []
    monitor_store.send_alert = alerts.append
    with tempfile.TemporaryDirectory() as td:
        monitor_store.STATE_PATH = Path(td) / "state.json"
        monitor_store.healthy = lambda: False
        monitor_store.main(); monitor_store.main()  # واقع مرتين: تنبيه واحد
        assert len(alerts) == 1 and "🔴" in alerts[0]
        monitor_store.healthy = lambda: True
        monitor_store.main(); monitor_store.main()  # رجع: تنبيه رجوع واحد
        assert len(alerts) == 2 and "🟢" in alerts[1]

# ---------- اكتشاف التقييمات من واجهة الزبون ----------
def test_reviews_discoverable_empty_states_and_account():
    guest = TestClient(store.app)
    pid = make_product("منتج اكتشاف تقييم", stock=5)
    # صفحة المنتج: قسم ظاهر دايمًا حتى بصفر تقييمات + رابط فوق + CTA دخول للزائر
    page = guest.get(f"/product/{pid}").text
    assert 'id="reviews"' in page and "تقييمات العملاء" in page
    assert "لسه مفيش تقييمات" in page and 'href="#reviews"' in page
    assert f"/login?next=/product/{pid}%23reviews" in page
    assert "aggregateRating" not in page
    # مسجل: CTA لحسابه بدل الدخول
    uid, c = make_user()
    page_u = c.get(f"/product/{pid}").text
    assert "/account#rate-purchases" in page_u and "قيّم مشترياتك" in page_u
    # الحساب من غير طلب متسلّم: شرح واضح
    acc = c.get("/account").text
    assert 'id="rate-purchases"' in acc and "التقييم بيفتح بعد ما طلبك يتسلّم" in acc
    # بعد التسليم: المنتج يظهر في «قيّم مشترياتك» برابط لصفحة المنتج
    oid, ono = make_order(uid, pid, status="delivered")
    acc2 = c.get("/account").text
    assert f"/product/{pid}#reviews" in acc2 and "منتج اكتشاف تقييم" in acc2 or f"#{ono}" in acc2
    # صفحة /reviews العامة: حالة فارغة مصممة لما مفيش تقييمات ظاهرة
    snapshot = _db("SELECT id,hidden FROM reviews")
    try:
        _db("UPDATE reviews SET hidden=1")
        rv = guest.get("/reviews")
        assert rv.status_code == 200
        assert "لسه مفيش تقييمات في المتجر" in rv.text
        assert "مفيش تقييمات مخترعة" in rv.text
        rv_en = guest.get("/reviews?lang=en").text
        assert "No reviews in the store yet" in rv_en
        # رابط الفوتر والsitemap
        assert 'href="/reviews"' in guest.get("/").text
        assert "/reviews" in guest.get("/sitemap.xml").text
    finally:
        for rid, hidden in snapshot:
            _db("UPDATE reviews SET hidden=? WHERE id=?", (hidden, rid))
    # تقييم حقيقي يظهر في /reviews، والمخفي لا
    c.post(f"/product/{pid}/review",
           data={"csrf": "testcsrf", "order_id": oid, "rating": 4,
                 "comment": "اكتشاف-تقييم-ظاهر"},
           follow_redirects=False)
    rv2 = guest.get("/reviews").text
    assert "اكتشاف-تقييم-ظاهر" in rv2 and "شراء موثّق" in rv2
    assert "منتج اكتشاف تقييم" in rv2
    rid = _one("SELECT id FROM reviews WHERE product_id=?", (pid,))[0]
    _db("UPDATE reviews SET hidden=1 WHERE id=?", (rid,))
    assert "اكتشاف-تقييم-ظاهر" not in guest.get("/reviews").text
    _db("UPDATE reviews SET hidden=0 WHERE id=?", (rid,))

# ---------- قائمة طلبات العميل في صفحة التتبع ----------
def test_track_page_lists_only_own_orders():
    uid, c = make_user()
    uid2, c2 = make_user()
    pid = make_product("منتج تتبع قائمة", stock=9)
    oid1, no1 = make_order(uid, pid, status="shipped", qty=2)
    _db("UPDATE order_items SET product_name=? WHERE order_id=?", ("طلب-العميل-الأول", oid1))
    oid2, no2 = make_order(uid, pid, status="new", qty=1)
    _db("UPDATE order_items SET product_name=? WHERE order_id=?", ("طلب-العميل-التاني", oid2))
    oid3, no3 = make_order(uid2, pid, status="delivered", qty=1)
    _db("UPDATE order_items SET product_name=? WHERE order_id=?", ("طلب-عميل-غيره-سري", oid3))

    html = c.get("/track").text
    assert "طلباتك" in html and 'name="order_no"' in html and 'name="phone"' not in html
    assert f'href="/track?order_no={no1}"' in html and f'href="/track?order_no={no2}"' in html
    assert "طلب-العميل-الأول × 2" in html and "طلب-العميل-التاني × 1" in html
    assert "تم الشحن" in html and "جديد" in html and "150" in html  # الحالة والإجمالي
    # طلب العميل التاني مش ظاهر لا برقمه ولا بمنتجه
    assert f'href="/track?order_no={no3}"' not in html
    assert "طلب-عميل-غيره-سري" not in html
    # الأحدث أولًا
    assert html.index(f"#{no2}") < html.index(f"#{no1}")
    # الضغط على طلب يفتح تتبعه مباشرة (prefill + إرسال تلقائي) والـAPI يرجعه لصاحبه
    opened = c.get(f"/track?order_no={no1}").text
    assert f'value="{no1}"' in opened and "requestSubmit" in opened
    assert c.post("/api/track", json={"order_no": no1}).status_code == 200
    assert c.post("/api/track", json={"order_no": no3}).status_code == 403
    # إنجليزي
    en = c.get("/track?lang=en").text
    assert "Your orders" in en and "Shipped" in en
    assert "طلب-عميل-غيره-سري" not in en
    # عميل من غير طلبات: حالة فارغة وزر تسوق
    uid3, c3 = make_user()
    empty = c3.get("/track").text
    assert "لسه ما عملتش أي طلب" in empty and "اتسوق دلوقتي" in empty
    assert 'class="order-card"' not in empty
    empty_en = c3.get("/track?lang=en").text
    assert "No orders yet" in empty_en and "Shop now" in empty_en
    # زائر يتحول للدخول
    guest = TestClient(store.app)
    r = guest.get("/track", follow_redirects=False)
    assert r.status_code == 303 and "/login?next=/track" in r.headers["location"]

# ---------- شعار S الجناح (مفهوم 1 المختار) ----------
def test_logo_s_wing_everywhere_and_no_eagle_emoji():
    guest = TestClient(store.app)
    home = guest.get("/").text
    assert home.count('class="brand-logo') >= 3  # هيدر + درج + فوتر (+ هيرو)
    assert "hero-logo-img" in home and "section-title" in home
    assert 'class="hero-photo" src="/static/uploads/sample-serum.jpg"' in home  # صورة منتجات قوية في الهيرو، واللوجو شارة صغيرة فوقها
    assert 'rel="icon" type="image/svg+xml" href="/static/brand/logo.svg"' in home
    assert "apple-touch-icon" in home
    for path in ("/", "/reviews", "/login", "/offline", "/no-such-page-xyz"):
        assert "🦅" not in guest.get(path).text, path
    assert 'class="brand-logo' in guest.get("/offline").text
    assert 'class="brand-logo' in guest.get("/no-such-page-xyz").text
    # ملفات الشعار والأيقونات تتقدم بأنواع صحيحة
    r = guest.get("/static/brand/logo.svg")
    assert r.status_code == 200 and "image/svg+xml" in r.headers["content-type"]
    for f in ("favicon-16.png", "favicon-32.png", "apple-touch-icon.png",
              "icon-192.png", "icon-512.png", "logo-192.png"):
        r = guest.get(f"/static/brand/{f}")
        assert r.status_code == 200 and r.headers["content-type"] == "image/png", f
    assert guest.get("/static/brand/../app.py").status_code in (404, 400)
    man = guest.get("/manifest.webmanifest").json()
    sizes = {i["sizes"] for i in man["icons"]}
    assert {"192x192", "512x512"} <= sizes
    assert any("maskable" in i.get("purpose", "") for i in man["icons"])
    sw = guest.get("/sw.js").text
    assert "alkhuraisi-store-v1" in sw and "/static/brand/logo.svg" in sw
    # إيميل النظام بالشعار PNG ومن غير نسر
    html = store.email_shell("ar", "<p>تجربة</p>")
    assert "/static/brand/logo-192.png" in html and "🦅" not in html
    # فاتورة العميل وبوليصة الأدمن بالشعار
    uid, c = make_user()
    pid = make_product("منتج شعار")
    oid, _ = make_order(uid, pid, status="delivered")
    inv = c.get(f"/account/orders/{oid}/invoice").text
    assert "invoice-head" in inv and 'class="brand-logo' in inv and "🦅" not in inv
    label = admin_client().get(f"/admin/orders/{oid}/label").text
    assert "invoice-head" in label and "🦅" not in label
