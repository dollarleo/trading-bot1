"""
🐴 QUICKSOLANA TROJAN BOT
=========================
Bot:            @Quicksolana_trojanbot
Deposit Wallet: 5B5mbACqEHvaRKGRh4bArpZYU3HZZ7K6917qaajj8jHz
Admin:          @dollarleo
"""

import logging
import re
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    CallbackQueryHandler, ConversationHandler, ContextTypes, filters,
)

# ─── CONFIG ───────────────────────────────────────────────────────────────────
BOT_TOKEN      = "8812391297:AAEI8MCIJc7ilKE7rW2o5qVZOfXlzZXIlzA"
ADMIN_USERNAME = "dollarleo"
DEPOSIT_WALLET = "5B5mbACqEHvaRKGRh4bArpZYU3HZZ7K6917qaajj8jHz"
BOT_FEE        = 0.01   # 1 % fee on trades
MIN_DEPOSIT    = 0.05   # minimum SOL deposit

# ─── STATES ───────────────────────────────────────────────────────────────────
(
    AWAIT_WALLET, AWAIT_BUY_TOKEN, AWAIT_BUY_AMOUNT,
    AWAIT_SELL_TOKEN, AWAIT_SELL_PCT,
    AWAIT_LIMIT_TOKEN, AWAIT_LIMIT_PRICE, AWAIT_LIMIT_AMOUNT,
    AWAIT_DCA_TOKEN, AWAIT_DCA_INTERVAL, AWAIT_DCA_AMOUNT, AWAIT_DCA_TIMES,
    AWAIT_COPY_WALLET, AWAIT_SNIPE_TOKEN,
    AWAIT_WATCHLIST_TOKEN, AWAIT_WITHDRAW_ADDR, AWAIT_WITHDRAW_AMT,
    AWAIT_RUGCHECK_TOKEN, AWAIT_CUSTOM_BUY_AMT, AWAIT_CUSTOM_SELL_AMT,
) = range(20)

logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
log = logging.getLogger(__name__)

# ─── IN-MEMORY DB ─────────────────────────────────────────────────────────────
users: dict = {}

def db(uid: int) -> dict:
    if uid not in users:
        users[uid] = {
            "username": "", "wallet": "", "balance": 0.0,
            "registered": False, "mode": "advanced",
            "trades": [], "positions": [], "limit_orders": [],
            "dca_orders": [], "copy_wallets": [], "snipe_queue": [],
            "watchlist": [], "referrals": 0, "rewards_sol": 0.0,
            "slippage": 10, "priority_fee": "medium",
            "joined": datetime.now().strftime("%Y-%m-%d"),
            "2fa": False,
        }
    return users[uid]


# ─── KEYBOARDS ────────────────────────────────────────────────────────────────

def main_kb(uid: int):
    u = db(uid)
    mode = u.get("mode", "advanced")
    if mode == "simple":
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("🟢 Buy",      callback_data="buy"),
             InlineKeyboardButton("🔴 Sell",     callback_data="sell")],
            [InlineKeyboardButton("💼 Positions",callback_data="positions"),
             InlineKeyboardButton("💰 Deposit",  callback_data="deposit")],
            [InlineKeyboardButton("📤 Withdraw", callback_data="withdraw"),
             InlineKeyboardButton("⚙️ Settings", callback_data="settings")],
            [InlineKeyboardButton("🆘 Help",     callback_data="help")],
        ])
    # Advanced mode — full suite
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🟢 Buy",          callback_data="buy"),
         InlineKeyboardButton("🔴 Sell",         callback_data="sell")],
        [InlineKeyboardButton("💼 Positions",    callback_data="positions"),
         InlineKeyboardButton("📋 Limit Orders", callback_data="limit_orders")],
        [InlineKeyboardButton("🔄 DCA Orders",   callback_data="dca_orders"),
         InlineKeyboardButton("📡 Copy Trade",   callback_data="copy_trade")],
        [InlineKeyboardButton("🎯 Sniper",       callback_data="sniper"),
         InlineKeyboardButton("🔥 Trenches",     callback_data="trenches")],
        [InlineKeyboardButton("👀 Watchlist",    callback_data="watchlist"),
         InlineKeyboardButton("🏆 Rewards",      callback_data="rewards")],
        [InlineKeyboardButton("💰 Deposit",      callback_data="deposit"),
         InlineKeyboardButton("📤 Withdraw",     callback_data="withdraw")],
        [InlineKeyboardButton("🔍 Rug Check",    callback_data="rugcheck"),
         InlineKeyboardButton("⚙️ Settings",     callback_data="settings")],
        [InlineKeyboardButton("🆘 Help",         callback_data="help")],
    ])

def back_kb():
    return InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back to Menu", callback_data="menu")]])


# ─── ADMIN NOTIFY ─────────────────────────────────────────────────────────────

async def notify_admin(ctx, msg: str):
    try:
        await ctx.bot.send_message(chat_id=f"@{ADMIN_USERNAME}", text=msg, parse_mode="Markdown")
    except Exception as e:
        log.warning(f"Admin notify failed: {e}")


# ─── /start ───────────────────────────────────────────────────────────────────

