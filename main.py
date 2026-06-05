import discord
from discord.ext import commands

import os
TOKEN = os.getenv("TMTUxMjM5NDkzOTg2NDk3MzM1Mg.GNt-lq.pxzU5IXraE7wmARJwbtSTa9QVQP3RKqf7EOBbM")

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

# =========================
# 데이터
# =========================
matches = {}
user_info = {}
match_messages = {}

available_ids = set()
next_id = 1


# =========================
# 티어 점수 변환
# =========================
def tier_value(tier):

    t = tier.replace(" ", "")

    if t.startswith("챌린저"):
        return 100000
    if t.startswith("그랜드마스터"):
        return 90000

    if t.startswith("마스터"):
        try:
            return 80000 + int(''.join(filter(str.isdigit, t)))
        except:
            return 80000

    if t.startswith("다이아몬드"):
        try:
            return 70000 + int(''.join(filter(str.isdigit, t)))
        except:
            return 70000

    if t.startswith("에메랄드"):
        return 60000
    if t.startswith("플래티넘"):
        return 50000
    if t.startswith("골드"):
        return 40000
    if t.startswith("실버"):
        return 30000
    if t.startswith("브론즈"):
        return 20000

    return 0


def tier_sort(users):
    return sorted(
        users,
        key=lambda uid: tier_value(user_info.get(uid, {}).get("tier", "브론즈")),
        reverse=True
    )


# =========================
# 시작
# =========================
@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"{bot.user} 로그인 완료!")


# =========================
# /등록 (실시간 반영)
# =========================
@bot.tree.command(name="등록")
async def 등록(interaction: discord.Interaction, 티어: str, 주라인: str, 부라인: str):

    uid = interaction.user.id

    user_info[uid] = {
        "name": interaction.user.display_name,
        "tier": 티어,
        "main_role": 주라인,
        "sub_role": 부라인
    }

    await interaction.response.send_message(
        f"등록 완료: {티어} / {주라인} / {부라인}",
        ephemeral=True
    )

    # 🔥 실시간 업데이트
    for mid in list(matches.keys()):
        await update_embed(mid)


# =========================
# 로그
# =========================
async def log(channel, msg):
    await channel.send(f"📢 {msg}")


# =========================
# UI
# =========================
class MatchView(discord.ui.View):
    def __init__(self, match_id):
        super().__init__(timeout=None)
        self.match_id = match_id

    def data(self):
        return matches[self.match_id]

    # 참가
    @discord.ui.button(label="참가", style=discord.ButtonStyle.green)
    async def join(self, interaction: discord.Interaction, button: discord.ui.Button):

        data = self.data()
        uid = interaction.user.id

        if uid not in user_info:
            user_info[uid] = {
                "name": interaction.user.display_name,
                "tier": "미등록",
                "main_role": "미등록",
                "sub_role": "미등록"
            }

        if data["started"]:
            return await interaction.response.send_message("이미 시작됨", ephemeral=True)

        if uid in data["participants"] or uid in data["waitlist"]:
            return await interaction.response.send_message("이미 참가됨", ephemeral=True)

        if len(data["participants"]) < 10:
            data["participants"].append(uid)
        else:
            data["waitlist"].append(uid)

        await interaction.response.send_message("참가 완료", ephemeral=True)
        await update_embed(self.match_id)

    # 불참
    @discord.ui.button(label="불참", style=discord.ButtonStyle.red)
    async def leave(self, interaction: discord.Interaction, button: discord.ui.Button):

        data = self.data()
        uid = interaction.user.id

        if uid in data["participants"]:
            data["participants"].remove(uid)

            if data["waitlist"]:
                data["participants"].append(data["waitlist"].pop(0))

        elif uid in data["waitlist"]:
            data["waitlist"].remove(uid)

        await interaction.response.send_message("불참 완료", ephemeral=True)
        await update_embed(self.match_id)

    # 시작
    @discord.ui.button(label="시작", style=discord.ButtonStyle.green)
    async def start(self, interaction: discord.Interaction, button: discord.ui.Button):

        data = self.data()

        if data["started"]:
            return await interaction.response.send_message("이미 시작됨", ephemeral=True)

        if len(data["participants"]) < 10:
            return await interaction.response.send_message("❌ 10명 필요", ephemeral=True)

        data["started"] = True

        await interaction.response.send_message("🎮 내전 시작!")

        await log(interaction.channel,
            f"{interaction.user.display_name}님이 시작했습니다 (#{self.match_id})"
        )

    # 종료
    @discord.ui.button(label="종료", style=discord.ButtonStyle.red)
    async def end(self, interaction: discord.Interaction, button: discord.ui.Button):

        del matches[self.match_id]
        available_ids.add(self.match_id)

        await interaction.response.send_message("🛑 종료됨")

        await log(interaction.channel,
            f"{interaction.user.display_name}님이 종료했습니다 (#{self.match_id})"
        )

        msg = match_messages.get(self.match_id)
        if msg:
            await msg.edit(view=None)


# =========================
# 실시간 UI
# =========================
async def update_embed(match_id):

    if match_id not in matches:
        return

    data = matches[match_id]
    msg = match_messages.get(match_id)

    if not msg:
        return

    def fmt(lst):
        out = ""
        for i, uid in enumerate(tier_sort(lst)):
            u = user_info.get(uid, {
                "name":"미등록",
                "tier":"미등록",
                "main_role":"미등록",
                "sub_role":"미등록"
            })
            out += f"{i+1}. {u['name']} / {u['tier']} / {u['main_role']} {u['sub_role']}\n"
        return out or "없음"

    embed = discord.Embed(
        title=f"🎮 내전 #{match_id}",
        color=0x00ff00
    )

    embed.add_field(name="🔥 참가자 (티어순)", value=fmt(data["participants"]), inline=False)
    embed.add_field(name="⌛ 대기열 (티어순)", value=fmt(data["waitlist"]), inline=False)

    await msg.edit(embed=embed, view=MatchView(match_id))


# =========================
# /내전모집 (번호 재사용)
# =========================
@bot.tree.command(name="내전모집")
async def 내전모집(interaction: discord.Interaction):

    global next_id

    if available_ids:
        match_id = min(available_ids)
        available_ids.remove(match_id)
    else:
        match_id = next_id
        next_id += 1

    matches[match_id] = {
        "participants": [],
        "waitlist": [],
        "started": False
    }

    embed = discord.Embed(
        title=f"🎮 내전 #{match_id}",
        description="버튼으로 참가 / 시작 / 종료",
        color=0x00ff00
    )

    msg = await interaction.channel.send(embed=embed, view=MatchView(match_id))

    match_messages[match_id] = msg

    await interaction.response.send_message("생성 완료", ephemeral=True)


bot.run(TOKEN)