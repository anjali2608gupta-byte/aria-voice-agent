"""Aura ke orders aur unke rules. Ye AI par depend nahi karta."""
import re

ORDERS = {
    "ORD-101": {"name": "Priya Sharma", "phone": "4321", "item": "Vitamin C Serum (30ml)", "value": 699,
                "payment": "Prepaid", "status": "Out for Delivery", "note": "BlueDart BD-982103, expected by 6 PM today"},
    "ORD-102": {"name": "Rahul Verma", "phone": "8890", "item": "Hydrating Sunscreen SPF 50", "value": 499,
                "payment": "Prepaid", "status": "Delivered", "note": "Delhivery DL-441029, delivered 14 days ago"},
    "ORD-103": {"name": "Ananya Patel", "phone": "1177", "item": "Green Tea Face Wash + Toner", "value": 850,
                "payment": "COD", "status": "Processing", "note": "ordered 3 hours ago"},
    "ORD-104": {"name": "Karan Mehta", "phone": "5602", "item": "Night Repair Cream", "value": 1250,
                "payment": "Prepaid", "status": "Delivered", "note": "BlueDart BD-982377, delivered 3 days ago"},
    "ORD-105": {"name": "Sneha Iyer", "phone": "7345", "item": "Skincare Gift Box", "value": 2799,
                "payment": "Prepaid", "status": "Shipped", "note": "Delhivery DL-441506, expected in 2 days"},
    "ORD-106": {"name": "Imran Khan", "phone": "2468", "item": "Rose Toner (glass bottle)", "value": 450,
                "payment": "COD", "status": "Delivered", "note": "BlueDart BD-982410, delivered yesterday"},
}

WORDS = {}
for digit, names in enumerate([
    "zero oh shunya शून्य ज़ीरो जीरो", "one ek एक वन", "two do दो टू", "three teen तीन थ्री",
    "four char chaar चार फोर", "five paanch panch पांच पाँच फाइव", "six chhe chah छह सिक्स",
    "seven saat सात सेवन", "eight aath आठ एट", "nine nau नौ नाइन"]):
    for word in names.split():
        WORDS[word] = str(digit)


def digits(text: str) -> str:
    """'ek ek saat saat' ya 'double one double seven' -> '1177'"""
    out, repeat = "", 1
    for token in re.split(r"[\s\-.,]+", str(text).lower()):
        if token in ("double", "डबल"):
            repeat = 2
            continue
        value = WORDS.get(token) or "".join(str(int(c)) for c in token if c.isdecimal())
        if value:
            out += value[0] * repeat + value[1:]
            repeat = 1
    return out


class CallSession:
    """Ek call ki yaad: kaun verify hua, kis cancel ka confirmation baaki hai."""

    def __init__(self):
        self.orders = {k: dict(v) for k, v in ORDERS.items()}
        self.verified = set()
        self.failed = 0
        self.turn = 0          # customer ne kitni baar bola
        self.pending = {}      # order_id -> turn jab confirmation maanga
        self.handoff = None
        self.last_order = None  # aakhri verified order (handoff screen ke liye)

    def get_order_details(self, order_id: str, phone_last4: str) -> dict:
        key = "ORD-" + digits(order_id)
        order = self.orders.get(key)
        if self.failed >= 3:
            return {"ok": False, "error": "Too many failed attempts. Offer a human."}
        if not order or digits(phone_last4) != order["phone"]:
            self.failed += 1
            # jaan boojh kar ek hi message: pata na chale kya galat tha
            return {"ok": False, "error": "Order ID and phone digits do not match. Ask again."}
        self.verified.add(key)
        self.last_order = key
        return {"ok": True, "order_id": key, **{k: v for k, v in order.items() if k != "phone"}}

    def restore_cancelled(self, order_ids: list):
        """Pichhli call mein cancel hue orders ko is call mein bhi Cancelled rakho."""
        for order_id in order_ids:
            order = self.orders.get(str(order_id))
            if order and order["status"] == "Processing":
                order["status"] = "Cancelled"

    def cancel_order(self, order_id: str) -> dict:
        key = "ORD-" + digits(order_id)
        if key not in self.verified:
            return {"ok": False, "error": "Not verified. Verify with get_order_details first."}
        order = self.orders[key]
        if order["status"] != "Processing":
            return {"ok": False, "error": f"Cannot cancel: status is {order['status']}."}
        if key not in self.pending or self.turn <= self.pending[key]:
            self.pending.setdefault(key, self.turn)
            return {"ok": False, "needs_confirmation": True,
                    "error": f"Ask the customer to confirm cancelling {key}, {order['item']}. "
                             "Call again only after they clearly say yes."}
        del self.pending[key]
        order["status"] = "Cancelled"
        return {"ok": True, "order_id": key, "status": "Cancelled"}

    def transfer_to_human(self, reason: str, summary: str) -> dict:
        order = self.orders.get(self.last_order)
        self.handoff = {"customer": order["name"] if order else "Not verified",
                        "order_id": self.last_order or "Not verified",
                        "reason": reason, "summary": summary,
                        "verified_orders": sorted(self.verified)}
        return {"ok": True, "message": "Tell the customer you are connecting them to a person."}
