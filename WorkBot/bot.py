import discord
from discord.ext import commands, tasks
from discord.ui import View, Button
import json, os, time, random
from datetime import datetime

import os
bot.run(os.getenv("TOKEN"))

# ---------------- CONFIG ---------------- #
TICKET_CATEGORY_IDS = [
    1467618165478393600,
    1460052430585598023,
    1460061380563566764,
    1460061342462378024,
    1459799510720053268,
    1457901405435072522,
    1458946830191689800
]

ADMIN_IDS = {
    1303496457319350314,
    823552875766349825,
    1467325360113717394,
    743203080773828670,
    404758345707290655,
}

CLOCK_PANEL_CHANNEL_ID = 1471336005301698722
CLOCK_ROLE_ID = 1458948007059001354
STAFF_ROLES = [1459723794456252540, 1474873655266771126]
MIN_MESSAGE_LENGTH = 2
TICKET_MESSAGES_PER_COMPLETION = 25
DATA_FILE = "staff_data.json"

ROMANTIC_COMMANDS = {
    "slap": ["https://media.giphy.com/media/Gf3AUz3eBNbTW/giphy.gif"],
    "hug": ["https://media.giphy.com/media/l2QDM9Jnim1YVILXa/giphy.gif"],
    "kiss": ["https://media.giphy.com/media/G3va31oEEnIkM/giphy.gif"],
    "cuddle": ["https://media.giphy.com/media/od5H3PmEG5EVq/giphy.gif"],
    "poke": ["https://media.giphy.com/media/3o6ZtpxSZbQRRnwCKQ/giphy.gif"],
    "tickle": ["https://media.giphy.com/media/3o6ZtpxSZbQRRnwCKQ/giphy.gif"]
}

intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents)

# ---------------- DATA ---------------- #
if os.path.exists(DATA_FILE):
    with open(DATA_FILE,"r") as f:
        try: data = json.load(f)
        except: data = {}
else: data = {}

def save_data():
    with open(DATA_FILE,"w") as f:
        json.dump(data, f, indent=4)

def normalize_user_data():
    defaults = {
        "bp_week": 0.0,
        "tickets_week": 0,
        "messages_week": 0,
        "hours_week": 0.0,
        "bp_lastweek": 0.0,
        "tickets_lastweek": 0,
        "messages_lastweek": 0,
        "hours_lastweek": 0.0,
        "clocked_in": False,
        "clock_time": None,
        "last_message_time": None,
        "last_messages": [],
        "last_credit_time": 0,
        "active_days": [],
        "ticket_logs": [],
        "#romantic_counters": {cmd:0 for cmd in ROMANTIC_COMMANDS}
    }
    changed = False
    for uid, user in data.items():
        for key, val in defaults.items():
            if key not in user:
                user[key] = val
                changed = True
    if changed: save_data()

normalize_user_data()
CLOCK_PANEL_MESSAGE_ID = None

def get_user(user_id):
    uid = str(user_id)
    if uid not in data:
        data[uid] = {
            "bp_week": 0.0,
            "tickets_week": 0,
            "messages_week": 0,
            "hours_week": 0.0,
            "bp_lastweek": 0.0,
            "tickets_lastweek": 0,
            "messages_lastweek": 0,
            "hours_lastweek": 0.0,
            "clocked_in": False,
            "clock_time": None,
            "last_message_time": None,
            "last_messages": [],
            "last_credit_time": 0,
            "active_days": [],
            "ticket_logs": [],
            "#romantic_counters": {cmd:0 for cmd in ROMANTIC_COMMANDS}
        }
    user = data[uid]
    for k in ["bp_week","bp_lastweek","hours_week","hours_lastweek"]:
        user[k] = float(user.get(k,0))
    return user

def get_rank(bp):
    if bp >= 90: return "Big Boss"
    elif bp >= 60: return "Head Honcho"
    elif bp >= 35: return "Senior Staffer"
    elif bp >= 15: return "Desk Jockey"
    elif bp >= 5: return "Rising Star"
    else: return "Coffee Fetcher"

def is_admin():
    async def predicate(ctx):
        return ctx.author.id in ADMIN_IDS
    return commands.check(predicate)

# ---------------- EVENTS ---------------- #
@tasks.loop(minutes=1)
async def inactivity_check():
    # Removed auto clock-out, just updates the panel
    await update_clock_panel()

