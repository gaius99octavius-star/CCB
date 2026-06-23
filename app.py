import discord
import sqlite3
from discord.ext import commands
import logging
import os 
import random
import asyncio
from dotenv import load_dotenv
import time
import math
import psycopg2
from datetime import datetime
from discord.ext import commands, tasks  # <-- Add ', tasks' here

load_dotenv(dotenv_path=".env")

TOKEN = os.getenv('DISCORD_TOKEN')
DATABASE_URL = os.getenv('DATABASE_URL')

print(f"Token loaded successfully: {TOKEN is not None}")

conn = psycopg2.connect(DATABASE_URL)
cursor = conn.cursor()

handler = logging.FileHandler(filename='discord.log', encoding='utf-8', mode='w')
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

cursor.execute('''
create table if not exists users(
user_id bigint primary key,
wallet integer default 100,
bank integer default 0
);
''')
conn.commit()

cursor.execute('''
CREATE TABLE IF NOT EXISTS loans (
    loan_id SERIAL PRIMARY KEY,
    lender_id bigint,
    target_id bigint, 
    amount INTEGER,
    interest INTEGER,
    time_loan bigint,
    amount_paid integer default 0      
);
''')
conn.commit()

cursor.execute('''
CREATE TABLE IF NOT EXISTS business (
    b_id serial primary key,
    b_owner bigint,
    b_name varchar(50),
    b_acc integer
);
''')
conn.commit()

cursor.execute('''
create table if not exists state (
    state_treasury integer default 4000000
);
''')
conn.commit()

bot = commands.Bot(command_prefix="!!", intents = intents)
active_dice_game = {}

@tasks.loop(minutes=4)
async def keep_database_awake():
    global conn, cursor  # <-- Move this to the very top of the function!
    try:
        # Run a completely useless query just to reset Neon's 5-minute timer
        cursor.execute("SELECT 1;")
        conn.commit()
        print("💓 Database heartbeat sent successfully.")
    except Exception as e:
        print(f"⚠️ Heartbeat failed: {e}")
        # If the connection dropped for some reason, attempt a quick reconnect
        try:
            conn = psycopg2.connect(DATABASE_URL)
            cursor = conn.cursor()
            print("🔄 Reconnected to database successfully.")
        except Exception as reconnect_error:
            print(f"❌ Reconnection failed: {reconnect_error}")

@bot.event
async def on_ready():
    print(f'We have logged in as {bot.user}')
    if not keep_database_awake.is_running():
        keep_database_awake.start()
        print('database reactivated')

@bot.event
async def on_message(message):
    if message.author == bot.user:
        return

    if "hello" in message.content.lower().strip():
        await message.channel.send('Hello!')
    
    if "clanker" in message.content.lower():
        await message.channel.send("Oi stop calling me that or else I'll eat your left shoe clean off, no crumbs left >:3 ")
    
    if "clanka" in message.content.lower():
        await message.channel.send("hey at least it wasnt with the hard r right, but lock your doors buddy, you aint safe now")
    
    if "dont" in message.content.lower() and "know" in message.content.lower():
        if random.random() < 0.5:
            await message.channel.send("Oh no, there is no deep state working against the republic at all, shhh")
    
    if "dementia" in message.content.lower() or "forgot" in message.content.lower():
        await message.channel.send("Ah no, I dont have dementia. Im just getting old, and you tend to forget things when you get old.")

    await bot.process_commands(message)

@bot.command()
async def hello(ctx):
    await ctx.send(f"hello {ctx.author.mention} !")

@bot.command(aliases=['bal', 'balance'])
async def check_balance(ctx):
    user_id = ctx.author.id

    cursor.execute('SELECT wallet, bank FROM users WHERE user_id = %s', (user_id,))
    result = cursor.fetchone()

    if result is None:
        cursor.execute('INSERT INTO users (user_id, wallet, bank) VALUES (%s, %s, %s)', (user_id, 100, 0))
        conn.commit()
        wallet = 100
        bank = 0
    else:
        wallet = result[0]
        bank = result[1]

    embed = discord.Embed(title=f"💰 {ctx.author.name}'s Balance", color=0x00ff00)
    embed.add_field(name="👛 Wallet", value=f"${wallet:,}", inline=True)
    embed.add_field(name="🏦 Bank", value=f"${bank:,}", inline=True)
    embed.add_field(name="📊 Total Wealth", value=f"${(wallet + bank):,}", inline=False)
    
    await ctx.send(embed=embed)

@bot.command()
@commands.cooldown(1, 86400, commands.BucketType.user)
async def work(ctx):
    user_id = ctx.author.id

    roles_list = {
        1510945307784122469: 180, # mps
        1510944110721368094: 300  # president
    }

    work_money = 10
    role_name = "Citizen" # Set a default name in case they don't have the roles

    for role in ctx.author.roles:
        # 1. Check role.id instead of the role object
        if role.id in roles_list:
            work_money = roles_list[role.id]
            # 2. Grab the actual string name directly from the Discord role object
            role_name = role.name 

    # Database updates
    cursor.execute('select wallet from users where user_id = %s', (user_id,))
    result = cursor.fetchone()

    if result is None:
        cursor.execute('insert into users (user_id, wallet) values (%s, %s)', (user_id, work_money))
    else:
        cursor.execute('update users set wallet = wallet + %s where user_id = %s', (work_money, user_id))
    
    # Taxing the state treasury
    cursor.execute('update state set state_treasury = state_treasury - %s', (work_money,))
    conn.commit() # Grouping commits together is cleaner!
    
    # Send Embed
    embed = discord.Embed(color=0xff0000)
    embed.set_author(
        name=ctx.author.name, 
        icon_url=ctx.author.display_avatar.url
    )
    embed.add_field(name="work", value=f"you received your **{role_name}** salary of **${work_money}**", inline=True)

    await ctx.send(embed=embed)