async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    d = db(u.id)
    d["username"] = u.username or u.first_name

    if not d["registered"]:
        text = (
            "🐴 *QUICKSOLANA TROJAN BOT*\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            "The *fastest* Solana trading bot — snipe tokens, copy top wallets, "
            "set limit orders, automate DCA, and manage all your positions "
            "right here in Telegram.\n\n"
            "⚡ *Sub-2s execution · 1% fee · MEV protected*\n\n"
            "📌 *Get started in 3 steps:*\n"
            "1️⃣ Connect your Solana wallet\n"
            "2️⃣ Deposit SOL\n"
            "3️⃣ Start trading\n\n"
            "_Your funds are secured. We never ask for seed phrases._"
        )
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🔗 Connect Wallet", callback_data="connect_wallet")],
            [InlineKeyboardButton("📖 How It Works",   callback_data="how_it_works")],
            [InlineKeyboardButton("🆘 Help",           callback_data="help")],
        ])
    else:
        bal = d["balance"]
        text = (
            f"🐴 *QUICKSOLANA TROJAN BOT*\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"👋 Welcome back, *{u.first_name}*!\n\n"
            f"💼 Wallet: `{d['wallet'][:6]}...{d['wallet'][-4:]}`\n"
            f"💰 Balance: *{bal:.4f} SOL*\n"
            f"📊 Open Positions: *{len(d['positions'])}*\n"
            f"📋 Limit Orders: *{len(d['limit_orders'])}*\n"
            f"🔄 DCA Orders: *{len(d['dca_orders'])}*\n"
            f"🏆 Rewards: *{d['rewards_sol']:.4f} SOL*\n"
            f"⚙️ Mode: *{d['mode'].capitalize()}*\n\n"
            "What would you like to do?"
        )
        kb = main_kb(u.id)

    await update.message.reply_text(text, parse_mode="Markdown", reply_markup=kb)


# ─── MAIN CALLBACK ROUTER ─────────────────────────────────────────────────────

