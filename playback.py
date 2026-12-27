'''Handles playing songs'''
import os
import asyncio
import discord
from audio_downloader import AudioDownload
from guild_state import get_guild_state, RepeatMode

guild_states = {}

async def play_next(voice):
    '''Plays first song in the current queue for a specific server'''
    state = get_guild_state(voice.guild.id)

    async with state.playback_lock:

        if not voice.is_connected():
            return

        if voice.is_playing() or voice.is_paused():
            return

        if not state.music_queue:
            state.current_song = None
            await voice.disconnect()
            return

        while state.music_queue:

            audio = state.music_queue[0]

            if not await ensure_downloaded(audio, state):
                state.music_queue.popleft()
                continue

            if not voice.is_connected():
                return

            state.music_queue.popleft()

            source = discord.FFmpegPCMAudio(audio["path"])

            loop = asyncio.get_running_loop()

            def after_playback(error):
                asyncio.run_coroutine_threadsafe(
                    finish_song(voice, audio, state, error),
                    loop
                )

            voice.play(source, after=after_playback)
            state.current_song = audio

            print(f"Playing: {audio['title']}")

            asyncio.create_task(prefetch_next(state))

            return

async def ensure_downloaded(audio, state):
    '''Ensures file was downloaded before song is played, updates song dictionary with meta data'''
    async with state.download_lock:

        if audio.get("path"):
            return True

        downloader = AudioDownload(state.guild_id)

        result = await asyncio.to_thread(
            downloader.download,
            audio["url"]
        )

        if not result.get("success"):
            print(f"Download failed: {result.get('error')}")
            return False

        audio.update(result)

        return True

async def finish_song(voice, audio, state, error):
    '''Handles completed playback, deletes the audio file, and advances the queue'''
    async with state.playback_lock:

        current_song = state.current_song

        if current_song is audio:
            current_song = state.current_song

        # Give FFmpeg time to release the file
        if error:
            print(f"Playback error: {error}")
            await delete_audio(audio)

        elif state.repeat == RepeatMode.REPEAT:
            state.music_queue.appendleft(audio)

        elif state.repeat == RepeatMode.LOOP:

            total_songs = len(state.music_queue) + 1

            if total_songs > state.loop_cache_limit:
                await delete_audio(audio)
                audio["path"] = None

            state.music_queue.append(audio)

        else:  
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

async def prefetch_next(state):
    '''Downloads next song to reduce delays'''
    if not state.music_queue:
        return

    audio = state.music_queue[0]

    if audio.get("path"):
        return

    if await ensure_downloaded(audio, state):
        print(f"Prefetched: {audio['title']}")


# Clears the guild's queue and deletes prefetched audio files
async def clear_music_queue(state):
    '''Clears song queue and deletes prefetched songs'''
    async with state.playback_lock:
        async with state.download_lock:

            count = len(state.music_queue)

            for song in state.music_queue:
                path = song.get("path")

                if path and os.path.exists(path):
                    delete_audio(song)

            state.music_queue.clear()

            return count

def delete_audio(audio):
    '''Deletes audio and handles errors'''
    try:
        os.remove(audio["path"])  
        print(f"Deleted: {audio['title']}")

    except FileNotFoundError:
        print("Audio file already deleted")

    except OSError as e:
        print(f"Failed to delete audio: {e}")