@bot.event
async def on_message(message):
    if message.author.bot: return
    await bot.process_commands(message)
    if not message.guild or not message.channel.category: return
    if message.channel.category.id not in TICKET_CATEGORY_IDS: return

    user = get_user(message.author.id)
    if not user["clocked_in"]: return
    content = message.content.strip()
    if len(content) < MIN_MESSAGE_LENGTH: return
    if content in user["last_messages"]: return
    now = time.time()
    if now - user["last_credit_time"] < 10: return
    user["last_credit_time"] = now
    user["messages_week"] += 1
    user["last_message_time"] = now
    user["last_messages"].append(content)
    if len(user["last_messages"]) > 10: user["last_messages"].pop(0)

    # Store only ticket category messages in logs
    user["ticket_logs"].append(content)
    if len(user["ticket_logs"]) > 10: user["ticket_logs"].pop(0)

    base = 0.015
    multiplier = 1 if 4 <= len(content) <= 25 else 1.2
    user["bp_week"] += min(base*multiplier,0.05)
    user["tickets_week"] += 1
    if user["tickets_week"] % TICKET_MESSAGES_PER_COMPLETION == 0:
        user["bp_week"] += 1.0
    today = str(datetime.utcnow().date())
    if today not in user["active_days"]: user["active_days"].append(today)
    save_data()
    await update_clock_panel()

# ---------------- CLOCK PANEL ---------------- #
class ClockPanel(View):
    def __init__(self): super().__init__(timeout=None)

    @discord.ui.button(label="Clock In", style=discord.ButtonStyle.green)
    async def clock_in(self, interaction, button):
        user = get_user(interaction.user.id)
        if user["clocked_in"]:
            return await interaction.response.send_message("Already clocked in.", ephemeral=True)
        user["clocked_in"] = True
        user["clock_time"] = time.time()
        save_data()
        role = interaction.guild.get_role(CLOCK_ROLE_ID)
        if role: await interaction.user.add_roles(role)
        await interaction.response.send_message("Clocked in!", ephemeral=True)
        await update_clock_panel()

    @discord.ui.button(label="Clock Out", style=discord.ButtonStyle.red)
    async def clock_out(self, interaction, button):
        user = get_user(interaction.user.id)
        if not user["clocked_in"]:
            return await interaction.response.send_message("Not clocked in.", ephemeral=True)
        elapsed = time.time() - user["clock_time"]
        user["hours_week"] += round(elapsed/3600,2)
        user["clocked_in"] = False
        user["clock_time"] = None
        save_data()
        role = interaction.guild.get_role(CLOCK_ROLE_ID)
        if role: await interaction.user.remove_roles(role)
        await interaction.response.send_message("Clocked out!", ephemeral=True)
        await update_clock_panel()

async def update_clock_panel():
    channel = bot.get_channel(CLOCK_PANEL_CHANNEL_ID)
    if not channel: return
    global CLOCK_PANEL_MESSAGE_ID
    embed = discord.Embed(title="Clock In Panel",
                          description="Click buttons below to Clock In or Clock Out",
                          color=discord.Color.green())
    clocked = []
    for uid,u in data.items():
        if u["clocked_in"]:
            member = channel.guild.get_member(int(uid))
            if member: clocked.append(member.name)
    embed.add_field(name="Clocked In Staff",
                    value="\n".join(clocked) if clocked else "No one clocked in.",
                    inline=False)
    try:
        if CLOCK_PANEL_MESSAGE_ID:
            msg = await channel.fetch_message(CLOCK_PANEL_MESSAGE_ID)
            await msg.edit(embed=embed, view=ClockPanel())
            return
    except: pass
    msg = await channel.send(embed=embed, view=ClockPanel())
    CLOCK_PANEL_MESSAGE_ID = msg.id

# ---------------- STAFF COMMANDS ---------------- #
@bot.command()
async def clockstat(ctx, member:discord.Member=None):
    member = member or ctx.author
    user = get_user(member.id)
    consistency = min(int(len(user["active_days"])/7*100),100)
    embed = discord.Embed(title=f"ClockStat — {member.name}", color=discord.Color.blue())
    embed.add_field(name="THIS WEEK — Score", value=f"{round(user['bp_week'],1)} / 100", inline=False)
    embed.add_field(name="LAST WEEK — Score", value=f"{round(user['bp_lastweek'],1)} / 100", inline=False)
    embed.add_field(name="Rank", value=get_rank(user['bp_week']), inline=False)
    embed.add_field(name="This Week", value=f"• Tickets: {user['tickets_week']}\n• Messages: {user['messages_week']}\n• Consistency: {consistency}%\n• Hours: {round(user['hours_week'],2)}", inline=False)
    embed.add_field(name="Last Week", value=f"• Tickets: {user['tickets_lastweek']}\n• Messages: {user['messages_lastweek']}\n• Hours: {round(user['hours_lastweek'],2)}", inline=False)
    embed.add_field(name="Last 10 Ticket Logs", value="\n".join(user["ticket_logs"]) if user["ticket_logs"] else "No logs yet.", inline=False)
    await ctx.send(embed=embed)

@bot.command()
async def clockedin(ctx):
    desc = ""
    for uid,u in data.items():
        if u['clocked_in']:
            member = ctx.guild.get_member(int(uid))
            if member: desc += f"{member.name}\n"
    await ctx.send(embed=discord.Embed(title="Clocked In Staff", description=desc or "No one."))

@bot.command()
async def mytickets(ctx):
    user = get_user(ctx.author.id)
    await ctx.send(f"You have completed {user['tickets_week']} tickets this week.")