@work.error
async def work_error(ctx, error):
    if isinstance(error, commands.CommandOnCooldown):
        seconds_left = round(error.retry_after)
        
        await ctx.send(f"⏳ {ctx.author.mention}, you are on cooldown! You can work again in **{seconds_left} seconds**.")
    else:
        raise error

@bot.command()
async def dep(ctx, amount: str = None):
    user_id = ctx.author.id

    cursor.execute('select wallet, bank from users where user_id = %s', (user_id,))
    result = cursor.fetchone()

    if result is None:
        cursor.execute('insert into users (user_id,wallet,bank) values(%s,%s,%s)', (user_id, 100, 0))
        conn.commit()
        wallet = 100
        bank = 0
    else:
        wallet = result[0]
        bank = result[1]
    
    if amount is None:
        await ctx.send(f"{ctx.author.mention} you have not specified the amount")
        await ctx.send("to deposit amount '!!dep amt'")
        await ctx.send("to deposit all: '!!dep all'")
    
    amount_str = amount.lower().strip()
    if amount_str == "all":
        amount_to_dep = wallet
    else:
        try:
            amount_to_dep = int(amount_str)
        except ValueError:
            await ctx.send (f"{ctx.author.mention} you can only put whole numbers or 'all' for amount to deposit")
            return
    
    if amount_to_dep <= 0:
        await ctx.send(f"{ctx.author.mention} you cant deposit a negative amount or nothing")
        return
    if wallet <= 0:
        await ctx.send(f"{ctx.author.mention} you're broke, and have nothing to deposit to the bank")
        return
    if amount_to_dep > wallet:
        await ctx.send(f"{ctx.author.mention} you are trying to deposit more than you have")
        return
    
    
    try:
        cursor.execute(
            'UPDATE users SET wallet = wallet - %s, bank = bank + %s WHERE user_id = %s', 
            (amount_to_dep, amount_to_dep, user_id)
        )
        conn.commit()
        
    except sqlite3.Error as e:
        conn.rollback() 
        
        print(f"Database error in deposit command: {e}") 
        
        await ctx.send(f"❌ {ctx.author.mention}, a database error occurred. Your money was not moved.")
        return

    embed = discord.Embed(title='deposit successful', color=0x00ff00)
    embed.set_author(name=ctx.author.name, icon_url=ctx.author.display_avatar.url)
    embed.add_field(name="Deposited", value=f"`${amount_to_dep:,}`", inline=True)
    embed.add_field(name="New Bank Balance", value=f"`${(bank + amount_to_dep):,}`", inline=True)

    await ctx.send(embed=embed)

@bot.command()
async def wth(ctx, amount: str = None):
    user_id = ctx.author.id

    cursor.execute('select wallet, bank from users where user_id = %s', (user_id,))
    result = cursor.fetchone()

    if result is None:
        cursor.execute('insert into users (user_id,wallet,bank) values(%s,%s,%s)', (user_id, 100, 0))
        conn.commit()
        wallet = 100
        bank = 0
    else:
        wallet = result[0]
        bank = result[1]
    
    if amount is None:
        await ctx.send(f"{ctx.author.mention} you have not specified the amount")
        await ctx.send("to withdraw amount '!!wth amt'")
        await ctx.send("to withdraw all: '!!wth all'")
    
    amount_str = amount.lower().strip()
    if amount_str == "all":
        amount_to_wth = bank
    else:
        try:
            amount_to_wth = int(amount_str)
        except ValueError:
            await ctx.send (f"{ctx.author.mention} you can only put whole numbers or 'all' for amount to withdraw")
            return
    
    if amount_to_wth <= 0:
        await ctx.send(f"{ctx.author.mention} you cant withdraw a negative amount or nothing")
        return
    if bank <= 0:
        await ctx.send(f"{ctx.author.mention} you have nothing in your bank to withdraw")
        return
    if amount_to_wth > bank:
        await ctx.send(f"{ctx.author.mention} you are trying to withdraw more than you have in your bank")
        return
    
    
    try:
        cursor.execute(
            'UPDATE users SET wallet = wallet + %s, bank = bank - %s WHERE user_id = %s', 
            (amount_to_wth, amount_to_wth, user_id)
        )
        conn.commit()
        
    except sqlite3.Error as e:
        conn.rollback() 
        
        print(f"Database error in withdraw command: {e}") 
        
        await ctx.send(f"❌ {ctx.author.mention}, a database error occurred. Your money was not moved.")
        return

    embed = discord.Embed(title='withdraw successful', color=0x00ff00)
    embed.set_author(name=ctx.author.name, icon_url=ctx.author.display_avatar.url)
    embed.add_field(name="withdrawn", value=f"`${amount_to_wth:,}`", inline=True)
    embed.add_field(name="New Bank Balance", value=f"`${(bank - amount_to_wth):,}`", inline=True)

    await ctx.send(embed=embed)

