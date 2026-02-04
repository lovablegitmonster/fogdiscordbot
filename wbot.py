import requests
from bs4 import BeautifulSoup
import discord
from discord import app_commands
import asyncio
from datetime import datetime, time as dtime
import pytz
import os
# ================= CONFIG =================
from keep_alive import keep_alive
from dotenv import load_dotenv
load_dotenv()

TOKEN = os.environ["TOKEN"]
APPLICATION_ID = int(os.environ["APPLICATION_ID"])
GUILD_ID = int(os.environ["GUILD_ID"])
CHANNEL_ID = int(os.environ["CHANNEL_ID"])
keep_alive()

PAGE_URL = "https://abc30.com/post/foggy-day-school-schedules-fog-tracker-abc30-showing-central-california-conditions-todays/381675/"

TIMEZONE = pytz.timezone("America/Los_Angeles")
POST_INTERVAL = 600  # 10 minutes

# =========================================

# ---------- Discord setup ----------
intents = discord.Intents.default()
intents.guilds = True

client = discord.Client(
    intents=intents,
    application_id=APPLICATION_ID
)

tree = app_commands.CommandTree(client)

# ---------- Scrape fog map ----------
def get_fog_image_url():
    r = requests.get(PAGE_URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
    soup = BeautifulSoup(r.text, "html.parser")

    for img in soup.find_all("img"):
        src = img.get("src", "")
        if "/weather/" in src and ("fog" in src or "foggy" in src):
            return src

    raise Exception("Fog map image not found")

# ---------- Download image ----------
def download_image(url):
    r = requests.get(url, stream=True, timeout=10)
    filename = "fog_latest.jpg"

    with open(filename, "wb") as f:
        for chunk in r.iter_content(1024):
            f.write(chunk)

    return filename

# ---------- Time window ----------
def is_within_window():
    now = datetime.now(TIMEZONE).time()
    return dtime(6, 0) <= now <= dtime(9, 0)

# ---------- Background loop ----------
async def fog_loop():
    await client.wait_until_ready()
    channel = client.get_channel(CHANNEL_ID)

    if channel is None:
        print("❌ Channel not found")
        return

    while not client.is_closed():
        try:
            if is_within_window():
                img_url = get_fog_image_url()
                image_path = download_image(img_url)

                await channel.send(
                    content="🌫 **Fog Tracker Update (Auto)**",
                    file=discord.File(image_path)
                )
        except Exception as e:
            print("Auto loop error:", e)

        await asyncio.sleep(POST_INTERVAL)

# ---------- Slash command ----------
@tree.command(
    name="fog",
    description="Get the latest fog tracker map",
    guild=discord.Object(id=GUILD_ID)
)
async def fog_command(interaction: discord.Interaction):
    await interaction.response.defer()

    try:
        img_url = get_fog_image_url()
        image_path = download_image(img_url)

        await interaction.followup.send(
            content="🌫 **Fog Tracker (Manual Request)**",
            file=discord.File(image_path)
        )
    except Exception as e:
        await interaction.followup.send(f"❌ Error: `{e}`")

# ---------- Ready ----------
@client.event
async def on_ready():
    print(f"✅ Logged in as {client.user}")
    await tree.sync(guild=discord.Object(id=GUILD_ID))
    client.loop.create_task(fog_loop())

# ---------- Run ----------
client.run(TOKEN)
