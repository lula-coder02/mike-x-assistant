"""Mike X Assistant - naya assistant string session banane ki script.

Chalana (mike-x-assistant folder ke andar, venv on karke):
    python make_session.py

Ye tumse phone number (country code ke saath, jaise +91...) mangegi,
Telegram us number par OTP bhejega, OTP daalte hi ek lambi STRING
banegi. Wahi string .env file ki STRING_SESSION wali line me daalni hai.
Uske baad bot restart karna.

DHYAAN: ye string tumhare account ki chaabi hai - kisi ko mat bhejna,
kisi group/chat me mat daalna.
"""

import os
import sys

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:
    pass

from pyrogram import Client


def main():
    api_id = os.getenv("API_ID", "").strip()
    api_hash = os.getenv("API_HASH", "").strip()
    if not api_id or not api_hash:
        print("API_ID / API_HASH .env me nahi mila.")
        api_id = input("API_ID likho: ").strip()
        api_hash = input("API_HASH likho: ").strip()
    try:
        api_id = int(api_id)
    except ValueError:
        print("API_ID sirf number hota hai, dobara check karo.")
        sys.exit(1)

    phone = input("Naye assistant account ka number (country code ke saath, jaise +91...): ").strip()
    if not phone:
        print("Number khali hai, band kar raha hu.")
        sys.exit(1)

    app = Client(
        "mike_new_assistant",
        api_id=api_id,
        api_hash=api_hash,
        phone_number=phone,
        in_memory=True,
    )

    with app:
        me = app.get_me()
        session = app.export_session_string()
        print()
        print("Login ho gaya:", me.first_name, "| ID:", me.id)
        print()
        print("Neeche wali poori line copy karke .env ki STRING_SESSION me daal do:")
        print()
        print(session)
        print()
        with open("new_session.txt", "w") as f:
            f.write(session)
        print("Wahi string new_session.txt file me bhi save kar di hai (backup ke liye).")
        print("DHYAAN: ye string kisi ko mat bhejna - ye tumhare account ki chaabi hai.")


if __name__ == "__main__":
    main()