@bot.command()
async def gift(ctx, amount: str = None, member: discord.Member = None):
    sender_id = ctx.author.id

    if amount is None or member is None:
        await ctx.send(f"{ctx.author.mention} the correct command is: !!gift amount @reciever")
        return
    
    reciever_id = member.id

    if sender_id==reciever_id:
        await ctx.send(f"{ctx.author.mention} you cant send money to yourself.")
        return
    if member.bot:
        await ctx.send(f"{ctx.author.mention} really%s Did you now know bots dont care about money%s")
        return
    
    cursor.execute('select wallet from users where user_id = %s', (reciever_id,))
    if cursor.fetchone() is None:
        cursor.execute('insert into users (user_id, wallet, bank) values(%s,%s,%s)', (reciever_id,100,0))
        conn.commit()

    cursor.execute('select wallet from users where user_id = %s', (sender_id,))
    sender_result = cursor.fetchone()
    if sender_result is None:
        cursor.execute('insert into users (user_id, wallet, bank) values(%s,%s,%s)', (sender_id, 100, 0))
        conn.commit()
        sender_wallet = 100
    else:
        sender_wallet = sender_result[0]
    
    amount_str = amount.lower().strip()
    if amount_str == "all":
        amount_to_send = sender_wallet
    else:
        try:
            amount_to_send = int(amount_str)
        except ValueError:
            await ctx.send(f"{ctx.author.mention} you can only put whole numbers or 'all' as amount")
            return
    
    if amount_to_send <= 0:
        await ctx.send(f"{ctx.author.mention} you cant send money less than or equal to 0")
        return
    if sender_wallet <= 0:
        await ctx.send(f"{ctx.author.mention} you're broke")
        return
    if amount_to_send > sender_wallet:
        await ctx.send(f"{ctx.author.mention} you cant send more than what you have in your wallet")
        return
    
    cursor.execute('SELECT wallet FROM users WHERE user_id = %s', (reciever_id,))
    if cursor.fetchone() is None:
        cursor.execute('INSERT INTO users (user_id, wallet, bank) VALUES (%s, %s, %s)', (reciever_id, 100, 0))
        conn.commit()

    # 8. Run the atomic transfer transaction safely
    transaction_tax = 0.05
    transection_fee = math.floor(amount_to_send*transaction_tax)
    anount_sent_final = amount_to_send-transection_fee
    try:
        cursor.execute('UPDATE users SET wallet = wallet - %s WHERE user_id = %s', (amount_to_send, sender_id))
        cursor.execute('UPDATE users SET wallet = wallet + %s WHERE user_id = %s', (anount_sent_final, reciever_id))
        cursor.execute('update state set state_treasury = state_treasury + %s', (transection_fee,))
        conn.commit()
        
    except sqlite3.Error as e:
        conn.rollback()
        print(f"Database error in gift command: {e}")
        await ctx.send(f"❌ {ctx.author.mention}, a transaction error occurred. No money was moved.")
        
    else:
        embed = discord.Embed(
            title="🎁 Generous Gift!", 
            description=f"{ctx.author.mention} transferred some funds to {member.mention}!",
            color=0xffa500
        )
        embed.set_author(name=ctx.author.name, icon_url=ctx.author.display_avatar.url)
        embed.add_field(name="Amount Sent", value=f"💸 `${amount_to_send:,}`", inline=False)
        embed.add_field(name="transaction fee", value = f"{transection_fee}")
        embed.set_footer(text="Sharing is caring!")

        await ctx.send(embed=embed)

# Make sure your global dict name matches exactly everywhere!
active_dice_game = {}

@bot.command()
async def dice(ctx, bet: str = None, choice: str = None):
    channel_id = ctx.channel.id
    user_id = ctx.author.id

    if bet is None or choice is None:
        await ctx.send(f"{ctx.author.mention} correct command: !!dice bet_amount even_or_odd")
        return
    
    choice = choice.lower().strip()
    if choice not in ["even", "odd"]:
        await ctx.send(f"{ctx.author.mention} you gotta choose either even or odd, example command: !!dice 100 even")
        return
    
    cursor.execute('select wallet from users where user_id = %s', (user_id,))
    result = cursor.fetchone()
    wallet = result[0] if result else 100
    if result is None:
        cursor.execute('insert into users (user_id, wallet, bank) values(%s,%s,%s)', (user_id, 100, 0))
        conn.commit()
    
    if bet.lower().strip() == "all":
        bet_amt = wallet
    else:
        try:
            bet_amt = int(bet)
        except ValueError:
            await ctx.send(f"{ctx.author.mention} you can only enter whole numbers or 'all' in bet")
            return

    if bet_amt <= 0:
        await ctx.send(f"{ctx.author.mention} you cant bet less than $1")
        return
    if bet_amt > wallet:
        await ctx.send(f"{ctx.author.mention} you dont have enough money for the bet in your wallet")
        return
    

    if channel_id not in active_dice_game:
        # FIX: Changed 'tasks' to 'task' to avoid KeyError down the line
        active_dice_game[channel_id] = {'task': None, "players": []}
        
        embed = discord.Embed(title="Dice bet", color=0x329ba8)
        embed.set_author(name=ctx.author.name, icon_url=ctx.author.display_avatar.url)
        embed.add_field(name='Dice Lobby Created!', value=f'{ctx.author.name} betted **${bet_amt:,}** on **{choice.upper()}**', inline=False)
        embed.add_field(name='\u200b', value='⏳ Anyone else can join using `!!dice [bet] [even/odd]`. The timer resets to 15s on entry!', inline=False)

        await ctx.send(embed=embed)
    else:
        if any(p['user_id'] == user_id for p in active_dice_game[channel_id]['players']):
            await ctx.send(f"{ctx.author.mention} you are already in the lobby")
            return
        await ctx.send(f'{ctx.author.mention} just joined the dice lobby with a **${bet_amt:,}** on **{choice.upper()}**!')


    active_dice_game[channel_id]['players'].append({
        'user_id': user_id,
        'mention': ctx.author.mention,
        'name': ctx.author.name,
        'bet': bet_amt,
        'choice': choice,
    })


    if active_dice_game[channel_id]['task'] is not None:
        active_dice_game[channel_id]['task'].cancel()
    
    active_dice_game[channel_id]['task'] = asyncio.create_task(run_dice_timer(ctx, channel_id))



