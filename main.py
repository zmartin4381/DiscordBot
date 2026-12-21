'''Runs Discord Bot Startup and Processing'''
import os
import asyncio
import random
from itertools import islice

import discord
from discord.ext import commands
from dotenv import load_dotenv

from audio_downloader import AudioDownload
from playback import play_next, clear_music_queue, prefetch_next
from embeds import create_song_embed
from guild_state import get_guild_state


guild_states = {}

load_dotenv()

intents = discord.Intents.default()
intents.message_content = True


bot = commands.Bot(
    command_prefix="!",
    intents=intents
)

# Helper Method ################################################################

async def disconnect_bot(interaction: discord.Interaction, state):
    '''Disconnects Bot'''
    voice = interaction.guild.voice_client

    if voice:
        await interaction.response.defer()

        await clear_music_queue(state)

        if voice.is_connected():
            await voice.disconnect()
        state.current_song = None
        await interaction.followup.send("Disconnected!")

    else:
        await interaction.followup.send("You are stupid")

# Start Up #####################################################################
@bot.event
async def setup_hook():
    '''Runs on setup'''
    synced = await bot.tree.sync()

    print("\nGlobal Commands:")

    for command in await bot.tree.fetch_commands():
        print(f"/{command.name} - {command.description}")

    for guild in bot.guilds:
        print(f"\nGuild Commands: {guild.name}")

        for command in await bot.tree.fetch_commands(guild=guild):
            print(f"/{command.name} - {command.description}")


@bot.event
async def on_ready():
    '''Alerts when bot is ready'''
    print(f"Logged in as {bot.user}")

    for guild in bot.guilds:
        print(f"Connected to: {guild.name} | ID: {guild.id}")


# Commands #####################################################################

#Join VC
@bot.tree.command(
        name="join",
        description="Joins user's voice channel"
        )
async def join(interaction: discord.interactions):
    '''Makes bot join users VC'''
    if not interaction.user.voice:
        await interaction.response.send_message("You need to join a vc")
        return

    channel = interaction.user.voice.channel
    await interaction.response.defer()

    if interaction.guild.voice_client:
        await interaction.guild.voice_client.move_to(channel)

    else:
        await channel.connect()

    await interaction.response.send_message("Joined")


#Leave VC's
@bot.tree.command(
        name="leave",
        description="Leaves user's voice channel"
        )
async def leave(interaction: discord.interactions):
    '''Makes bot leave users VC'''
    state = get_guild_state(interaction.guild_id)
    await disconnect_bot(interaction, state)


@bot.tree.command(
        name="disconnect",
        description="Leaves user's voice channel"
        )
async def leave(interaction: discord.interactions):
    '''Makes bot leave users VC'''
    state = get_guild_state(interaction.guild_id)
    await disconnect_bot(interaction, state)


@bot.tree.command(
        name="fuckoff",
        description="Leaves user's voice channel"
        )
async def leave(interaction: discord.interactions):
    '''Makes bot leave users VC'''
    state = get_guild_state(interaction.guild_id)
    await disconnect_bot(interaction, state)

#Current Song
@bot.tree.command(
    name="current",
    description="Display the currently playing song"
)
async def current(interaction: discord.Interaction):
    '''Displays currents song title, url, and duration'''

    state = get_guild_state(interaction.guild_id)
    voice = interaction.guild.voice_client
    current_song = state.current_song

    if not voice or not current_song:
        await interaction.response.send_message(
            "No song is currently playing."
        )
        return

    embed = create_song_embed(
        state.current_song,
        status="Paused" if voice.is_paused() else "Playing",
        songs_queued=len(state.music_queue)
    )

    await interaction.response.send_message(embed=embed)


#Display Queue
@bot.tree.command(
        name="queue",
        description="Display the queue of songs"
)
async def display_queue(interaction: discord.Interaction):
    '''Displays first 25 songs in queue'''
    state = get_guild_state(interaction.guild_id)

    if not state.music_queue:
        await interaction.response.send_message(
            "No songs in queue."
        )
        return

    message = "Queued Songs:\n"

    for song in enumerate(
        islice(state.music_queue, 25), start=1
    ):

        title = song["title"][:100]
        line = f"{1}. {title}\n"

        if len(message) + len(line) > 4000:
            break

        message += line
    embed = discord.Embed(
        title="Queued Songs",
        description=message,
        color=discord.Color.blue()
    )

    embed.set_footer(
        text=f"Total songs queued: {len(state.music_queue)}"
    )

    await interaction.response.send_message(embed=embed)


