'''Stores Server ID, and songs'''
import asyncio
from collections import deque

guild_states = {}

class GuildMusicState:
    '''Stores server ID and song queue, current song, and locks to prevent race conditions'''
    def __init__(self, guild_id):
        self.guild_id = guild_id
        self.music_queue = deque()
        self.current_song = None
        self.download_lock = asyncio.Lock()
        self.playback_lock = asyncio.Lock()

def get_guild_state(guild_id):
    '''Returns guild id'''
    if guild_id not in guild_states:
        guild_states[guild_id] = GuildMusicState(guild_id)

    return guild_states[guild_id]