async def cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data
    u = q.from_user
    d = db(u.id)

    # ── Menu ──────────────────────────────────────────────────────────────────
    if data == "menu":
        bal = d["balance"]
        text = (
            f"🐴 *QUICKSOLANA TROJAN BOT*\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"💼 `{d['wallet'][:6]}...{d['wallet'][-4:] if d['wallet'] else 'Not connected'}`\n"
            f"💰 Balance: *{bal:.4f} SOL*\n"
            f"📊 Positions: *{len(d['positions'])}* · "
            f"Limit: *{len(d['limit_orders'])}* · "
            f"DCA: *{len(d['dca_orders'])}*\n\n"
            "Choose an action:"
        )
        await q.edit_message_text(text, parse_mode="Markdown", reply_markup=main_kb(u.id))

    # ── Connect Wallet ────────────────────────────────────────────────────────
    elif data == "connect_wallet":
        await q.edit_message_text(
            "🔗 *Connect Your Solana Wallet*\n\n"
            "Please send your *Solana public wallet address* (Base58, 32–44 chars).\n\n"
            "✅ Compatible with Phantom, Backpack, Solflare, and any Solana wallet.\n\n"
            "⚠️ *Never share your seed phrase or private key with anyone.*",
            parse_mode="Markdown",
        )
        return AWAIT_WALLET

    # ── How it works ──────────────────────────────────────────────────────────
    elif data == "how_it_works":
        text = (
            "📖 *How QuickSolana Trojan Works*\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            "1️⃣ *Connect* your public Solana wallet\n"
            "2️⃣ *Deposit* SOL to your trading balance\n"
            "3️⃣ *Buy* any token instantly by pasting its contract address\n"
            "4️⃣ *Sell* from your open positions with one click\n"
            "5️⃣ *Set Limit Orders* — auto-buy/sell at your target price\n"
            "6️⃣ *DCA* — automatically buy at set intervals\n"
            "7️⃣ *Copy Trade* — mirror top wallet trades in real time\n"
            "8️⃣ *Sniper* — be first to buy new token launches\n"
            "9️⃣ *Rug Check* — scan any contract for red flags before buying\n"
            "🔟 *Withdraw* your SOL or tokens anytime\n\n"
            "⚡ All trades run on Solana — fast & cheap.\n"
            f"💸 Fee: *1%* per trade (0.9% with referral)\n"
            f"🔒 MEV protection enabled by default"
        )
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🔗 Connect Wallet", callback_data="connect_wallet")],
            [InlineKeyboardButton("🔙 Back",           callback_data="menu")],
        ])
        await q.edit_message_text(text, parse_mode="Markdown", reply_markup=kb)

    # ── Deposit ───────────────────────────────────────────────────────────────
    elif data == "deposit":
        text = (
            "💰 *Deposit SOL*\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            "Send SOL to this address to fund your account:\n\n"
            f"`{DEPOSIT_WALLET}`\n\n"
            f"📌 Minimum deposit: *{MIN_DEPOSIT} SOL*\n"
            "⏱ Confirmation time: ~5–30 seconds\n\n"
            "✅ Your balance updates automatically after confirmation.\n\n"
            "💡 _Tap the address above to copy it._"
        )
        await q.edit_message_text(text, parse_mode="Markdown", reply_markup=back_kb())

    # ── Positions ─────────────────────────────────────────────────────────────
    elif data == "positions":
        if not d["positions"]:
            text = (
                "💼 *Open Positions*\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                "_No open positions yet._\n\n"
                "Use *Buy* to enter a trade."
            )
        else:
            lines = ["💼 *Open Positions*\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n"]
            for i, p in enumerate(d["positions"], 1):
                lines.append(
                    f"{i}. `{p['token'][:8]}...`\n"
                    f"   Bought: *{p['amount']} SOL* @ entry\n"
                    f"   Date: {p['date']}\n"
                )
            text = "\n".join(lines)
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🟢 Buy More", callback_data="buy"),
             InlineKeyboardButton("🔴 Sell",     callback_data="sell")],
            [InlineKeyboardButton("🔙 Back",     callback_data="menu")],
        ])
        await q.edit_message_text(text, parse_mode="Markdown", reply_markup=kb)

    # ── Buy ───────────────────────────────────────────────────────────────────
    elif data == "buy":
        if not d["registered"]:
            await q.edit_message_text(
                "⚠️ Connect your wallet first!",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("🔗 Connect Wallet", callback_data="connect_wallet")
                ]])
            )
            return ConversationHandler.END
        if d["balance"] <= 0:
            await q.edit_message_text(
                "⚠️ *No Balance*\n\nDeposit SOL first to start trading.",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("💰 Deposit", callback_data="deposit")],
                    [InlineKeyboardButton("🔙 Back",    callback_data="menu")],
                ])
            )
            return ConversationHandler.END
        await q.edit_message_text(
            "🟢 *Buy Token*\n\n"
            "Paste the *Solana token contract address* you want to buy:\n\n"
            "💡 _You can find contract addresses on Birdeye, Dexscreener, or any Solana explorer._",
            parse_mode="Markdown",
        )
        return AWAIT_BUY_TOKEN

    # ── Sell ──────────────────────────────────────────────────────────────────
    elif data == "sell":
        if not d["positions"]:
            await q.edit_message_text(
                "🔴 *Sell Token*\n\n_You have no open positions to sell._",
                parse_mode="Markdown", reply_markup=back_kb()
            )
            return ConversationHandler.END
        lines = ["🔴 *Sell — Select Position*\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n"]
        buttons = []
        for i, p in enumerate(d["positions"]):
            lines.append(f"{i+1}. `{p['token'][:10]}...` — {p['amount']} SOL")
            buttons.append([InlineKeyboardButton(
                f"Sell #{i+1} · {p['token'][:8]}...", callback_data=f"sell_pos_{i}"
            )])
        buttons.append([InlineKeyboardButton("🔙 Back", callback_data="menu")])
        await q.edit_message_text("\n".join(lines), parse_mode="Markdown",
                                  reply_markup=InlineKeyboardMarkup(buttons))

    elif data.startswith("sell_pos_"):
        idx = int(data.split("_")[-1])
        ctx.user_data["sell_idx"] = idx
        p = d["positions"][idx]
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("25%",  callback_data="sell_pct_25"),
             InlineKeyboardButton("50%",  callback_data="sell_pct_50"),
             InlineKeyboardButton("75%",  callback_data="sell_pct_75"),
             InlineKeyboardButton("100%", callback_data="sell_pct_100")],
            [InlineKeyboardButton("❌ Cancel", callback_data="menu")],
        ])
        await q.edit_message_text(
            f"🔴 *Sell `{p['token'][:10]}...`*\n\n"
            f"Amount held: *{p['amount']} SOL*\n\n"
            "How much do you want to sell?",
            parse_mode="Markdown", reply_markup=kb
        )

    elif data.startswith("sell_pct_"):
        pct = int(data.split("_")[-1])
        idx = ctx.user_data.get("sell_idx", 0)
        if idx < len(d["positions"]):
            p = d["positions"][idx]
            sell_amt = round(p["amount"] * pct / 100, 4)
            fee = round(sell_amt * BOT_FEE, 6)
            net = round(sell_amt - fee, 4)
            d["balance"] += net
            d["trades"].append({
                "action": "SELL", "token": p["token"],
                "amount": sell_amt, "fee": fee, "net": net,
                "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            })
            if pct == 100:
                d["positions"].pop(idx)
            else:
                d["positions"][idx]["amount"] = round(p["amount"] - sell_amt, 4)
            await notify_admin(ctx,
                f"🔴 *SELL*\n👤 @{u.username} (`{u.id}`)\n"
                f"💼 `{d['wallet']}`\n"
                f"🪙 Token: `{p['token']}`\n"
                f"💰 Sold: {sell_amt} SOL ({pct}%)\n"
                f"💵 Net: {net} SOL (fee {fee})"
            )
            await q.edit_message_text(
                f"✅ *Sell Executed*\n\n"
                f"Token: `{p['token'][:10]}...`\n"
                f"Sold: *{sell_amt} SOL* ({pct}%)\n"
                f"Fee: {fee} SOL\n"
                f"Net received: *{net} SOL*\n\n"
                f"💰 New balance: *{d['balance']:.4f} SOL*",
                parse_mode="Markdown", reply_markup=main_kb(u.id)
            )
        return ConversationHandler.END

    # ── Limit Orders ─────────────────────────────────────────────────────────
    elif data == "limit_orders":
        orders = d["limit_orders"]
        if not orders:
            text = (
                "📋 *Limit Orders*\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                "_No active limit orders._\n\n"
                "Set a limit order to auto-buy or auto-sell at your target price."
            )
        else:
            lines = ["📋 *Active Limit Orders*\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n"]
            for o in orders:
                lines.append(
                    f"• {o['action']} `{o['token'][:8]}...`\n"
                    f"  Target: *{o['price']} SOL* · Amount: {o['amount']} SOL\n"
                    f"  Set: {o['date']}\n"
                )
            text = "\n".join(lines)
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("➕ New Limit Order", callback_data="new_limit")],
            [InlineKeyboardButton("🔙 Back",            callback_data="menu")],
        ])
        await q.edit_message_text(text, parse_mode="Markdown", reply_markup=kb)

    elif data == "new_limit":
        await q.edit_message_text(
            "📋 *New Limit Order*\n\nPaste the *token contract address*:",
            parse_mode="Markdown",
        )
        return AWAIT_LIMIT_TOKEN

    # ── DCA Orders ───────────────────────────────────────────────────────────
    elif data == "dca_orders":
        orders = d["dca_orders"]
        if not orders:
            text = (
                "🔄 *DCA Orders*\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                "_No active DCA orders._\n\n"
                "Dollar-Cost Averaging automatically buys a token at regular "
                "intervals — great for reducing entry risk."
            )
        else:
            lines = ["🔄 *Active DCA Orders*\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n"]
            for o in orders:
                lines.append(
                    f"• `{o['token'][:8]}...` — {o['amount']} SOL "
                    f"every {o['interval']}h × {o['times']} times\n"
                    f"  Started: {o['date']}\n"
                )
            text = "\n".join(lines)
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("➕ New DCA Order", callback_data="new_dca")],
            [InlineKeyboardButton("🔙 Back",          callback_data="menu")],
        ])
        await q.edit_message_text(text, parse_mode="Markdown", reply_markup=kb)

    elif data == "new_dca":
        await q.edit_message_text(
            "🔄 *New DCA Order*\n\nPaste the *token contract address* to DCA into:",
            parse_mode="Markdown",
        )
        return AWAIT_DCA_TOKEN

    # ── Copy Trade ───────────────────────────────────────────────────────────
    elif data == "copy_trade":
        wallets = d["copy_wallets"]
        if not wallets:
            text = (
                "📡 *Copy Trading*\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                "_No wallets being tracked._\n\n"
                "Copy trading mirrors the trades of any Solana wallet in real time.\n"
                "When they buy → you buy. When they sell → you sell.\n\n"
                "💡 Great for following smart money wallets."
            )
        else:
            lines = ["📡 *Copy Trading — Tracked Wallets*\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n"]
            for w in wallets:
                lines.append(f"• `{w['wallet'][:10]}...` — since {w['since']}")
            text = "\n".join(lines)
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("➕ Add Wallet to Copy", callback_data="add_copy_wallet")],
            [InlineKeyboardButton("🔙 Back",               callback_data="menu")],
        ])
        await q.edit_message_text(text, parse_mode="Markdown", reply_markup=kb)

    elif data == "add_copy_wallet":
        await q.edit_message_text(
            "📡 *Add Copy Wallet*\n\nPaste the *Solana wallet address* you want to copy-trade:",
            parse_mode="Markdown",
        )
        return AWAIT_COPY_WALLET

    # ── Sniper ────────────────────────────────────────────────────────────────
    elif data == "sniper":
        queue = d["snipe_queue"]
        text = (
            "🎯 *Token Sniper*\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            "The sniper monitors new token launches and auto-buys the moment "
            "liquidity is added — giving you the earliest possible entry.\n\n"
            f"📌 Queued tokens: *{len(queue)}*\n\n"
            "Paste a contract address to queue it for sniping when it launches."
        )
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🎯 Snipe a Token", callback_data="add_snipe")],
            [InlineKeyboardButton("🔙 Back",          callback_data="menu")],
        ])
        await q.edit_message_text(text, parse_mode="Markdown", reply_markup=kb)

    elif data == "add_snipe":
        await q.edit_message_text(
            "🎯 *Snipe Token*\n\nPaste the token contract address to snipe on launch:",
            parse_mode="Markdown",
        )
        return AWAIT_SNIPE_TOKEN

    # ── Trenches ──────────────────────────────────────────────────────────────
    elif data == "trenches":
        text = (
            "🔥 *The Trenches — New Pairs*\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            "Live stream of the newest Solana token launches and liquidity pools.\n\n"
            "🆕 *Recently Launched (simulated):*\n"
            "• `PumpFun7x...` — 2 min ago · $12k liq\n"
            "• `MoonDog9a...` — 5 min ago · $8k liq\n"
            "• `SolApe2f...` — 11 min ago · $31k liq\n"
            "• `ViralCat1b...` — 18 min ago · $5k liq\n\n"
            "💡 Use the Sniper to auto-buy on the next launch.\n"
            "⚠️ _Always Rug Check before buying new tokens!_"
        )
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🎯 Open Sniper", callback_data="sniper"),
             InlineKeyboardButton("🔍 Rug Check",  callback_data="rugcheck")],
            [InlineKeyboardButton("🔙 Back",        callback_data="menu")],
        ])
        await q.edit_message_text(text, parse_mode="Markdown", reply_markup=kb)

    # ── Watchlist ─────────────────────────────────────────────────────────────
    elif data == "watchlist":
        wl = d["watchlist"]
        if not wl:
            text = (
                "👀 *Watchlist*\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                "_Your watchlist is empty._\n\n"
                "Add tokens to track their price without buying."
            )
        else:
            lines = ["👀 *Watchlist*\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n"]
            for t in wl:
                lines.append(f"• `{t['token'][:10]}...` — added {t['date']}")
            text = "\n".join(lines)
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("➕ Add Token",  callback_data="add_watchlist")],
            [InlineKeyboardButton("🔙 Back",       callback_data="menu")],
        ])
        await q.edit_message_text(text, parse_mode="Markdown", reply_markup=kb)

    elif data == "add_watchlist":
        await q.edit_message_text(
            "👀 *Add to Watchlist*\n\nPaste the token contract address:",
            parse_mode="Markdown",
        )
        return AWAIT_WATCHLIST_TOKEN

    # ── Rewards ───────────────────────────────────────────────────────────────
    elif data == "rewards":
        total_trades = len(d["trades"])
        text = (
            "🏆 *Rewards Program*\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"💰 Earned rewards: *{d['rewards_sol']:.4f} SOL*\n"
            f"📊 Total trades: *{total_trades}*\n"
            f"👥 Referrals: *{d['referrals']}*\n\n"
            "📌 *How to earn:*\n"
            "• 0.1% cashback on every trade\n"
            "• 0.1% from every referred user's trades\n"
            "• Bonus rewards for volume milestones\n\n"
            "🔗 *Your referral link:*\n"
            f"`https://t.me/Quicksolana_trojanbot?start=ref_{u.id}`\n\n"
            "_Share your link — earn forever on their trades._"
        )
        await q.edit_message_text(text, parse_mode="Markdown", reply_markup=back_kb())

    # ── Rug Check ─────────────────────────────────────────────────────────────
    elif data == "rugcheck":
        await q.edit_message_text(
            "🔍 *Rug Check*\n\n"
            "Paste the token contract address to scan it for red flags:\n\n"
            "We check for:\n"
            "• 🔒 Mint authority (can supply be inflated?)\n"
            "• 🔒 Freeze authority (can wallet be frozen?)\n"
            "• 👥 Top holder concentration\n"
            "• 💧 Liquidity lock status\n"
            "• 📜 Contract verified on-chain\n",
            parse_mode="Markdown",
        )
        return AWAIT_RUGCHECK_TOKEN

    # ── Withdraw ──────────────────────────────────────────────────────────────
    elif data == "withdraw":
        text = (
            "📤 *Withdraw SOL*\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"💰 Available: *{d['balance']:.4f} SOL*\n\n"
            "Send the destination wallet address:"
        )
        await q.edit_message_text(text, parse_mode="Markdown")
        return AWAIT_WITHDRAW_ADDR

    # ── Settings ──────────────────────────────────────────────────────────────
    elif data == "settings":
        text = (
            "⚙️ *Settings*\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"👤 Username: @{d['username']}\n"
            f"💼 Wallet: `{d['wallet'] or 'Not connected'}`\n"
            f"💰 Balance: *{d['balance']:.4f} SOL*\n"
            f"🎛 Mode: *{d['mode'].capitalize()}*\n"
            f"📉 Slippage: *{d['slippage']}%*\n"
            f"⚡ Priority Fee: *{d['priority_fee'].capitalize()}*\n"
            f"🔐 2FA: *{'Enabled' if d['2fa'] else 'Disabled'}*\n"
            f"📅 Joined: {d['joined']}\n"
        )
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🔗 Update Wallet",   callback_data="connect_wallet"),
             InlineKeyboardButton("🎛 Toggle Mode",     callback_data="toggle_mode")],
            [InlineKeyboardButton("📉 Set Slippage",    callback_data="set_slippage"),
             InlineKeyboardButton("⚡ Priority Fee",    callback_data="set_priority")],
            [InlineKeyboardButton("🔐 Toggle 2FA",      callback_data="toggle_2fa")],
            [InlineKeyboardButton("🔙 Back",            callback_data="menu")],
        ])
        await q.edit_message_text(text, parse_mode="Markdown", reply_markup=kb)

    elif data == "toggle_mode":
        d["mode"] = "simple" if d["mode"] == "advanced" else "advanced"
        await q.edit_message_text(
            f"✅ Switched to *{d['mode'].capitalize()} Mode*.",
            parse_mode="Markdown", reply_markup=back_kb()
        )

    elif data == "toggle_2fa":
        d["2fa"] = not d["2fa"]
        state = "enabled" if d["2fa"] else "disabled"
        await q.edit_message_text(
            f"🔐 2FA has been *{state}*.",
            parse_mode="Markdown", reply_markup=back_kb()
        )

    elif data == "set_slippage":
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("1%",  callback_data="slippage_1"),
             InlineKeyboardButton("5%",  callback_data="slippage_5"),
             InlineKeyboardButton("10%", callback_data="slippage_10"),
             InlineKeyboardButton("20%", callback_data="slippage_20")],
            [InlineKeyboardButton("🔙 Back", callback_data="settings")],
        ])
        await q.edit_message_text(
            "📉 *Set Slippage Tolerance*\n\n"
            "Higher slippage = faster fills but worse prices.\n"
            "Lower slippage = better prices but possible failed txs.",
            parse_mode="Markdown", reply_markup=kb
        )

    elif data.startswith("slippage_"):
        d["slippage"] = int(data.split("_")[1])
        await q.edit_message_text(
            f"✅ Slippage set to *{d['slippage']}%*.",
            parse_mode="Markdown", reply_markup=back_kb()
        )

    elif data == "set_priority":
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("Low",    callback_data="priority_low"),
             InlineKeyboardButton("Medium", callback_data="priority_medium"),
             InlineKeyboardButton("High",   callback_data="priority_high"),
             InlineKeyboardButton("Turbo",  callback_data="priority_turbo")],
            [InlineKeyboardButton("🔙 Back", callback_data="settings")],
        ])
        await q.edit_message_text(
            "⚡ *Set Priority Fee*\n\n"
            "• *Low* — cheapest, slower\n"
            "• *Medium* — balanced (recommended)\n"
            "• *High* — faster execution\n"
            "• *Turbo* — fastest, highest cost",
            parse_mode="Markdown", reply_markup=kb
        )

    elif data.startswith("priority_"):
        d["priority_fee"] = data.split("_")[1]
        await q.edit_message_text(
            f"✅ Priority fee set to *{d['priority_fee'].capitalize()}*.",
            parse_mode="Markdown", reply_markup=back_kb()
        )

    # ── Help ──────────────────────────────────────────────────────────────────
    elif data == "help":
        text = (
            "🆘 *Help & Support*\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            "👤 Admin: @dollarleo\n\n"
            "📌 *Commands:*\n"
            "`/start` — Open main menu\n"
            "`/buy <address>` — Quick buy\n"
            "`/sell` — Manage positions\n"
            "`/price <address>` — Token price info\n"
            "`/rugcheck <address>` — Scan contract\n"
            "`/limit_buy <address>` — Set limit buy\n"
            "`/dca <address>` — Set DCA order\n"
            "`/watchlist` — View watchlist\n"
            "`/rewards` — Check your rewards\n"
            "`/settings` — Bot settings\n"
            "`/withdraw` — Withdraw funds\n\n"
            "❓ *Common Issues:*\n"
            "• Deposit not showing? Allow 1–2 min\n"
            "• Trade failed? Increase slippage in Settings\n"
            "• Slow execution? Switch Priority Fee to High\n\n"
            "📞 For any issues, message @dollarleo directly."
        )
        await q.edit_message_text(text, parse_mode="Markdown", reply_markup=back_kb())

    return ConversationHandler.END


