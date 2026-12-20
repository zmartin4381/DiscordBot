import discord
from discord.ext import commands
from dotenv import load_dotenv
from DiscordBot.audio_downloader import AudioDownload
import os
import asyncio
import random

from collections import deque

music_queue = deque()

def play_next(voice):
    if not music_queue or not voice.is_connected():
        return

    audio = music_queue.popleft()

    source = discord.FFmpegPCMAudio(audio["path"])

    loop = asyncio.get_running_loop()

    def after_playback(error):
        asyncio.run_coroutine_threadsafe(
            finish_song(voice, audio, error),
            loop
        )

    voice.play(source, after=after_playback)

    print(f"Playing: {audio['title']}")

def delete_audio(audio):
    try:
        os.remove(audio["path"])
        print(f"Deleted: {audio['title']}")

    except FileNotFoundError:
        print("Audio file already deleted")

    except OSError as e:
        print(f"Failed to delete audio: {e}")


async def finish_song(voice, audio, error):
    if error:
        print(f"Playback error: {error}")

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

    play_next(voice)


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
    guild = discord.Object(id=1193035105174835230)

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
@bot.tree.command(name="join")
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

#Leave VC's
@bot.tree.command(name="leave")
async def leave(interaction: discord.interactions):
    await disconnect_bot(interaction)

@bot.tree.command(name="disconnect")
async def leave(interaction: discord.interactions):
    await disconnect_bot(interaction)

@bot.tree.command(name="fuckoff")
async def leave(interaction: discord.interactions):
    await disconnect_bot(interaction)


#Play songs
@bot.tree.command(name="play")
async def play(interaction: discord.Interaction, url:str):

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


    #Download Audio
    try:
        audio_download = AudioDownload()

        audio = await asyncio.to_thread(
            audio_download.download,
            url
        )

        if not audio.get("success"):
            await interaction.followup.send(
                f"Download failed: {audio.get('error')}"
            )
            return

        print(audio["title"])
        print(audio["path"])

        await interaction.followup.send(
            f"Queued: {audio['title']}"
        )

    except Exception as e:
        await interaction.followup.send(
            f"Unexpected error: {e}"
        )
        return

    # Add downloaded audio to queue
    music_queue.append(audio)

    # Start playback if nothing is playing
    if not voice.is_playing() and not voice.is_paused():

        #play audio
        play_next(voice)

    else:
        await interaction.followup.send(
            f"Added to queue: {audio['title']}"
        )

@bot.tree.command(name="pause")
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

@bot.tree.command(name="resume")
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

@bot.tree.command(name="skip")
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