async def run_dice_timer(ctx, channel_id: int):
    try:
        await asyncio.sleep(15)
        

        game_data = active_dice_game.pop(channel_id, None)
        if not game_data:
            return

        dice_roll = random.randint(1, 6)
        roll_type = "even" if dice_roll % 2 == 0 else "odd"

        embed = discord.Embed(
            title="🎲 The Dice Has Rolled! 🎲", 
            description=f"The dice landed on a **{dice_roll}** ({roll_type.upper()})!", 
            color=0x3498db
        )

        try:
            for p in game_data['players']:
                is_winner = p['choice'] == roll_type
                
                if is_winner:
                    cursor.execute('UPDATE users SET wallet = wallet + %s WHERE user_id = %s', (p['bet'], p['user_id']))
                    embed.add_field(name=p['name'], value=f"🟢 Won **${p['bet']:,}**", inline=False)
                else:
                    cursor.execute('UPDATE users SET wallet = wallet - %s WHERE user_id = %s', (p['bet'], p['user_id']))
                    embed.add_field(name=p['name'], value=f"🔴 Lost **${p['bet']:,}**", inline=False)
            
            conn.commit() 
            
        except sqlite3.Error as e:
            conn.rollback()
            print(f"Database error in dice game execution: {e}")
            await ctx.send("❌ A critical database error occurred while resolving the dice game. Match cancelled.")
            return

        await ctx.send(embed=embed)

    except asyncio.CancelledError:
        pass

def deal_card():
    """Returns a random card from a standard deck."""
    cards = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A']
    return random.choice(cards)

def calculate_hand(hand):
    """Calculates the total value of a hand, dynamically adjusting Aces."""
    value = 0
    aces = 0
    
    for card in hand:
        if card in ['J', 'Q', 'K']:
            value += 10
        elif card == 'A':
            value += 11
            aces += 1
        else:
            value += int(card)
            
    # If the player busted but has an Ace, convert the Ace's value from 11 to 1
    while value > 21 and aces > 0:
        value -= 10
        aces -= 1
        
    return value