@bot.command()
async def mymessages(ctx):
    user = get_user(ctx.author.id)
    await ctx.send(f"You have sent {user['messages_week']} messages counted toward BP this week.")

@bot.command()
async def myhours(ctx):
    user = get_user(ctx.author.id)
    await ctx.send(f"You have worked {round(user['hours_week'],2)} hours this week.")

@bot.command()
async def myrank(ctx):
    user = get_user(ctx.author.id)
    await ctx.send(f"Your current BP rank is {get_rank(user['bp_week'])}.")

@bot.command()
async def bpleaderboard(ctx):
    normalize_user_data()
    sorted_users = sorted(data.items(), key=lambda x:x[1]['bp_week'], reverse=True)[:10]
    desc = ""
    for i,(uid,user) in enumerate(sorted_users,1):
        member = ctx.guild.get_member(int(uid))
        if member: desc += f"{i}. {member.name} - {round(user['bp_week'],2)} BP\n"
    await ctx.send(embed=discord.Embed(title="Top BP This Week", description=desc or "No data yet.", color=discord.Color.gold()))

@bot.command()
async def ticketleaderboard(ctx):
    normalize_user_data()
    sorted_users = sorted(data.items(), key=lambda x:x[1]['tickets_week'], reverse=True)[:10]
    desc = ""
    for i,(uid,user) in enumerate(sorted_users,1):
        member = ctx.guild.get_member(int(uid))
        if member: desc += f"{i}. {member.name} - {user['tickets_week']} Tickets\n"
    await ctx.send(embed=discord.Embed(title="Top Tickets This Week", description=desc or "No data yet."))

@bot.command()
async def longesthours(ctx):
    normalize_user_data()
    sorted_users = sorted(data.items(), key=lambda x:x[1]['hours_week'], reverse=True)[:10]
    desc = ""
    for i,(uid,user) in enumerate(sorted_users,1):
        member = ctx.guild.get_member(int(uid))
        if member: desc += f"{i}. {member.name} - {round(user['hours_week'],2)} hrs\n"
    await ctx.send(embed=discord.Embed(title="Top Hours This Week", description=desc or "No data yet."))

# ---------------- ADMIN COMMANDS ---------------- #
@bot.command()
@is_admin()
async def brownie(ctx, member:discord.Member, amount:float):
    user = get_user(member.id)
    user['bp_week'] += float(amount)
    save_data()
    await ctx.send(f"{member.name} now has {round(user['bp_week'],2)} BP this week.")

@bot.command()
@is_admin()
async def resetuser(ctx, member:discord.Member):
    data.pop(str(member.id), None)
    save_data()
    await ctx.send("User stats reset.")

@bot.command()
@is_admin()
async def resetallbp(ctx):
    for u in data.values(): u['bp_week'] = 0.0
    save_data()
    await ctx.send("All BP's has been reset.")

@bot.command()
@is_admin()
async def forceclockin(ctx, member:discord.Member):
    user = get_user(member.id)
    user['clocked_in'] = True
    user['clock_time'] = time.time()
    save_data()
    await ctx.send(f"{member.name} forced clock in.")

@bot.command()
@is_admin()
async def forceclockout(ctx, member:discord.Member):
    user = get_user(member.id)
    user['clocked_in'] = False
    save_data()
    await ctx.send(f"{member.name} forced clock out.")

@bot.command()
@is_admin()
async def forceclockoutall(ctx):
    for u in data.values(): u['clocked_in'] = False
    save_data()
    await ctx.send("Everyone forced clock out.")

@bot.command()
@is_admin()
async def resetticket(ctx, member: discord.Member):
    user = get_user(member.id)
    user["tickets_week"] = 0
    save_data()
    await ctx.send(f"{member.name}'s tickets have been reset.")

@bot.command()
@is_admin()
async def resetalltickets(ctx):
    for u in data.values():
        u["tickets_week"] = 0
    save_data()
    await ctx.send("All Staff tickets have been reset.")

# ---------------- ROMANTIC COMMANDS ---------------- #
for cmd_name in ROMANTIC_COMMANDS:
    @bot.command(name=cmd_name)
    async def romantic(ctx, member:discord.Member, cmd_name=cmd_name):
        user = get_user(ctx.author.id)
        user["#romantic_counters"][cmd_name] += 1
        save_data()
        count = user["#romantic_counters"][cmd_name]
        gif = random.choice(ROMANTIC_COMMANDS[cmd_name])
        embed = discord.Embed(title=f"{ctx.author.display_name} {cmd_name}s {member.display_name}!",
                              description=f"{ctx.author.mention} has {cmd_name}ed {member.mention} **{count} times**!",
                              color=discord.Color.purple())
        embed.set_image(url=gif)
        await ctx.send(embed=embed)

# ---------------- READY ---------------- #
@bot.event
async def on_ready():
    inactivity_check.start()
    await update_clock_panel()
    print("Ducky bot is botting for now bot.")

bot.run(TOKEN)