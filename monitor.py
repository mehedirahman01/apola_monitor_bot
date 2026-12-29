"""Monitor a single product page; no purchase or cart modification."""
import argparse
import json
import logging
import os
import re
import time
import urllib.request
import smtplib
import ssl
from email.message import EmailMessage

URL = "https://khut.shop/product-details/apola-neel"

def classify(stock, cart_enabled, quantity_enabled):
    text = " ".join(stock.lower().split())
    if re.search(r"not available|unavailable|out of stock|sold out|show\s*room|not for delivery", text):
        return "out_of_stock"
    if re.fullmatch(r"0(?:\s*(?:pieces?|pcs|units?))?", text):
        return "out_of_stock"
    positive = bool(re.search(r"\b(?:in stock|available)\b", text))
    positive |= bool(re.fullmatch(r"[1-9]\d*(?:\s*(?:pieces?|pcs|units?|available))?", text))
    if positive and cart_enabled and quantity_enabled:
        return "in_stock"
    return "unknown"

def check():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            # Skip media to reduce data; keep JavaScript and stock requests.
            page.route("**/*", lambda route: route.abort() if route.request.resource_type in {"image", "font", "media"} else route.continue_())
            response = page.goto(URL, wait_until="domcontentloaded", timeout=35000)
            if not response or response.status >= 400:
                raise RuntimeError(f"Product page unavailable (HTTP {response.status if response else 'unknown'})")
            page.wait_for_function(
                """() => {
                    const el = document.querySelector('#stockDisplay');
                    return el && el.textContent.trim() && !/loading/i.test(el.textContent);
                }""", timeout=20000)
            result = page.evaluate("""() => {
                const stock = document.querySelector('#stockDisplay');
                const cart = document.querySelector('#addToCartBtn');
                const qty = document.querySelector('#quantityInput');
                const enabled = el => !!el && !el.hasAttribute('disabled') &&
                    el.getAttribute('aria-disabled') !== 'true' &&
                    !el.classList.contains('disabled') &&
                    !!el.getClientRects().length;
                return {
                    name: cart?.getAttribute('data-name') || '',
                    stock: stock?.innerText.trim() || '',
                    cart: enabled(cart), qty: enabled(qty),
                    price: document.querySelector('#productPrice')?.innerText.trim() || ''
                };
            }""")
            if result["name"].lower() != "apola neel":
                raise RuntimeError("Product identity could not be verified")
            result["status"] = classify(result["stock"], result["cart"], result["qty"])
            return result
        finally:
            browser.close()

def notify_telegram(message):
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        raise RuntimeError("Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID first")
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        raise RuntimeError("Invalid Telegram token format")
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=json.dumps({"chat_id": chat_id, "text": message, "disable_web_page_preview": True}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as res:
            if not json.load(res).get("ok"):
                raise RuntimeError("Telegram did not accept the alert")
    except Exception:
        # Do not log exceptions that might contain the secret token URL.
        raise RuntimeError("Telegram alert failed; check credentials and connectivity") from None

def notify_email(message):
    sender = os.environ["EMAIL_SENDER"]
    password = os.environ["EMAIL_PASSWORD"]
    receiver = os.environ["EMAIL_RECEIVER"]

    msg = EmailMessage()
    msg["Subject"] = "Apola Neel Stock Alert"
    msg["From"] = sender
    msg["To"] = receiver
    msg.set_content(message)

    with smtplib.SMTP_SSL(
        "smtp.gmail.com", 465,
        context=ssl.create_default_context(),
        timeout=20
    ) as server:
        server.login(sender, password)
        server.send_message(msg)


def notify(message):
    failed = []
    for channel, send in [
        ("Telegram", notify_telegram),
        ("Email", notify_email)
    ]:
        try:
            send(message)
            logging.info("%s notification sent", channel)
        except Exception:
            failed.append(channel)
            logging.error("%s notification failed", channel)

    if failed:
        raise RuntimeError("Failed: " + ", ".join(failed))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--loop", action="store_true", help="Run continuously")
    parser.add_argument("--interval", type=int, default=300, help="Seconds between checks in loop mode")
    parser.add_argument("--test-alert", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="Check stock without sending a message")
    args = parser.parse_args()
    if args.interval < 60:
        parser.error("Use at least 60 seconds between checks")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.test_alert:
        notify(f"Test alert: Apola Neel monitor is connected.\n{URL}")
        return
    alerted = False
    while True:
        started = time.monotonic()
        try:
            result = check()
            logging.info("Stock: %s | status: %s | cart: %s | qty: %s", result["stock"], result["status"], result["cart"], result["qty"])
            if result["status"] == "in_stock" and not alerted and not args.dry_run:
                notify(f"RESTOCK ALERT: Apola Neel appears available!\nStock: {result['stock']}\nPrice: {result['price'] or 'See product page'}\nOrder now: {URL}")
                alerted = True
            elif result["status"] == "out_of_stock":
                alerted = False
            if result["status"] == "unknown":
                raise RuntimeError("Stock is uncertain; no notification sent")
        except Exception as exc:
            logging.error("Check failed: %s", exc)
            if not args.loop:
                raise SystemExit(1)
        if not args.loop:
            return
        time.sleep(max(1, args.interval - (time.monotonic() - started)))

if __name__ == "__main__":
    main()
