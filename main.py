import discord
from discord.ext import commands
from dotenv import load_dotenv
from audio_downloader import AudioDownload
import os
import asyncio
import random

from collections import deque

music_queue = deque()
download_lock = asyncio.Lock()
playback_lock = asyncio.Lock()

current_song = None

async def play_next(voice):
    global current_song

    async with playback_lock:

        if not voice.is_connected():
            return

        if voice.is_playing() or voice.is_paused():
            return

        if not music_queue:
            current_song = None
            await voice.disconnect()
            return

        while music_queue:

            audio = music_queue[0]

            if not await ensure_downloaded(audio):
                music_queue.popleft()
                continue

            if not voice.is_connected():
                return

            music_queue.popleft()

            source = discord.FFmpegPCMAudio(audio["path"])

            loop = asyncio.get_running_loop()

            def after_playback(error):
                asyncio.run_coroutine_threadsafe(
                    finish_song(voice, audio, error),
                    loop
                )

            voice.play(source, after=after_playback)
            current_song = audio

            print(f"Playing: {audio['title']}")

            asyncio.create_task(prefetch_next())

            return

async def ensure_downloaded(audio):
    async with download_lock:

        if audio.get("path"):
            return True

        downloader = AudioDownload()

        result = await asyncio.to_thread(
            downloader.download,
            audio["url"]
        )

        if not result.get("success"):
            print(f"Download failed: {result.get('error')}")
            return False

        audio.update(result)

        return True

def delete_audio(audio):
    try:
        os.remove(audio["path"])
        print(f"Deleted: {audio['title']}")

    except FileNotFoundError:
        print("Audio file already deleted")

    except OSError as e:
        print(f"Failed to delete audio: {e}")


async def finish_song(voice, audio, error):
    global current_song
    if error:
        print(f"Playback error: {error}")

    if current_song is audio:
        current_song = None

    # Give FFmpeg time to release the file
    for attempt in range(5):
        try:
            os.remove(audio["path"])
            print(f"Deleted: {audio['title']}")
            break

        except FileNotFoundError:
            break

        except PermissionError:
            await asyncio.sleep(0.5)

        except OSError as e:
            print(f"Cleanup failed: {e}")
            break

    else:
        print(f"Could not delete: {audio['path']}")

    await play_next(voice)

async def prefetch_next():
    if not music_queue:
        return

    audio = music_queue[0]

    if audio.get("path"):
        return

    if await ensure_downloaded(audio):
        print(f"Prefetched: {audio['title']}")

async def disconnect_bot(interaction: discord.Interaction):
    voice = interaction.guild.voice_client

    if voice:
        await voice.disconnect()
        await interaction.response.send_message("Disconnected!")
    else:
        await interaction.response.send_message("You are stupid")


load_dotenv()

intents = discord.Intents.default()
intents.message_content = True


bot = commands.Bot(
    command_prefix="!",
    intents=intents
)

#On run of program
@bot.event
async def setup_hook():
    guild = discord.Object(id=int(os.getenv("GUILD_ID")))

    bot.tree.copy_global_to(guild=guild)
    synced = await bot.tree.sync(guild=guild)

    print(f"Synced {len(synced)} commands to {guild.id}")


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")

    for guild in bot.guilds:
        print(f"Connected to: {guild.name} | ID: {guild.id}")
###############################################

'Test'
@bot.event
async def on_message(message):
    if message.author == bot.user:
        return

    if message.content.startswith('Rd10000'):
        await message.channel.send('goodbye')
###########################

#Join VC
@bot.tree.command(
        name="join",
        description="Joins user's voice channel"
        )
async def join(interaction: discord.interactions):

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
    await disconnect_bot(interaction)

@bot.tree.command(
        name="disconnect",
        description="Leaves user's voice channel"
        )
async def leave(interaction: discord.interactions):
    await disconnect_bot(interaction)

@bot.tree.command(
        name="fuckoff",
        description="Leaves user's voice channel"
        )
async def leave(interaction: discord.interactions):
    await disconnect_bot(interaction)

#Current Song
@bot.tree.command(
    name="current",
    description="Display the currently playing song"
)
async def current(interaction: discord.Interaction):

    voice = interaction.guild.voice_client

    if not voice or not current_song:
        await interaction.response.send_message(
            "No song is currently playing."
        )
        return

    status = "Paused" if voice.is_paused() else "Playing"

    embed = discord.Embed(
        title="Now Playing",
        description=f"[{current_song['title']}]({current_song['url']})",
        color=discord.Color.blue()
    )

    embed.add_field(
        name="Status",
        value=status
    )

    embed.add_field(
        name="Songs Remaining",
        value=str(len(music_queue))
    )

    await interaction.response.send_message(embed=embed)

#Display Queue
@bot.tree.command(
        name="queue",
        description="Display the queue of songs"
)
async def display_queue(interaction: discord.Interaction):

    voice = interaction.guild.voice_client

    if not music_queue:
        await interaction.response.send_message(
            "No songs in queue."
        )
        return

    message = "Queued Songs:\n"

    for i, song in enumerate(music_queue, start=1):
        message += f"{i}. {song['title']}\n"

    await interaction.response.send_message(message)

#Clears Queue
@bot.tree.command(
        name="clear",
        description="Clears the song queue"
)
async def clear_queue(interaction: discord.Interaction):

    await interaction.response.defer()

    async with playback_lock:
        async with download_lock:

            count = len(music_queue)

            if not music_queue:
                await interaction.followup.send(
                    "No songs in queue."
                )
                return

            for song in music_queue:
                path = song.get("path")

                if path and os.path.exists(path):
                    try:
                        os.remove(path)
                    except OSError as e:
                        print(f"Cleanup failed: {e}")

            music_queue.clear()

    await interaction.followup.send(
            f"Cleared {count} queued songs."
        )
    

#Play songs
@bot.tree.command(
        name="play",
        description="Plays audio of user's YT link or searches top result on YT and plays that"
        )
async def play(interaction: discord.Interaction, query:str):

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

    audio_download = AudioDownload()

    try:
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

            music_queue.extend(songs)

            await interaction.followup.send(
                f"Added {len(songs)} songs to queue."
            )

        else:
            music_queue.append({
                "url": url,
                "title": query,
                "path": None
            })

            await interaction.followup.send(
                f"Queued: {query}"
            )

        if not voice.is_playing() and not voice.is_paused():
            await play_next(voice)
        else:
            asyncio.create_task(prefetch_next())

    except Exception as e:
        await interaction.followup.send(
            f"Unexpected error: {e}"
        )

@bot.tree.command(
        name="pause",
        description="Pauses the song"
        )
async def pause(interaction : discord.interactions):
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