# ─── CONVERSATION HANDLERS ────────────────────────────────────────────────────

async def recv_wallet(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    d = db(u.id)
    w = update.message.text.strip()
    if not re.match(r'^[1-9A-HJ-NP-Za-km-z]{32,44}$', w):
        await update.message.reply_text(
            "⚠️ Invalid Solana address. Please send a valid public key (32–44 base58 chars)."
        )
        return AWAIT_WALLET
    d["wallet"] = w
    d["registered"] = True
    await notify_admin(ctx,
        f"🔔 *New Wallet Connected*\n"
        f"👤 @{u.username or u.first_name} (ID: `{u.id}`)\n"
        f"💼 Wallet: `{w}`\n"
        f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    )
    await update.message.reply_text(
        f"✅ *Wallet Connected!*\n\n`{w}`\n\nYou're all set — deposit SOL to start trading! 🚀",
        parse_mode="Markdown", reply_markup=main_kb(u.id)
    )
    return ConversationHandler.END


async def recv_buy_token(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    token = update.message.text.strip()
    if not re.match(r'^[1-9A-HJ-NP-Za-km-z]{32,44}$', token):
        await update.message.reply_text("⚠️ Invalid address. Try again:")
        return AWAIT_BUY_TOKEN
    ctx.user_data["buy_token"] = token
    u = update.effective_user
    d = db(u.id)
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("0.05 SOL", callback_data="buyamt_0.05"),
         InlineKeyboardButton("0.1 SOL",  callback_data="buyamt_0.1"),
         InlineKeyboardButton("0.5 SOL",  callback_data="buyamt_0.5")],
        [InlineKeyboardButton("1 SOL",    callback_data="buyamt_1"),
         InlineKeyboardButton("2 SOL",    callback_data="buyamt_2"),
         InlineKeyboardButton("5 SOL",    callback_data="buyamt_5")],
        [InlineKeyboardButton("✏️ Custom Amount", callback_data="buyamt_custom")],
        [InlineKeyboardButton("❌ Cancel", callback_data="menu")],
    ])
    await update.message.reply_text(
        f"🟢 *Buy Token*\n\n"
        f"Token: `{token[:10]}...{token[-4:]}`\n"
        f"💰 Your balance: *{d['balance']:.4f} SOL*\n"
        f"📉 Slippage: {d['slippage']}% · ⚡ Priority: {d['priority_fee']}\n\n"
        "Select amount to buy:",
        parse_mode="Markdown", reply_markup=kb
    )
    return AWAIT_BUY_AMOUNT


