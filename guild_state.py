'''Stores Server ID, and songs'''
import asyncio
from collections import deque
from enum import Enum

guild_states = {}

class RepeatMode(Enum):
    OFF = 0
    REPEAT = 1
    LOOP = 2

class GuildMusicState:
    '''Stores server ID and song queue, current song, and locks to prevent race conditions'''
    def __init__(self, guild_id):
        self.guild_id = guild_id
        self.music_queue = deque()
        self.current_song = None
        self.repeat = RepeatMode.OFF
        self.loop_cache_limit = 50
        self.download_lock = asyncio.Lock()
        self.playback_lock = asyncio.Lock()

def get_guild_state(guild_id):
    '''Returns guild id'''
    if guild_id not in guild_states:
        guild_states[guild_id] = GuildMusicState(guild_id)

    return guild_states[guild_id]
