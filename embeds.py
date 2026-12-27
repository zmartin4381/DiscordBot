'''Creates embeded displays for current song'''
import discord

# Creates Standardized Embededs
def create_song_embed(
    audio,
    title="Now Playing",
    status=None,
    songs_queued=None
):
    '''Creates a Embedded output containing title, url, duration'''
    embed = discord.Embed(
        title=title,
        description=(
            f"[{audio['title']}]({audio['url']})"
            if audio["url"].startswith(("https://", "http://"))
            else audio["title"]
        ),
        color=discord.Color.blue()
    )

    embed.add_field(
        name="Duration",
        value=format_duration(audio.get("duration")),
        inline=True
    )

    if status is not None:
        embed.add_field(
            name="Status",
            value=status,
            inline=True
        )

    if songs_queued is not None:
        embed.add_field(
            name="Songs Queued",
            value=str(songs_queued),
            inline=True
        )

    if audio.get("thumbnail"):
        embed.set_thumbnail(url=audio["thumbnail"])

    return embed

def format_duration(seconds):
    '''Formats duration of song'''
    if seconds is None:
        return "Unknown"

    hours, remainder = divmod(int(seconds), 3600)
    minutes, seconds = divmod(remainder, 60)

    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"

    return f"{minutes}:{seconds:02d}"