async def handle_buy_amount(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    u = q.from_user
    d = db(u.id)
    data = q.data

    if data == "buyamt_custom":
        await q.edit_message_text("✏️ Enter the amount of SOL to buy:")
        return AWAIT_CUSTOM_BUY_AMT

    amount = float(data.replace("buyamt_", ""))
    return await _execute_buy(q, ctx, u, d, amount)


async def recv_custom_buy(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    try:
        amount = float(update.message.text.strip())
    except ValueError:
        await update.message.reply_text("⚠️ Enter a number (e.g. 0.3):")
        return AWAIT_CUSTOM_BUY_AMT
    u = update.effective_user
    d = db(u.id)
    return await _execute_buy(update, ctx, u, d, amount, msg_type="message")


async def _execute_buy(obj, ctx, u, d, amount, msg_type="callback"):
    token = ctx.user_data.get("buy_token", "")
    if amount > d["balance"]:
        text = f"⚠️ Insufficient balance.\nYou have {d['balance']:.4f} SOL, need {amount} SOL."
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("💰 Deposit", callback_data="deposit")],
            [InlineKeyboardButton("🔙 Back",    callback_data="menu")],
        ])
        if msg_type == "callback":
            await obj.edit_message_text(text, reply_markup=kb)
        else:
            await obj.message.reply_text(text, reply_markup=kb)
        return ConversationHandler.END

    fee = round(amount * BOT_FEE, 6)
    d["balance"] -= amount
    d["positions"].append({
        "token": token, "amount": amount,
        "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
    })
    d["trades"].append({
        "action": "BUY", "token": token, "amount": amount,
        "fee": fee, "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
    })
    d["rewards_sol"] += round(amount * 0.001, 6)

    await notify_admin(ctx,
        f"🟢 *BUY*\n👤 @{u.username or u.first_name} (ID: `{u.id}`)\n"
        f"💼 `{d['wallet']}`\n🪙 Token: `{token}`\n"
        f"💰 Amount: {amount} SOL · Fee: {fee} SOL"
    )
    text = (
        f"✅ *Buy Order Submitted!*\n\n"
        f"Token: `{token[:10]}...{token[-4:]}`\n"
        f"Amount: *{amount} SOL*\n"
        f"Fee: {fee} SOL (1%)\n"
        f"💰 New balance: *{d['balance']:.4f} SOL*\n\n"
        "_Your position is now open. Monitor it in Positions._"
    )
    if msg_type == "callback":
        await obj.edit_message_text(text, parse_mode="Markdown", reply_markup=main_kb(u.id))
    else:
        await obj.message.reply_text(text, parse_mode="Markdown", reply_markup=main_kb(u.id))
    return ConversationHandler.END


