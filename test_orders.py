"""Chalao: python test_orders.py  (voice nahi, isliye Sarvam credit nahi lagta)"""
from orders import CallSession, digits

assert digits("ek ek saat saat") == "1177"
assert digits("double one double seven") == "1177"
assert digits("ORD one zero three") == "103"

call = CallSession()
assert not call.cancel_order("ORD-103")["ok"]                      # bina verify
assert not call.get_order_details("ORD-103", "0000")["ok"]         # galat phone
assert not call.get_order_details("", "")["ok"]                    # khaali input
assert call.get_order_details("ORD-103", "1177")["ok"]
assert call.cancel_order("ORD-103")["needs_confirmation"]
assert not call.cancel_order("ORD-103")["ok"]                      # customer ne haan nahi bola
call.turn += 1                                                     # customer bola
assert call.cancel_order("ORD-103")["ok"]
assert call.get_order_details("ORD-103", "1177")["status"] == "Cancelled"
assert call.get_order_details("ORD-105", "7345")["ok"]
assert not call.cancel_order("ORD-105")["ok"]                      # Shipped
call.transfer_to_human("damaged", "Jar toota hua hai")
assert call.handoff["order_id"] == "ORD-105" and call.handoff["customer"] == "Sneha Iyer"
new_call = CallSession()
new_call.restore_cancelled(["ORD-103", "ORD-105"])
assert new_call.orders["ORD-103"]["status"] == "Cancelled"         # agli call mein yaad
assert new_call.orders["ORD-105"]["status"] == "Shipped"           # sirf Processing badalta hai
print("Sab tests pass")
