# Apola Neel stock monitor

Monitors https://khut.shop/product-details/apola-neel. The live page was inspected
on 18 December 2026: stock is rendered in #stockDisplay, the product cart is
#addToCartBtn, quantity is #quantityInput, and price is #productPrice.
At that time the stock read "Not available" and the cart and quantity were disabled.
The exact future positive stock wording is not yet verified.

## Telegram setup

1. Open @BotFather in Telegram, send /newbot and follow the instructions.
2. Save the private bot token. Open the new bot and send /start.
3. On your computer run this command in a Bash/Zsh terminal:
   ```bash
   read -rs 'TOKEN?Bot token: '; echo
   curl -s "https://api.telegram.org/bot${TOKEN}/getUpdates"
   unset TOKEN
   ```
   On Bash use `read -rsp 'Bot token: ' TOKEN` instead of the Zsh read command.
   In the JSON response look for message.chat.id (your numerical chat ID). Keep
   the token private and never put it in a repository.
4. Save the bot token and chat ID in GitHub Actions secrets, or set them locally.

## Free GitHub Actions

1. Unzip the folder and create a public GitHub repository, e.g.
   apola-stock-monitor. Public repository standard runners are free.
2. Upload all contents at the repository root, including the hidden
   .github/workflows/monitor.yml path. Use git or create the workflow file
   manually through GitHub if the hidden folder is omitted.
3. Open Settings > Secrets and variables > Actions > New repository secret.
   Create TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID.
4. Open Actions > Apola Neel stock monitor > Run workflow and enable
   test_alert. Confirm Telegram receives the test.
5. Run again with test_alert off. Inspect logs; the stock check should report
   out_of_stock if the product is still unavailable.
6. Scheduled checks then run every five minutes (UTC minute 2, 7, 12, etc.).

GitHub schedules can be delayed or dropped, and public repository schedules
disable after 60 days without repository activity. Runner preparation may
also take time. This mode sends a reminder per positive check until stock is
gone. It is not a guaranteed five-minute alarm.

## Always-on machine (recommended for time-critical restocks)

Use a Mac, laptop or Linux VPS with Python 3.10+ and enough memory for Chromium.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium
```

On Linux install browser dependencies too: `python -m playwright install --with-deps chromium`.

Set your variables privately (use your own values):
```bash
export TELEGRAM_BOT_TOKEN='YOUR_TOKEN'
export TELEGRAM_CHAT_ID='YOUR_CHAT_ID'
python monitor.py --test-alert
python monitor.py --dry-run
python monitor.py --loop --interval 300
```

Use a process supervisor (such as systemd on a VPS) to keep it running and
restart after crashes/reboots. On Mac, use `caffeinate -i python monitor.py --loop --interval 300`
while plugged in and awake. A local machine cannot check during sleep or
network outages. The loop sends one alert per in-stock period while running.

Run tests: `python -m unittest -v`.

No AI APIs, no purchases or cart clicks. The checks are best effort; website
changes, stock wording changes, network failures, blocking and hosting delays
can affect them. Review logs after setup and keep the hourly ChatGPT task until
you've verified the new monitor works.