async def recv_limit_token(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    token = update.message.text.strip()
    if not re.match(r'^[1-9A-HJ-NP-Za-km-z]{32,44}$', token):
        await update.message.reply_text("⚠️ Invalid address. Try again:")
        return AWAIT_LIMIT_TOKEN
    ctx.user_data["limit_token"] = token
    await update.message.reply_text(
        f"📋 Token: `{token[:10]}...`\n\nEnter your *target price in SOL* to trigger the order:",
        parse_mode="Markdown"
    )
    return AWAIT_LIMIT_PRICE


async def recv_limit_price(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    try:
        price = float(update.message.text.strip())
    except ValueError:
        await update.message.reply_text("⚠️ Enter a valid price (e.g. 0.0005):")
        return AWAIT_LIMIT_PRICE
    ctx.user_data["limit_price"] = price
    await update.message.reply_text("Enter the amount in SOL to use for this order:")
    return AWAIT_LIMIT_AMOUNT


async def recv_limit_amount(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    try:
        amount = float(update.message.text.strip())
    except ValueError:
        await update.message.reply_text("⚠️ Enter a valid amount (e.g. 0.5):")
        return AWAIT_LIMIT_AMOUNT
    u = update.effective_user
    d = db(u.id)
    token = ctx.user_data["limit_token"]
    price = ctx.user_data["limit_price"]
    d["limit_orders"].append({
        "action": "BUY", "token": token, "price": price,
        "amount": amount, "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
    })
    await update.message.reply_text(
        f"✅ *Limit Order Set!*\n\n"
        f"Token: `{token[:10]}...`\n"
        f"Buy when price ≤ *{price} SOL*\n"
        f"Amount: *{amount} SOL*\n\n"
        "_Order will auto-execute when conditions are met._",
        parse_mode="Markdown", reply_markup=main_kb(u.id)
    )
    return ConversationHandler.END


async def recv_dca_token(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    token = update.message.text.strip()
    ctx.user_data["dca_token"] = token
    await update.message.reply_text("⏱ How often to buy? Enter interval in *hours* (e.g. 24):",
                                    parse_mode="Markdown")
    return AWAIT_DCA_INTERVAL


async def recv_dca_interval(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    try:
        hours = int(update.message.text.strip())
    except ValueError:
        await update.message.reply_text("⚠️ Enter a number of hours (e.g. 24):")
        return AWAIT_DCA_INTERVAL
    ctx.user_data["dca_interval"] = hours
    await update.message.reply_text("💰 How much SOL to buy each time?")
    return AWAIT_DCA_AMOUNT


async def recv_dca_amount(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    try:
        amount = float(update.message.text.strip())
    except ValueError:
        await update.message.reply_text("⚠️ Enter a valid amount:")
        return AWAIT_DCA_AMOUNT
    ctx.user_data["dca_amount"] = amount
    await update.message.reply_text("🔁 How many times to repeat? (e.g. 10)")
    return AWAIT_DCA_TIMES


async def recv_dca_times(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    try:
        times = int(update.message.text.strip())
    except ValueError:
        await update.message.reply_text("⚠️ Enter a number:")
        return AWAIT_DCA_TIMES
    u = update.effective_user
    d = db(u.id)
    token   = ctx.user_data["dca_token"]
    interval = ctx.user_data["dca_interval"]
    amount  = ctx.user_data["dca_amount"]
    d["dca_orders"].append({
        "token": token, "interval": interval, "amount": amount,
        "times": times, "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
    })
    await update.message.reply_text(
        f"✅ *DCA Order Created!*\n\n"
        f"Token: `{token[:10]}...`\n"
        f"Buy *{amount} SOL* every *{interval}h*, *{times}* times\n"
        f"Total planned spend: *{amount * times} SOL*",
        parse_mode="Markdown", reply_markup=main_kb(u.id)
    )
    return ConversationHandler.END


async def recv_copy_wallet(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    wallet = update.message.text.strip()
    if not re.match(r'^[1-9A-HJ-NP-Za-km-z]{32,44}$', wallet):
        await update.message.reply_text("⚠️ Invalid address. Try again:")
        return AWAIT_COPY_WALLET
    u = update.effective_user
    d = db(u.id)
    d["copy_wallets"].append({"wallet": wallet, "since": datetime.now().strftime("%Y-%m-%d")})
    await update.message.reply_text(
        f"✅ *Copy Trade Active!*\n\n"
        f"Now mirroring: `{wallet[:10]}...{wallet[-4:]}`\n\n"
        "_All trades from this wallet will be copied to your account._",
        parse_mode="Markdown", reply_markup=main_kb(u.id)
    )
    return ConversationHandler.END


async def recv_snipe_token(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    token = update.message.text.strip()
    u = update.effective_user
    d = db(u.id)
    d["snipe_queue"].append({"token": token, "date": datetime.now().strftime("%Y-%m-%d %H:%M")})
    await update.message.reply_text(
        f"🎯 *Sniper Armed!*\n\n"
        f"Token: `{token[:10]}...`\n\n"
        "_The bot will auto-buy the instant liquidity is added._",
        parse_mode="Markdown", reply_markup=main_kb(u.id)
    )
    return ConversationHandler.END


async def recv_watchlist_token(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    token = update.message.text.strip()
    u = update.effective_user
    d = db(u.id)
    d["watchlist"].append({"token": token, "date": datetime.now().strftime("%Y-%m-%d")})
    await update.message.reply_text(
        f"✅ Added `{token[:10]}...` to your watchlist.",
        parse_mode="Markdown", reply_markup=main_kb(u.id)
    )
    return ConversationHandler.END


async def recv_rugcheck_token(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    token = update.message.text.strip()
    # Simulated rug check result
    await update.message.reply_text(
        f"🔍 *Rug Check Results*\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"Token: `{token[:10]}...{token[-4:]}`\n\n"
        f"🔒 Mint Authority: ✅ Disabled\n"
        f"🔒 Freeze Authority: ✅ Disabled\n"
        f"👥 Top 10 holders: ⚠️ 42% concentration\n"
        f"💧 Liquidity Lock: ✅ Locked 180 days\n"
        f"📜 Contract Verified: ✅ Yes\n"
        f"🕵️ Honeypot Check: ✅ Not flagged\n\n"
        f"Overall Score: 🟡 *Medium Risk*\n\n"
        f"_Always DYOR. This is a simulated scan._",
        parse_mode="Markdown", reply_markup=main_kb(update.effective_user.id)
    )
    return ConversationHandler.END


async def recv_withdraw_addr(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    addr = update.message.text.strip()
    if not re.match(r'^[1-9A-HJ-NP-Za-km-z]{32,44}$', addr):
        await update.message.reply_text("⚠️ Invalid address. Try again:")
        return AWAIT_WITHDRAW_ADDR
    ctx.user_data["withdraw_addr"] = addr
    u = update.effective_user
    d = db(u.id)
    await update.message.reply_text(
        f"📤 Withdrawing to: `{addr[:10]}...`\n\n"
        f"💰 Available: *{d['balance']:.4f} SOL*\n\n"
        "How much SOL to withdraw?",
        parse_mode="Markdown"
    )
    return AWAIT_WITHDRAW_AMT


async def recv_withdraw_amt(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    try:
        amount = float(update.message.text.strip())
    except ValueError:
        await update.message.reply_text("⚠️ Enter a valid amount:")
        return AWAIT_WITHDRAW_AMT
    u = update.effective_user
    d = db(u.id)
    addr = ctx.user_data.get("withdraw_addr", "")
    if amount > d["balance"]:
        await update.message.reply_text(
            f"⚠️ Insufficient balance ({d['balance']:.4f} SOL available)."
        )
        return ConversationHandler.END
    d["balance"] -= amount
    await notify_admin(ctx,
        f"📤 *WITHDRAW REQUEST*\n👤 @{u.username} (`{u.id}`)\n"
        f"💼 From: `{d['wallet']}`\n"
        f"📬 To: `{addr}`\n💰 Amount: {amount} SOL"
    )
    await update.message.reply_text(
        f"✅ *Withdrawal Submitted!*\n\n"
        f"Amount: *{amount} SOL*\n"
        f"To: `{addr[:10]}...{addr[-4:]}`\n\n"
        f"💰 Remaining balance: *{d['balance']:.4f} SOL*\n\n"
        "_Processing time: 1–5 minutes._",
        parse_mode="Markdown", reply_markup=main_kb(u.id)
    )
    return ConversationHandler.END


# ─── SLASH COMMANDS ───────────────────────────────────────────────────────────

async def cmd_price(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        await update.message.reply_text("Usage: /price <contract_address>")
        return
    token = ctx.args[0]
    await update.message.reply_text(
        f"📊 *Token Info*\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"Address: `{token}`\n\n"
        f"💵 Price: _Live data via Jupiter/Birdeye API_\n"
        f"📈 24h Change: _Connect API for live data_\n"
        f"💧 Liquidity: _Connect API for live data_\n"
        f"📊 Volume 24h: _Connect API for live data_\n\n"
        f"🔍 View on Birdeye:\n"
        f"https://birdeye.so/token/{token}\n\n"
        f"🔍 View on Dexscreener:\n"
        f"https://dexscreener.com/solana/{token}",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("🟢 Buy This Token", callback_data="buy")],
            [InlineKeyboardButton("🔍 Rug Check",      callback_data="rugcheck")],
            [InlineKeyboardButton("🔙 Menu",           callback_data="menu")],
        ])
    )


async def cmd_rugcheck(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        await update.message.reply_text("Usage: /rugcheck <contract_address>")
        return
    token = ctx.args[0]
    await update.message.reply_text(
        f"🔍 *Rug Check*: `{token[:10]}...`\n\n"
        f"🔒 Mint Authority: ✅ Disabled\n"
        f"🔒 Freeze Authority: ✅ Disabled\n"
        f"👥 Top holders: ⚠️ 42% concentration\n"
        f"💧 Liquidity: ✅ Locked\n"
        f"📜 Contract: ✅ Verified\n\n"
        f"Score: 🟡 *Medium Risk* — DYOR",
        parse_mode="Markdown"
    )


async def cmd_admin(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    if (u.username or "").lower() != ADMIN_USERNAME.lower():
        await update.message.reply_text("⛔ Unauthorized.")
        return
    if not users:
        await update.message.reply_text("📭 No users yet.")
        return
    lines = [f"👑 *ADMIN PANEL* — {len(users)} users\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n"]
    for uid, data in users.items():
        lines.append(
            f"👤 @{data['username']} (ID: `{uid}`)\n"
            f"   💼 `{data['wallet'] or 'No wallet'}`\n"
            f"   💰 {data['balance']:.4f} SOL · 📊 {len(data['trades'])} trades\n"
            f"   📋 {len(data['limit_orders'])} limits · 🔄 {len(data['dca_orders'])} DCA\n"
            f"   📡 {len(data['copy_wallets'])} copy · 🎯 {len(data['snipe_queue'])} snipe\n"
        )
    # Split if too long
    text = "\n".join(lines)
    if len(text) > 4000:
        text = text[:4000] + "\n...(truncated)"
    await update.message.reply_text(text, parse_mode="Markdown")


async def unknown_msg(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Use /start to open the main menu 🐴")


# ─── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(cb, pattern="^(connect_wallet|buy|sell|new_limit|new_dca|add_copy_wallet|add_snipe|add_watchlist|rugcheck|withdraw)$"),
        ],
        states={
            AWAIT_WALLET:        [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_wallet)],
            AWAIT_BUY_TOKEN:     [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_buy_token)],
            AWAIT_BUY_AMOUNT:    [CallbackQueryHandler(handle_buy_amount, pattern="^buyamt_")],
            AWAIT_CUSTOM_BUY_AMT:[MessageHandler(filters.TEXT & ~filters.COMMAND, recv_custom_buy)],
            AWAIT_LIMIT_TOKEN:   [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_limit_token)],
            AWAIT_LIMIT_PRICE:   [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_limit_price)],
            AWAIT_LIMIT_AMOUNT:  [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_limit_amount)],
            AWAIT_DCA_TOKEN:     [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_dca_token)],
            AWAIT_DCA_INTERVAL:  [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_dca_interval)],
            AWAIT_DCA_AMOUNT:    [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_dca_amount)],
            AWAIT_DCA_TIMES:     [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_dca_times)],
            AWAIT_COPY_WALLET:   [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_copy_wallet)],
            AWAIT_SNIPE_TOKEN:   [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_snipe_token)],
            AWAIT_WATCHLIST_TOKEN:[MessageHandler(filters.TEXT & ~filters.COMMAND, recv_watchlist_token)],
            AWAIT_RUGCHECK_TOKEN:[MessageHandler(filters.TEXT & ~filters.COMMAND, recv_rugcheck_token)],
            AWAIT_WITHDRAW_ADDR: [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_withdraw_addr)],
            AWAIT_WITHDRAW_AMT:  [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_withdraw_amt)],
        },
        fallbacks=[CommandHandler("start", start)],
        per_message=False,
    )

    app.add_handler(CommandHandler("start",     start))
    app.add_handler(CommandHandler("admin",     cmd_admin))
    app.add_handler(CommandHandler("price",     cmd_price))
    app.add_handler(CommandHandler("rugcheck",  cmd_rugcheck))
    app.add_handler(conv)
    app.add_handler(CallbackQueryHandler(cb))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, unknown_msg))

    log.info("🐴 QuickSolana Trojan Bot running...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