class BlackjackView(discord.ui.View):
    def __init__(self, ctx, player_hand, dealer_hand, bet, conn, cursor):
        super().__init__(timeout=60.0) # Game times out after 60 seconds of inactivity
        self.ctx = ctx
        self.player_hand = player_hand
        self.dealer_hand = dealer_hand
        self.bet = bet
        self.conn = conn
        self.cursor = cursor

    async def update_db(self, user_id, amount):
        """Helper function to update user's balance in the database."""
        self.cursor.execute('UPDATE users SET wallet = wallet + %s WHERE user_id = %s', (amount, user_id))
        self.conn.commit()

    def get_embed(self, title, color, show_dealer_hole=False):
        """Generates the game board display."""
        player_score = calculate_hand(self.player_hand)
        
        if show_dealer_hole:
            dealer_score = calculate_hand(self.dealer_hand)
            dealer_display = ", ".join(self.dealer_hand) + f" *(Total: {dealer_score})*"
        else:
            # Hide the dealer's second card
            dealer_display = f"{self.dealer_hand[0]}, ❓"

        embed = discord.Embed(title=title, color=color)
        embed.add_field(name="🃏 Your Hand", value=", ".join(self.player_hand) + f" *(Total: {player_score})*", inline=False)
        embed.add_field(name="Dealer's Hand", value=dealer_display, inline=False)
        return embed

    @discord.ui.button(label="Hit", style=discord.ButtonStyle.green)
    async def hit(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.ctx.author.id:
            return await interaction.response.send_message("This isn't your game!", ephemeral=True)

        self.player_hand.append(deal_card())
        player_score = calculate_hand(self.player_hand)

        if player_score > 21:
            # Player busts!
            await self.update_db(self.ctx.author.id, -self.bet)
            embed = self.get_embed("💥 You Busted! Dealer Wins.", discord.Color.red(), show_dealer_hole=True)
            self.stop() # Disables the view
            await interaction.response.edit_message(embed=embed, view=None)
        else:
            # Continue game
            embed = self.get_embed("🎮 Blackjack - Your Turn", discord.Color.blue())
            await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Stand", style=discord.ButtonStyle.red)
    async def stand(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.ctx.author.id:
            return await interaction.response.send_message("This isn't your game!", ephemeral=True)

        # Dealer's turn AI logic
        while calculate_hand(self.dealer_hand) < 17:
            self.dealer_hand.append(deal_card())

        player_score = calculate_hand(self.player_hand)
        dealer_score = calculate_hand(self.dealer_hand)

        # Determine winner
        if dealer_score > 21:
            title = f"🎉 Dealer busted! You win ${self.bet}!"
            color = discord.Color.green()
            await self.update_db(self.ctx.author.id, self.bet)
        elif player_score > dealer_score:
            title = f"🎉 You win ${self.bet}!"
            color = discord.Color.green()
            await self.update_db(self.ctx.author.id, self.bet)
        elif player_score < dealer_score:
            title = f"😭 Dealer wins. You lost ${self.bet}."
            color = discord.Color.red()
            await self.update_db(self.ctx.author.id, -self.bet)
        else:
            title = "🤝 It's a Tie (Push)! Your money was returned."
            color = discord.Color.gold()

        embed = self.get_embed(title, color, show_dealer_hole=True)
        self.stop()
        await interaction.response.edit_message(embed=embed, view=None)


# --- The Main Bot Command ---

@bot.command()
async def bj(ctx, bet: int = None):
    user_id = ctx.author.id

    if bet is None or bet <= 0:
        return await ctx.send("❌ Please specify a valid amount to bet! Example: `!bj 50`")

    # 1. Database Check / Registration
    cursor.execute('SELECT wallet FROM users WHERE user_id = %s', (user_id,))
    result = cursor.fetchone()
    
    if result is None:
        cursor.execute('INSERT INTO users (user_id, wallet, bank) VALUES (%s, %s, %s)', (user_id, 100, 0))
        conn.commit()
        user_wallet = 100
    else:
        user_wallet = result[0]

    # 2. Check if player has enough money
    if user_wallet < bet:
        return await ctx.send(f"❌ You don't have enough money in your wallet! You only have ${user_wallet}.")

    # 3. Setup the initial Hands
    player_hand = [deal_card(), deal_card()]
    dealer_hand = [deal_card(), deal_card()]

    # 4. Check for Instant Natural Blackjack
    if calculate_hand(player_hand) == 21:
        # User wins 1.5x their bet for a natural blackjack
        blackjack_win = int(bet * 1.5)
        cursor.execute('UPDATE users SET wallet = wallet + %s WHERE user_id = %s', (blackjack_win, user_id))
        conn.commit()
        
        embed = discord.Embed(title="🃏 Natural Blackjack! 🎉", color=discord.Color.green())
        embed.add_field(name="Your Hand", value=", ".join(player_hand), inline=False)
        embed.add_field(name="Payout", value=f"You won ${blackjack_win}!", inline=False)
        return await ctx.send(embed=embed)

    # 5. Launch Interactive UI Game
    view = BlackjackView(ctx, player_hand, dealer_hand, bet, conn, cursor)
    initial_embed = view.get_embed("🎮 Blackjack Game Started", discord.Color.blue())
    
    await ctx.send(embed=initial_embed, view=view)

@bot.command()
@commands.has_permissions(administrator=True)
async def spawn(ctx, amt: str = None, member: discord.Member = None):
    user_id = ctx.author.id

    if member is None:
        reciever_id = user_id
    else:
        reciever_id = member.id
    
    if amt is None:
        await ctx.send(f"{ctx.author.mention} you gotta specifily an amount to spawn: !!spawn amt @target(none=you")
        return
    else:
        try:
            amt_spawn = int(amt)
        except ValueError:
            await ctx.send(f"{ctx.author.mention} you can only imput Whole numbers as amount")
            return

    cursor.execute('update users set wallet = wallet + %s where user_id = %s', (amt_spawn, reciever_id))
    conn.commit()

    if member is None:
        await ctx.send(f"{ctx.author.mention} added ${amt_spawn} to {ctx.author.mention}'s wallet")
    else:
        await ctx.send(f"{ctx.author.mention} added ${amt_spawn} to {member.mention}'s wallet")

    announcement_id = 1510778228791447585
    channel = bot.get_channel(announcement_id)

    if channel is not None:
        await channel.send(f"@everyone\n\n **{ctx.author.name}** spawned in {amt_spawn}")
    else:
        print('channel  not found dumbass')

@bot.command()
@commands.cooldown(1, 3600, commands.BucketType.user)
async def steal(ctx, member: discord.Member = None):
    user_id = ctx.author.id

    if member is None:
        await ctx.send(f"{ctx.author.mention} invalid command: !!steal @target")
        return
    
    target_id = member.id
    cursor.execute('select wallet from users where user_id = %s', (target_id,))
    result = cursor.fetchone()
    if result is None:
        cursor.execute('insert into users (user_id, wallet, bank) values(%s,%s,%s)',(target_id,100,0))
        conn.commit()
        target_wallet = 100
    else:
        target_wallet = result[0]

    if target_wallet == 0:
        await ctx.send(f"{member.mention} doesnt have anything on him to be stolen")
        return
    
    if user_id == target_id:
        await ctx.send(f"{ctx.author.mention} you cant mug yourself dumbass")
        return

    steal_chance = random.random()
    if steal_chance <= 0.5:
        if target_wallet % 2 ==0:
            steal_amt = target_wallet//2
            cursor.execute('update users set wallet = wallet + %s where user_id = %s', (int(steal_amt), user_id))
            cursor.execute('update users set wallet = wallet - %s where user_id = %s', (int(steal_amt), target_id))
            conn.commit()
        else:
            steal_amt = (target_wallet-1)//2
            cursor.execute('update users set wallet = wallet + %s where user_id = %s', (int(steal_amt), user_id))
            cursor.execute('update users set wallet = wallet - %s where user_id = %s', (int(steal_amt), target_id))
            conn.commit()

        await ctx.send(f"you stole ${steal_amt} from {member.name}'s wallet and successfully evaded the police")
    if steal_chance >0.5:
        await ctx.send(f"the police got yo ass while you were tryna mug {member.name}")

@steal.error
async def steal_error(ctx, error):
    if isinstance(error, commands.CommandOnCooldown):
        seconds_left = round(error.retry_after)
        
        await ctx.send(f"⏳ {ctx.author.mention}, you are on cooldown! You can steal again in **{seconds_left} seconds**.")
    else:
        raise error

@bot.command()
async def leaderboard(ctx):
    user_id = ctx.author.id
     
    cursor.execute('select wallet from users where user_id = %s', (user_id,))
    result = cursor.fetchone()
    if result is None:
        cursor.execute('insert into users (user_id, wallet, bank) values(%s,%s,%s)', (user_id, 100, 0))
        conn.commit()
        total = 100
    
    cursor.execute('''
    SELECT 
        user_id, 
        (wallet + bank) AS total, 
        DENSE_RANK() OVER (ORDER BY (wallet + bank) DESC) AS global_rank 
    FROM users 
    LIMIT 10
''')
    # Fetch your data (the query is completely correct now!)
    top_users = cursor.fetchall()

    embed = discord.Embed(title="LEADERBOARD", color=discord.Color.gold())
    leaderboard_text = ""

    # We remove 'index' since we don't need Python to guess the rank anymore
    for row in top_users:
        member_id = int(row[0])
        total_money = row[1]
        db_rank = row[2]  # <--- This is your DENSE_RANK() value from SQL!
        
        # Try to get the member's name
        member = ctx.guild.get_member(member_id) or await bot.fetch_user(member_id)
        name = member.display_name if member else f"Unknown User ({member_id})"
        
        # USE db_rank HERE INSTEAD OF index
        leaderboard_text += f"**{db_rank}.** {name} • `${total_money:,}`\n"
    
    # If the database is somehow empty
    if not leaderboard_text:
        leaderboard_text = "No players on the leaderboard yet!"

    embed.description = leaderboard_text
    embed.set_footer(text=f"Requested by {ctx.author.display_name}", icon_url=ctx.author.display_avatar.url)
    
    await ctx.send(embed=embed)
    
@bot.command()
async def rank(ctx):
    user_id = ctx.author.id

    # 1. Ensure the user exists in the database
    cursor.execute('select wallet from users where user_id = %s', (user_id,))
    result = cursor.fetchone()

    if result is None:
        cursor.execute('insert into users (user_id, wallet, bank) values (%s,%s,%s)', (user_id, 100, 0))
        # Don't forget to conn.commit() here if you haven't enabled autocommit!

    # 2. Use a Subquery to grab ONLY this specific user's rank
    cursor.execute('''
        SELECT global_rank 
        FROM (
            SELECT user_id, 
                   DENSE_RANK() OVER (ORDER BY (wallet + bank) DESC) as global_rank 
            FROM users
        ) 
        WHERE user_id = %s
    ''', (user_id,))
    
    rank_result = cursor.fetchone()
    
    if rank_result:
        user_rank = rank_result[0]
        
        # 3. Create and send the embed (OUTSIDE of any loop, properly aligned)
        embed = discord.Embed(title='Rank', color=discord.Color.brand_green())
        embed.add_field(name='Your Rank', value=f"Your rank is #{user_rank}")

        await ctx.send(embed=embed)
    else:
        await ctx.send("Could not calculate your rank at this time.")

@bot.command()
async def lend(ctx, member: discord.Member = None, amount: int = None, interest: int = None):

    if member is None or amount is None or interest is None:
        await ctx.send(f"{ctx.author.mention} invalid format, the correct command is: !!lend @target amount interest")
        return

    user_id = ctx.author.id
    target_id = member.id

    if user_id == target_id:
        await ctx.send(f"{ctx.author.mention} you cant lend money to yourself")
        return

    if member.bot:
        await ctx.send(f"{ctx.author.mention} you cant lend money to bots")
        return

    if amount <= 0:
        await ctx.send(f"{ctx.author.mention} you cant lend money less then or equal to 0")
        return

    # 3. Check/Insert Lender
    cursor.execute('select wallet from users where user_id = %s', (user_id,))
    result = cursor.fetchone()

    if result is None:
        cursor.execute('insert into users (user_id, wallet, bank) values(%s,%s,%s)', (user_id, 100, 0))
        conn.commit()  # Added commit
        lender_wallet = 100
    else:
        lender_wallet = result[0]

    # 4. Validate lender balance
    if amount > lender_wallet:
        await ctx.send(f"{ctx.author.mention} you dont have that much money in your wallet to lend")
        return

    # 5. Check/Insert Target
    cursor.execute('select wallet from users where user_id = %s', (target_id,))
    result = cursor.fetchone()

    if result is None:
        cursor.execute('insert into users (user_id, wallet, bank) values(%s,%s,%s)', (target_id, 100, 0))
        conn.commit()  # Added commit

    # 6. Send Offer & Wait for Confirmation
    await ctx.send(f"{member.mention}, {ctx.author.mention} wants to lend you **${amount}** with an interest of **{interest}%**. Type `accept` within 60 seconds to confirm!")

    def check(m):
        return m.author.id == target_id and m.channel == ctx.channel and m.content.lower() == 'accept'

    try:
        msg = await bot.wait_for('message', check=check, timeout=60.0)
    except asyncio.TimeoutError:
        await ctx.send(f"{ctx.author.mention}, the loan offer expired because {member.display_name} didn't respond in time.")
        return

    # 7. Borrower Accepted! Finalize Transaction
    current_time = int(time.time())
    
    # FIXED: Wrapped %s with to_timestamp() so PostgreSQL accepts your integer timestamp
    cursor.execute('insert into loans (lender_id, target_id, time_loan, amount, interest) values(%s,%s,%s,%s,%s)', 
                   (user_id, target_id, current_time, amount, interest))
    
    cursor.execute('update users set wallet = wallet + %s where user_id = %s', (amount, target_id))
    cursor.execute('update users set wallet = wallet - %s where user_id = %s', (amount, user_id))
    conn.commit()

    # Send Success Embed
    embed = discord.Embed(title='🤝 Loan Agreement Finalized', color=0x00ff00)
    embed.add_field(name='Status', value=f'{member.mention} accepted the loan! They received ${amount} from {ctx.author.mention}.')
    await ctx.send(embed=embed)

    test_data = (user_id, target_id, current_time, amount, interest)
    print(test_data)
    
@bot.command()
async def lendinfo(ctx):
    user_id = ctx.author.id
    cursor.execute('select wallet from users where user_id = %s', (user_id,))
    wallet_result = cursor.fetchone()

    if wallet_result is None:
        cursor.execute('insert into users (user_id, wallet, bank) values (%s,%s,%s)', (user_id, 100, 0))
        conn.commit() # Fixed: Added commit

    current_time = int(time.time())
    cursor.execute('select loan_id, target_id, amount, interest, time_loan from loans where lender_id = %s ', (user_id,))
    loans = cursor.fetchall()

    if not loans:
        await ctx.send(f"{ctx.author.mention} you havent lent money to anyone yet!")
        return

    embed = discord.Embed(
        title="💰 Your Lent Loans & Pending Interest", 
        color=discord.Color.green()
    )
    
    total_principal = 0
    total_interest_accumulated = 0

    for loan_id, target_id, amount, interest_rate, loantime in loans:
        # FIXED: Convert the PostgreSQL datetime object into a Unix float timestamp 
        # so it safely matches current_time
        db_timestamp = loantime
        time_elapsed = current_time - db_timestamp
        
        exact_interest = amount * (interest_rate / 100) * (time_elapsed / 3600) 
        
        # Round down to the nearest integer
        accumulated_interest = math.floor(exact_interest)
        
        total_principal += amount
        total_interest_accumulated += accumulated_interest

        # Try to fetch the target user's username
        target_user = bot.get_user(target_id)
        target_name = target_user.name if target_user else f"User ID: {target_id}"

        # Add individual loan info to embed (formatted as commas-only integers)
        embed.add_field(
            name=f"Loan #{loan_id} to {target_name}",
            value=f"• **Principal:** ${math.floor(amount):,}\n"
                  f"• **Rate:** {interest_rate}%\n"
                  f"• **Accrued Interest:** ${accumulated_interest:,}",
            inline=False
        )

    # 5. Add the totals summary section
    embed.description = (
        f"**Total Lent:** ${math.floor(total_principal):,}\n"
        f"**Total Interest Owed to You:** ${total_interest_accumulated:,}"
    )
    
    await ctx.send(embed=embed)

@bot.command()
async def payinfo(ctx, member: discord.Member = None, amount: int = None):
    payer_id = ctx.author.id
    cursor.execute('select wallet from users where user_id = %s', (payer_id,))
    result = cursor.fetchone()

    if result is None:
        cursor.execute('insert into users (user_id, wallet, bank) values(%s,%s,%s)', (payer_id, 100, 0))
        conn.commit()  # Fixed: Added commit
        payer_wallet = 100
    else:
        payer_wallet = result[0]

    cursor.execute('select loan_id, lender_id, amount, interest, time_loan from loans where target_id = %s', (payer_id,))
    loans_to_pay = cursor.fetchall()

    if not loans_to_pay:
        await ctx.send(f'{ctx.author.mention} you have no loans to be paid')
        return

    current_time = time.time()

    embed = discord.Embed(title="Your taken loans", color=discord.Color.red())

    total_principal = 0
    total_interest_accumulated = 0
    
    for loan_id, lender_id, amount, interest_rate, loantime in loans_to_pay:
        # FIXED: Convert the PostgreSQL datetime object into a Unix float timestamp 
        db_timestamp = loantime
        time_elapsed = current_time - db_timestamp
        
        exact_interest = amount * (interest_rate / 100) * (time_elapsed / 3600)
        accummulated_interest = math.floor(exact_interest)

        total_principal += amount
        total_interest_accumulated += accummulated_interest

        lender_user = bot.get_user(lender_id)
        lender_name = lender_user.name if lender_user else f"User ID: {lender_id}"

        embed.add_field(
            name=f"Loan #{loan_id} from {lender_name}", # Fixed typo 'laon'
            value=f"**Principal:** ${math.floor(amount):,}\n" # Fixed typo 'princpal'
                  f"**Rate:** {interest_rate}%\n" 
                  f"**Accrued Interest:** ${accummulated_interest:,}",
            inline=False
        )

    embed.description = (
        f"**Total loan:** ${math.floor(total_principal):,}\n" 
        f"**Total Interest owed by you:** ${total_interest_accumulated:,}"
    )

    await ctx.send(embed=embed)

@bot.command()
async def payback(ctx, loan_id: int = None, amount: str = None):
    payer_id = ctx.author.id

    if loan_id is None or amount is None:
        await ctx.send(f"{ctx.author.mention} Correct usage: `!payback [loan_id] [amount_or_all]`")
        return

    # 1. Check user's wallet
    cursor.execute('SELECT wallet FROM users WHERE user_id = %s', (payer_id,))
    user_res = cursor.fetchone()
    if not user_res:
        await ctx.send(f"{ctx.author.mention} You don't have an account setup yet.")
        return
    payer_wallet = user_res[0]

    # 2. Fetch the loan
    cursor.execute('SELECT lender_id, target_id, amount, interest, time_loan, amount_paid FROM loans WHERE loan_id = %s', (loan_id,))
    loan = cursor.fetchone()

    if not loan:
        await ctx.send(f"{ctx.author.mention} Loan #{loan_id} not found.")
        return

    lender_id, target_id, principal, interest_rate, time_loan, amount_paid = loan

    if payer_id != target_id:
        await ctx.send(f"{ctx.author.mention} You can't pay someone else's loan!")
        return

    # 3. CALCULATE INTEREST & CURRENT BALANCE
    current_time = time.time()
    
    # FIXED: Convert PostgreSQL datetime object into a Unix float timestamp
    db_timestamp = time_loan
    hours_passed = (current_time - db_timestamp) / 3600
    
    # Total interest accumulated from day 1 to right now
    total_interest = principal * (interest_rate / 100) * hours_passed
    total_owed_now = principal + int(total_interest)
    
    # Current remaining balance
    current_balance = total_owed_now - amount_paid

    if current_balance <= 0:
        await ctx.send(f"{ctx.author.mention} This loan is already fully paid off!")
        # Safety clean up
        cursor.execute('DELETE FROM loans WHERE loan_id = %s', (loan_id,))
        conn.commit()
        return

    # 4. PARSE AMOUNT INPUT Safely
    amount_str = amount.lower().strip()
    if amount_str == "all":
        pay_amount = current_balance
    else:
        try:
            pay_amount = int(amount)
            if pay_amount <= 0:
                await ctx.send(f'{ctx.author.mention} You must pay more than 0.')
                return
        except ValueError:
            await ctx.send(f"{ctx.author.mention} Please provide a valid integer or 'all'.")
            return

    # 5. VALIDATE FUNDS & CAP PAYMENT
    if pay_amount > current_balance:
        # Cap the payment to just what is owed so they don't overpay due to rounding
        pay_amount = current_balance

    if pay_amount > payer_wallet:
        await ctx.send(f"{ctx.author.mention} You don't have enough money in your wallet (${payer_wallet}).")
        return

    # 6. EXECUTE TRANSACTION
    # Deduct from borrower, give to LENDER (lender_id)
    cursor.execute('UPDATE users SET wallet = wallet - %s WHERE user_id = %s', (pay_amount, payer_id))
    cursor.execute('UPDATE users SET wallet = wallet + %s WHERE user_id = %s', (pay_amount, lender_id))
    
    # Update loan progress
    new_amount_paid = amount_paid + pay_amount
    
    if pay_amount >= current_balance:
        # Loan is fully cleared!
        cursor.execute('DELETE FROM loans WHERE loan_id = %s', (loan_id,))
        await ctx.send(f'{ctx.author.mention} You have fully paid off loan #{loan_id} with a final payment of ${pay_amount}!')
    else:
        # Partial payment
        cursor.execute('UPDATE loans SET amount_paid = %s WHERE loan_id = %s', (new_amount_paid, loan_id))
        await ctx.send(f'{ctx.author.mention} Paid ${pay_amount} towards loan #{loan_id}. Remaining balance: ${current_balance - pay_amount}')

    conn.commit()

@bot.command()
async def check_state(ctx):
    cursor.execute('select state_treasury from state')
    result = cursor.fetchone()

    if result is None:
        cursor.execute('insert into state (state_treasury) values (%s)', (4000000,))
        conn.commit
        money = 400000
    
    else:
        money = result[0]

    embed = discord.Embed(title='state treasury', color=0x00ff00)
    embed.add_field(name="money in state treasury", value=f'{money}')
    await ctx.send(embed=embed)

@bot.command()
async def breg(ctx, b_name: str = None):
    user_id = ctx.author.id
    cursor.execute('select wallet from users where user_id = %s', (user_id,))
    result = cursor.fetchone()

    if result is None:
        cursor.execute('insert into users (user_id, wallet, bank) values(%s,%s,%s)', (user_id, 100, 0))
        conn.commit()
        user_wallet = 100
    else:
        user_wallet = result[0]

    if b_name is None:
        await ctx.send(f"{ctx.author.mention} you cant register your business without a name. /n the command is !!breg business_name")
        return

    if user_wallet < 14000:
        await ctx.send(f"{ctx.author.mention} the money required to register a business is $14000, $7000 out of which is the registration fee")
        return

    b_name_final = b_name.lower().strip()

    cursor.execute('insert into business (b_owner, b_name, b_acc) values(%s,%s,%s)', (user_id, b_name_final, 7000))
    cursor.execute('update users set wallet = wallet - 7000 where user_id = %s', (user_id,))
    cursor.execute('update state set state_treasury = state_treasury + 7000')
    conn.commit()

    await ctx.send(f"{ctx.author.mention} your business has been registered successfully with an initial business account of $7000")
    await ctx.send(f"Your business is currently private with 10000 shares")

async def go_public(ctx, share_amount: int = None):
    user_id = ctx.author.id
        



bot.run(TOKEN, log_handler=handler)