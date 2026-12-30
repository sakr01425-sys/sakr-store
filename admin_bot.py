"""بوت أدمن تيليجرام لمتجر الخريصي — نسخة أولى.

- نفس بوت الإشعارات الحالي: القناة للإشعارات، والتحكم في محادثة خاصة مع المالك بس.
- البوت واجهة فقط: كل منطق الطلبات/المخزون/الإيميلات في المتجر عبر API داخلي
  على localhost محمي بسر (INTERNAL_BOT_SECRET)، مش معرّض للإنترنت.
- أي حساب غير مربوط: صمت تام. الربط بكود لمرة واحدة من إعدادات أدمن الويب.
- stdlib فقط (urllib long polling) — من غير تبعيات جديدة.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
STORE_URL = os.environ.get("STORE_INTERNAL_URL", "http://127.0.0.1:8100").rstrip("/")
STATUSES_AR = {"new": "جديد", "confirmed": "تم التأكيد", "preparing": "بيتجهز",
               "shipped": "تم الشحن", "delivered": "تم التسليم", "cancelled": "ملغي"}
PAYMENTS_AR = {"cod": "الدفع عند الاستلام", "vodafone": "فودافون كاش", "instapay": "إنستا باي"}


def money(cents):
    v = cents / 100
    return f"{v:,.0f} ج.م" if v == int(v) else f"{v:,.2f} ج.م"


def parse_number(text):
    s = str(text or "").strip().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    s = s.replace(",", "").replace("ج.م", "").strip()
    return s


class StoreClient:
    """عميل الـAPI الداخلي للمتجر. قابل للحقن في الاختبارات بعميل وهمي."""

    def __init__(self, base=STORE_URL, secret=None):
        self.base = base.rstrip("/")
        self.secret = secret if secret is not None else os.environ.get("INTERNAL_BOT_SECRET", "")

    def _call(self, method, path, payload=None):
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(
            self.base + path, data=data, method=method,
            headers={"Content-Type": "application/json", "X-Internal-Secret": self.secret})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read() or b"{}")
            except Exception:
                return e.code, {}
        except Exception:
            return 0, {}

    def pair(self, tgid, code):
        return self._call("POST", "/internal/bot/pair",
                          {"telegram_user_id": tgid, "code": code})

    def is_paired(self, tgid):
        status, body = self._call("GET", f"/internal/bot/me?telegram_user_id={tgid}")
        return status == 200 and bool(body.get("paired"))

    def orders(self, tgid, scope="pending"):
        return self._call("GET", f"/internal/bot/orders?telegram_user_id={tgid}&scope={scope}")

    def order(self, tgid, order_no):
        return self._call("GET", f"/internal/bot/order/{order_no}?telegram_user_id={tgid}")

    def set_status(self, tgid, order_no, status):
        return self._call("POST", f"/internal/bot/order/{order_no}/status",
                          {"telegram_user_id": tgid, "status": status})

    def products(self, tgid):
        return self._call("GET", f"/internal/bot/products?telegram_user_id={tgid}")

    def stock(self, tgid, pid, delta=None, set_qty=None):
        payload = {"telegram_user_id": tgid}
        if set_qty is not None:
            payload["set"] = set_qty
        else:
            payload["delta"] = delta
        return self._call("POST", f"/internal/bot/product/{pid}/stock", payload)

    def price(self, tgid, pid, cents):
        return self._call("POST", f"/internal/bot/product/{pid}/price",
                          {"telegram_user_id": tgid, "price_cents": cents})

    def toggle(self, tgid, pid):
        return self._call("POST", f"/internal/bot/product/{pid}/toggle",
                          {"telegram_user_id": tgid})


def order_text(o):
    items = "\n".join(f"• {i['product_name']} × {i['qty']} = {money(i['unit_price_cents']*i['qty'])}"
                      for i in o.get("items", []))
    text = (f"🧾 طلب #{o['order_no']} — {STATUSES_AR.get(o['status'], o['status'])}\n"
            f"العميل: {o['customer_name']}\nالموبايل: {o['phone']}\n"
            f"العنوان: {o['governorate']} — {o['city']} — {o['address']}\n"
            f"المنتجات:\n{items}\n"
            f"المجموع: {money(o['subtotal_cents'])}"
            + (f" − خصم {money(o['discount_cents'])} ({o['coupon_code']})" if o.get("discount_cents") else "")
            + f" + شحن {money(o['shipping_cents'])} = {money(o['total_cents'])}\n"
            f"الدفع: {PAYMENTS_AR.get(o['payment_method'], o['payment_method'])}")
    if o.get("notes"):
        text += f"\nملاحظات: {o['notes']}"
    return text


def order_keyboard(o):
    nxt = {"new": [("✅ تأكيد", "confirmed"), ("❌ إلغاء", "cancelled")],
           "confirmed": [("📦 بيتجهز", "preparing"), ("🚚 اتشحن", "shipped"), ("❌ إلغاء", "cancelled")],
           "preparing": [("🚚 اتشحن", "shipped"), ("❌ إلغاء", "cancelled")],
           "shipped": [("✔️ اتسلّم", "delivered")]}.get(o["status"], [])
    rows = [[{"text": label, "callback_data": f"o:{o['order_no']}:{st}"} for label, st in nxt]] if nxt else []
    rows.append([{"text": "🏠 القائمة الرئيسية", "callback_data": "m:menu"}])
    return {"inline_keyboard": rows}


def menu_keyboard():
    return {"inline_keyboard": [
        [{"text": "🕐 طلبات مستنية تأكيد", "callback_data": "m:pending"}],
        [{"text": "📅 طلبات النهارده", "callback_data": "m:today"}],
        [{"text": "📦 المنتجات والمخزون", "callback_data": "m:products"}],
        [{"text": "📊 إحصائيات النهارده", "callback_data": "m:stats"}],
        [{"text": "🔎 بحث برقم طلب", "callback_data": "m:search"}],
    ]}


def product_text(p):
    return (f"📦 {p['name']}\nالسعر: {money(p['price_cents'])}\n"
            f"المخزون: {p['stock']}\nالحالة: {'منشور' if p['published'] else 'مخفي/مسودة'}")


def product_keyboard(p):
    pid = p["id"]
    return {"inline_keyboard": [
        [{"text": "+1", "callback_data": f"ps:{pid}:1"},
         {"text": "+5", "callback_data": f"ps:{pid}:5"},
         {"text": "−1", "callback_data": f"ps:{pid}:-1"}],
        [{"text": "✏️ تعيين كمية", "callback_data": f"pset:{pid}"},
         {"text": "💰 تعديل سعر", "callback_data": f"pprice:{pid}"}],
        [{"text": "🙈 إخفاء" if p["published"] else "👁 نشر", "callback_data": f"ptog:{pid}"},
         {"text": "↩️ المنتجات", "callback_data": "m:products"}],
    ]}


class AdminBot:
    def __init__(self, token, store, tg_call=None):
        self.token = token
        self.store = store
        self._tg_call = tg_call or self._real_tg_call
        self.state = {}  # telegram_user_id -> ("search"|"set_stock"|"set_price", pid|None)

    def _real_tg_call(self, method, payload):
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{self.token}/{method}",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read() or b"{}")
        except Exception as e:
            print(f"telegram {method} failed: {type(e).__name__}", flush=True)
            return {}

    def send(self, chat_id, text, keyboard=None):
        payload = {"chat_id": chat_id, "text": text}
        if keyboard:
            payload["reply_markup"] = keyboard
        return self._tg_call("sendMessage", payload)

    def edit(self, chat_id, message_id, text, keyboard=None):
        payload = {"chat_id": chat_id, "message_id": message_id, "text": text}
        if keyboard:
            payload["reply_markup"] = keyboard
        res = self._tg_call("editMessageText", payload)
        if not res.get("ok"):  # رسالة قديمة/محذوفة: ابعت جديدة
            return self.send(chat_id, text, keyboard)
        return res

    # ---------- معالجة التحديثات ----------
    def handle_update(self, update):
        if "callback_query" in update:
            return self._handle_callback(update["callback_query"])
        msg = update.get("message") or {}
        if msg.get("chat", {}).get("type") != "private":
            return  # التحكم في محادثة خاصة بس
        tgid = (msg.get("from") or {}).get("id")
        chat_id = msg.get("chat", {}).get("id")
        text = str(msg.get("text") or "").strip()
        if not tgid or not chat_id or not text:
            return
        if text.startswith("/pair"):
            parts = text.split()
            code = parts[1] if len(parts) > 1 else ""
            status, body = self.store.pair(tgid, code) if code else (0, {})
            if status == 200 and body.get("ok"):
                self.send(chat_id, "✅ اتربط حسابك ببوت أدمن الخريصي.\nاختر من القائمة:",
                          menu_keyboard())
            else:
                # كود غلط: رد عام من غير تفاصيل (والمحاولات محدودة من المتجر)
                self.send(chat_id, "الكود غير صحيح أو منتهي. ولّد كود جديد من إعدادات أدمن المتجر وحاول تاني.")
            return
        if not self.store.is_paired(tgid):
            return  # صمت تام لغير المربوط
        pending = self.state.pop(tgid, None)
        if pending:
            kind, pid = pending
            if kind == "search":
                return self._show_order(chat_id, tgid, text)
            if kind == "set_stock":
                return self._set_stock(chat_id, tgid, pid, text)
            if kind == "set_price":
                return self._set_price(chat_id, tgid, pid, text)
        if text in ("/start", "/menu", "القائمة"):
            self.send(chat_id, "🏠 قائمة أدمن الخريصي:", menu_keyboard())
        elif re.fullmatch(r"#?\d{1,9}", parse_number(text)):
            self._show_order(chat_id, tgid, text)
        else:
            self.send(chat_id, "اختر من القائمة، أو ابعت رقم طلب للبحث عنه:", menu_keyboard())

    def _show_order(self, chat_id, tgid, raw, message_id=None):
        ref = parse_number(raw).lstrip("#")
        if not ref.isdigit():
            self.send(chat_id, "ابعت رقم الطلب بس، مثال: 7")
            return
        status, body = self.store.order(tgid, int(ref))
        if status != 200 or not body.get("ok"):
            text = f"مش لاقي طلب برقم #{ref}."
            if message_id:
                self.edit(chat_id, message_id, text, menu_keyboard())
            else:
                self.send(chat_id, text, menu_keyboard())
            return
        o = body["order"]
        if message_id:
            self.edit(chat_id, message_id, order_text(o), order_keyboard(o))
        else:
            self.send(chat_id, order_text(o), order_keyboard(o))

    def _set_stock(self, chat_id, tgid, pid, text):
        raw = parse_number(text)
        if not re.fullmatch(r"\d{1,7}", raw):
            self.send(chat_id, "ابعت كمية صحيحة (رقم من 0 لـ 1000000).")
            return
        status, body = self.store.stock(tgid, pid, set_qty=int(raw))
        if status == 200 and body.get("ok"):
            p = body["product"]
            self.send(chat_id, "✅ اتحدث المخزون.\n" + product_text(p), product_keyboard(p))
        else:
            self.send(chat_id, "ما قدرتش أحدّث المخزون، حاول تاني.", menu_keyboard())

    def _set_price(self, chat_id, tgid, pid, text):
        raw = parse_number(text)
        try:
            egp = float(raw)
        except ValueError:
            self.send(chat_id, "ابعت سعر صحيح بالجنيه، مثال: 150 أو 149.5")
            return
        if egp < 0 or egp > 10_000_000:
            self.send(chat_id, "السعر بره الحدود المسموحة.")
            return
        status, body = self.store.price(tgid, pid, int(round(egp * 100)))
        if status == 200 and body.get("ok"):
            p = body["product"]
            self.send(chat_id, "✅ اتحدث السعر.\n" + product_text(p), product_keyboard(p))
        else:
            self.send(chat_id, "ما قدرتش أحدّث السعر، حاول تاني.", menu_keyboard())

    def _handle_callback(self, cb):
        tgid = (cb.get("from") or {}).get("id")
        msg = cb.get("message") or {}
        chat_id = msg.get("chat", {}).get("id")
        message_id = msg.get("message_id")
        data = str(cb.get("data") or "")
        # دايمًا نقفل مؤشر التحميل في تيليجرام
        self._tg_call("answerCallbackQuery", {"callback_query_id": cb.get("id")})
        if not tgid or not chat_id or msg.get("chat", {}).get("type") != "private":
            return
        if not self.store.is_paired(tgid):
            return  # صمت تام لغير المربوط
        if data == "m:menu":
            self.edit(chat_id, message_id, "🏠 قائمة أدمن الخريصي:", menu_keyboard())
        elif data in ("m:pending", "m:today"):
            scope = "pending" if data == "m:pending" else "today"
            status, body = self.store.orders(tgid, scope)
            orders = body.get("orders", []) if status == 200 else []
            title = "🕐 طلبات مستنية تأكيد/تجهيز" if scope == "pending" else "📅 طلبات النهارده"
            if not orders:
                self.edit(chat_id, message_id, title + "\n\nمفيش طلبات هنا دلوقتي ✓", menu_keyboard())
            else:
                rows = [[{"text": f"#{o['order_no']} — {o['customer_name']} — {money(o['total_cents'])} "
                                  f"({STATUSES_AR.get(o['status'], o['status'])})",
                          "callback_data": f"ord:{o['order_no']}"}] for o in orders]
                rows.append([{"text": "🏠 القائمة الرئيسية", "callback_data": "m:menu"}])
                self.edit(chat_id, message_id, title + ":", {"inline_keyboard": rows})
        elif data == "m:products":
            status, body = self.store.products(tgid)
            products = body.get("products", []) if status == 200 else []
            if not products:
                self.edit(chat_id, message_id, "مفيش منتجات لسه.", menu_keyboard())
            else:
                rows = [[{"text": f"{p['name']} — مخزون {p['stock']} — {money(p['price_cents'])}"
                                  + ("" if p["published"] else " (مخفي)"),
                          "callback_data": f"p:{p['id']}"}] for p in products[:40]]
                rows.append([{"text": "🏠 القائمة الرئيسية", "callback_data": "m:menu"}])
                self.edit(chat_id, message_id, "📦 المنتجات والمخزون:", {"inline_keyboard": rows})
        elif data == "m:stats":
            status, body = self.store._call(
                "GET", f"/internal/bot/stats?telegram_user_id={tgid}") \
                if hasattr(self.store, "_call") else (0, {})
            if status == 200 and body.get("ok"):
                low = "\n".join(f"• {x['name']}: {x['stock']}" for x in body.get("low_stock", [])) \
                    or "المخزون تمام ✓"
                text = (f"📊 إحصائيات النهارده\n"
                        f"مبيعات النهارده: {money(body['sales_today_cents'])}\n"
                        f"طلبات النهارده: {body['orders_today']}\n"
                        f"مستني تأكيد: {body['pending']}\n"
                        f"إجمالي المبيعات: {money(body['sales_total_cents'])}\n"
                        f"إجمالي الطلبات: {body['orders_total']}\n\n"
                        f"⚠️ مخزون قرب يخلص:\n{low}")
            else:
                text = "ما قدرتش أجيب الإحصائيات دلوقتي."
            self.edit(chat_id, message_id, text, menu_keyboard())
        elif data == "m:search":
            self.state[tgid] = ("search", None)
            self.send(chat_id, "🔎 ابعت رقم الطلب:")
        elif data.startswith("ord:"):
            self._show_order(chat_id, tgid, data[4:], message_id=message_id)
        elif data.startswith("o:"):
            _, order_no, new_status = data.split(":", 2)
            if new_status == "cancelled":  # إلغاء بتأكيد تاني دايمًا
                kb = {"inline_keyboard": [[
                    {"text": "✔️ أيوه، إلغاء الطلب", "callback_data": f"oc:{order_no}"},
                    {"text": "↩️ لا، رجوع", "callback_data": f"ord:{order_no}"}]]}
                self.edit(chat_id, message_id,
                          f"متأكد إنك عايز تلغي طلب #{order_no}؟ المخزون والكوبون هيرجعوا.", kb)
            else:
                self._apply_status(chat_id, message_id, tgid, int(order_no), new_status)
        elif data.startswith("oc:"):
            self._apply_status(chat_id, message_id, tgid, int(data[3:]), "cancelled")
        elif data.startswith("p:"):
            pid = int(data[2:])
            status, body = self.store.products(tgid)
            p = next((x for x in body.get("products", []) if x["id"] == pid), None) \
                if status == 200 else None
            if p:
                self.edit(chat_id, message_id, product_text(p), product_keyboard(p))
        elif data.startswith("ps:"):
            _, pid, delta = data.split(":")
            status, body = self.store.stock(tgid, int(pid), delta=int(delta))
            if status == 200 and body.get("ok"):
                p = body["product"]
                self.edit(chat_id, message_id, product_text(p), product_keyboard(p))
            else:
                self.send(chat_id, "المخزون ما ينفعش يبقى أقل من صفر أو أكبر من الحد المسموح.")
        elif data.startswith("pset:"):
            self.state[tgid] = ("set_stock", int(data[5:]))
            self.send(chat_id, "✏️ ابعت الكمية الجديدة:")
        elif data.startswith("pprice:"):
            self.state[tgid] = ("set_price", int(data[7:]))
            self.send(chat_id, "💰 ابعت السعر الجديد بالجنيه:")
        elif data.startswith("ptog:"):
            status, body = self.store.toggle(tgid, int(data[5:]))
            if status == 200 and body.get("ok"):
                p = body["product"]
                self.edit(chat_id, message_id, product_text(p), product_keyboard(p))

    def _apply_status(self, chat_id, message_id, tgid, order_no, new_status):
        status, body = self.store.set_status(tgid, order_no, new_status)
        o = body.get("order")
        if status == 200 and body.get("ok") and o:
            note = "" if body.get("changed") else "\n\n(الحالة كانت كده أصلًا، ما اتغيرش حاجة)"
            self.edit(chat_id, message_id, order_text(o) + note, order_keyboard(o))
        elif o:  # انتقال غير صالح/قديم: اعرض الحالة الحالية من غير تنفيذ مكرر
            self.edit(chat_id, message_id,
                      order_text(o) + "\n\n⚠️ الإجراء ده مش متاح للحالة الحالية، وما اتنفذش حاجة.",
                      order_keyboard(o))
        else:
            self.edit(chat_id, message_id, "ما قدرتش أنفذ الإجراء، حاول تاني.", menu_keyboard())

    def run_forever(self):
        self._tg_call("deleteWebhook", {"drop_pending_updates": False})
        offset = 0
        while True:
            try:
                res = self._tg_call("getUpdates", {
                    "offset": offset, "timeout": 30,
                    "allowed_updates": ["message", "callback_query"]})
                for update in res.get("result", []):
                    offset = max(offset, update.get("update_id", 0) + 1)
                    try:
                        self.handle_update(update)
                    except Exception as e:
                        print(f"update failed: {type(e).__name__}", flush=True)
            except Exception as e:
                print(f"polling failed: {type(e).__name__}", flush=True)
                time.sleep(5)


def load_env_file():
    env = BASE / ".env"
    if env.is_file():
        for line in env.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


if __name__ == "__main__":
    load_env_file()
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not token or not os.environ.get("INTERNAL_BOT_SECRET"):
        raise SystemExit("TELEGRAM_BOT_TOKEN وINTERNAL_BOT_SECRET مطلوبين في .env")
    print("alkhuraisi admin bot starting", flush=True)
    AdminBot(token, StoreClient()).run_forever()