#Clears Queue
@bot.tree.command(
        name="clear",
        description="Clears the song queue"
)
async def clear_queue(interaction: discord.Interaction):
    '''Clears remaining songs in queue and prefetched song too'''
    state = get_guild_state(interaction.guild_id)

    await interaction.response.defer()

    count = await clear_music_queue(state)

    if count == 0:
        await interaction.followup.send("No songs in queue.")
    else:
        await interaction.followup.send(
            f"Cleared {count} queued songs."
        )


#Play songs
@bot.tree.command(
        name="play",
        description="Plays audio of user's YT link or searches top result on YT and plays that"
        )
async def play(interaction: discord.Interaction, query:str):
    '''Processes users song request'''
    state = get_guild_state(interaction.guild_id)

    if not interaction.user.voice:
        await interaction.response.send_message(
            "You need to join a VC"
        )
        return

    await interaction.response.defer()

    channel = interaction.user.voice.channel
    voice = interaction.guild.voice_client

    if not voice:
        voice = await channel.connect()
        await asyncio.sleep(3)

    elif voice.channel != channel:
        await voice.move_to(channel)

    query = query.strip()

    url = query if query.startswith(("https://", "http://")) else f"ytsearch1:{query}"

    audio_download = AudioDownload(state.guild_id)

    try:
        audio = {}
        if "list=" in url:
            songs = await asyncio.to_thread(
                audio_download.get_playlist,
                url
            )

            if not songs:
                await interaction.followup.send(
                    "No songs found in playlist."
                )
                return

            audio = songs[0]

            state.music_queue.extend(songs)

            if not voice.is_playing() and not voice.is_paused():
                await play_next(voice)
            else:
                asyncio.create_task(prefetch_next(state))

            embed = create_song_embed(
                audio,
                title="Now Playing" if state.current_song is audio
                else "Added to Queue",
                songs_queued=len(state.music_queue)
            )

            embed.add_field(
                name="Playlist Songs Added",
                value=str(len(songs)),
                inline=True
            )

        else:
            audio = {
                "url": url,
                "title": query,
                "path": None
            }

            state.music_queue.append(audio)

            if not voice.is_playing() and not voice.is_paused():
                await play_next(voice)

            else:
                asyncio.create_task(prefetch_next(state))

            embed = create_song_embed(
                audio,
                title="Now Playing" if state.current_song is audio
                else "Added to Queue"
        )

        await interaction.followup.send(embed=embed)

    except Exception as e:
        await interaction.followup.send(
            f"Unexpected error: {e}"
        )


@bot.tree.command(
        name="pause",
        description="Pauses the song"
        )
async def pause(interaction : discord.interactions):
    '''Pauses current song'''
    voice = interaction.guild.voice_client
    if not voice:
        await interaction.response.send_message("Im not in a VC")
        return

    if voice.channel != interaction.user.voice.channel:
        await interaction.response.send_message(
            "You're not in my VC"
        )
        return

    if voice.is_paused():
        await interaction.response.send_message("Its already paused genius")
    else:
        await interaction.response.send_message("Pausing")
        voice.pause()


@bot.tree.command(
        name="resume",
        description="Resumes the song"
        )
async def resume(interaction : discord.interactions):
    '''Resumes current song'''
    voice = interaction.guild.voice_client

    if not voice:
        await interaction.response.send_message("Im not in a VC")
        return

    if voice.channel != interaction.user.voice.channel:
        await interaction.response.send_message(
            "You're not in my VC"
        )
        return

    if voice.is_playing():
        await interaction.response.send_message("Its already playing genius")
    else:
        await interaction.response.send_message("Resuming")
        voice.resume()


@bot.tree.command(
        name="skip",
        description="Skips remainder of the current song"
        )
async def skip(interaction: discord.Interaction):
    '''Skips remainder of current song'''
    voice = interaction.guild.voice_client

    if not voice:
        await interaction.response.send_message(
            "I'm not in a voice channel"
        )
        return

    if voice.channel != interaction.user.voice.channel:
        await interaction.response.send_message(
            "You're not in my VC"
        )
        return

    if voice.is_playing() or voice.is_paused():
        voice.stop()
        await interaction.response.send_message("Skipped!")
    else:
        await interaction.response.send_message(
            "Nothing to skip"
        )


bot.run(os.getenv("DISCORD_TOKEN"))
