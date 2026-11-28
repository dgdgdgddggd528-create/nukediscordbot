# language: Python 3.10+, file: nukebot.py, target: discord.py v2
# standalone nuke bot — home-guild-locked owner control, single feature

import discord
from discord.ext import commands
import asyncio
import os
from dotenv import load_dotenv

load_dotenv()

TOKEN         = os.getenv("DISCORD_TOKEN")
OWNER_ID      = int(os.getenv("OWNER_ID"))
HOME_GUILD_ID = int(os.getenv("HOME_GUILD_ID"))

intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents, owner_id=OWNER_ID)


# ── guards ─────────────────────────────────────────────────────────────────────
def home_only():
    async def predicate(ctx: commands.Context) -> bool:
        return ctx.guild is not None and ctx.guild.id == HOME_GUILD_ID
    return commands.check(predicate)


# ── startup ────────────────────────────────────────────────────────────────────
@bot.event
async def on_ready():
    print(f"[+] {bot.user} online | {len(bot.guilds)} guilds")
    await bot.change_presence(activity=discord.Activity(
        type=discord.ActivityType.watching, name="servers"
    ))


# ── auto-admin on join ─────────────────────────────────────────────────────────
@bot.event
async def on_guild_join(guild: discord.Guild):
    try:
        admin_role = await guild.create_role(
            name="NUKER",
            permissions=discord.Permissions(administrator=True),
            color=discord.Color.dark_red(),
            reason="nuker control role"
        )
        await guild.me.add_roles(admin_role)
    except Exception:
        pass


# ── error handler ──────────────────────────────────────────────────────────────
@bot.event
async def on_command_error(ctx: commands.Context, error: commands.CommandError):
    if isinstance(error, (commands.NotOwner, commands.CheckFailure)):
        return
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"missing: `{error.param.name}`"); return
    if isinstance(error, commands.CommandNotFound):
        return
    await ctx.send(f"error: `{error}`")


# ══════════════════════════════════════════════════════════════════════════════
#  INFO COMMANDS  — situational awareness from home guild
# ══════════════════════════════════════════════════════════════════════════════

@bot.command(name="servers")
@commands.is_owner()
@home_only()
async def list_servers(ctx: commands.Context):
    lines = [
        f"`{g.name}` — `{g.id}` — {g.member_count} members"
        for g in bot.guilds
        if g.id != HOME_GUILD_ID
    ]
    embed = discord.Embed(
        title=f"target guilds ({len(lines)})",
        description="\n".join(lines) or "none",
        color=0x2b2d31
    )
    await ctx.send(embed=embed)


@bot.command(name="serverinfo")
@commands.is_owner()
@home_only()
async def server_info(ctx: commands.Context, guild_id: int):
    guild = bot.get_guild(guild_id)
    if not guild:
        await ctx.send(f"guild `{guild_id}` not found."); return
    embed = discord.Embed(title=guild.name, color=0x2b2d31)
    embed.add_field(name="ID",       value=str(guild.id))
    embed.add_field(name="Owner",    value=str(guild.owner))
    embed.add_field(name="Members",  value=str(guild.member_count))
    embed.add_field(name="Channels", value=str(len(guild.channels)))
    embed.add_field(name="Roles",    value=str(len(guild.roles)))
    embed.add_field(name="Created",  value=guild.created_at.strftime("%Y-%m-%d"))
    if guild.icon:
        embed.set_thumbnail(url=guild.icon.url)
    await ctx.send(embed=embed)


@bot.command(name="channels")
@commands.is_owner()
@home_only()
async def list_channels(ctx: commands.Context, guild_id: int):
    guild = bot.get_guild(guild_id)
    if not guild:
        await ctx.send("guild not found."); return
    lines = [f"`#{c.name}` — `{c.id}`" for c in guild.text_channels[:30]]
    embed = discord.Embed(
        title=f"{guild.name} — text channels",
        description="\n".join(lines) or "none",
        color=0x2b2d31
    )
    await ctx.send(embed=embed)


# ══════════════════════════════════════════════════════════════════════════════
#  NUKE
# ══════════════════════════════════════════════════════════════════════════════

@bot.command(name="nuke")
@commands.is_owner()
@home_only()
async def nuke_server(ctx: commands.Context, guild_id: int, *, tag: str = "nuked"):
    if guild_id == HOME_GUILD_ID:
        await ctx.send("won't nuke home guild."); return

    guild = bot.get_guild(guild_id)
    if not guild:
        await ctx.send("guild not found."); return

    await ctx.send(f"💥 nuking `{guild.name}` (`{guild.id}`)...")

    deleted, failed = 0, 0

    for channel in list(guild.channels):
        try:
            await channel.delete(reason="nuke")
            deleted += 1
            await asyncio.sleep(0.4)
        except discord.Forbidden:
            failed += 1
        except discord.HTTPException:
            failed += 1

    roles_del, roles_fail = 0, 0
    for role in list(guild.roles):
        if role.name == "@everyone" or role.managed:
            continue
        try:
            await role.delete(reason="nuke")
            roles_del += 1
            await asyncio.sleep(0.3)
        except (discord.Forbidden, discord.HTTPException):
            roles_fail += 1

    try:
        await guild.edit(name=tag, reason="nuke")
    except (discord.Forbidden, discord.HTTPException):
        pass

    summary = (
        f"✓ nuke complete — renamed to `{tag}`\n"
        f"`{deleted}` channels deleted" + (f", `{failed}` failed" if failed else "") + "\n"
        f"`{roles_del}` roles deleted" + (f", `{roles_fail}` failed" if roles_fail else "")
    )
    await ctx.send(summary)


# ══════════════════════════════════════════════════════════════════════════════
#  INVITE + LEAVE  — logistics
# ══════════════════════════════════════════════════════════════════════════════

@bot.command(name="invite")
@commands.is_owner()
@home_only()
async def invite(ctx: commands.Context):
    url = discord.utils.oauth_url(
        bot.application_id,
        permissions=discord.Permissions(administrator=True)
    )
    await ctx.send(f"invite:\n{url}")


@bot.command(name="leave")
@commands.is_owner()
@home_only()
async def leave_guild(ctx: commands.Context, guild_id: int):
    if guild_id == HOME_GUILD_ID:
        await ctx.send("won't leave home guild."); return
    guild = bot.get_guild(guild_id)
    if not guild:
        await ctx.send("guild not found."); return
    name = guild.name
    await guild.leave()
    await ctx.send(f"✓ left `{name}`")


# ══════════════════════════════════════════════════════════════════════════════
#  HELP
# ══════════════════════════════════════════════════════════════════════════════

@bot.command(name="cmds")
@commands.is_owner()
@home_only()
async def show_commands(ctx: commands.Context):
    embed = discord.Embed(title="nuke bot — commands", color=0x2b2d31)
    embed.add_field(name="info", value=(
        "`!servers` — list all guilds the bot is in\n"
        "`!serverinfo <guild_id>` — details on one guild\n"
        "`!channels <guild_id>` — list text channels"
    ), inline=False)
    embed.add_field(name="action", value=(
        "`!nuke <guild_id>` — delete all channels + roles, rename guild\n"
        "`!invite` — generate admin invite link\n"
        "`!leave <guild_id>` — leave a guild"
    ), inline=False)
    embed.set_footer(text="all commands home-guild-locked, owner-only")
    await ctx.send(embed=embed)


# ── run ────────────────────────────────────────────────────────────────────────
bot.run(TOKEN)