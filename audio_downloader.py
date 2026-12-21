import yt_dlp
from yt_dlp.utils import DownloadError, sanitize_filename
import os
from urllib.parse import urlparse, parse_qs

# Will need to replace the default_path with a user-defined path pulled from GUI
class AudioDownload:
    # Note: default_path will generate a download folder within the project folder if
    # the path is not specified in parameters of download command
    def __init__(self, default_path="downloads"):
        self.default_path = os.path.dirname(os.path.abspath(__file__))
        if not os.path.isabs(default_path):
            self.default_path = os.path.join(self.default_path, default_path)
        else:
            self.default_path = default_path
        self.is_playlist_mode = False
        self.progress_callback = None
        self.failed_videos = []
        
    def get_playlist(self, url):
        playlist_id = parse_qs(
            urlparse(url).query
        ).get("list", [""])[0]

        is_radio = playlist_id.startswith("RD")

        # Normalize regular playlist URLs
        if playlist_id and not is_radio:
            url = f"https://www.youtube.com/playlist?list={playlist_id}"

        options = {
            "extract_flat": "in_playlist",
            "skip_download": True,
            "noplaylist": False,
            "quiet": True,
            "verbose": True,
            "lazy_playlist": True,
            "playlistened": 50
        }

        # Limit radio mixes only
        if is_radio:
            options["playlistend"] = 50

        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=False)

            print(f"Playlist URL: {url}")
            print(f"Extraction type: {info.get('_type')}")
            print(f"Title: {info.get('title')}")

            songs = []

            for entry in info.get("entries", []):
                if not entry or not entry.get("id"):
                    continue

                songs.append({
                    "title": entry.get("title", "Unknown"),
                    "url": f"https://www.youtube.com/watch?v={entry['id']}",
                    "path": None
                })

            print(f"Returning {len(songs)} songs")

            return songs

    

# ------------------DOWNLOAD METHODS---------------------------------------------------
    def download(self, url, save_path=None):
        """
        Master download method, determines if url should be handled as a playlist
        or a single video download then adjusts the YouTube Downloader options depending on the set mode.
        """

        # Removes playlist from url
        if '&list=' in url:
            url = url.split('&list=', 1)[0]
            self.is_playlist_mode = False

        # If I want to readd playlist functionality
        #self.is_playlist_mode = 'list=' in url

        target_path = save_path or self.default_path

        # Visual for downloads failed or skipped to show user
        self.failed_videos = []
        
        # --- NEW: Just-In-Time Folder Creation ---
        try:
            os.makedirs(target_path, exist_ok=True)
        except PermissionError as e:
            return {"success": False, "error": f"Folder access denied: {e}"}

        quality = "audio"
        selected_format = "bestaudio/best"
        output_ext = "mp3" if quality.lower() == "audio" else "mkv"


        # Shared ydl_opts by both single video and playlists
        ydl_opts: dict = {
            'format': selected_format,
            'progress_hooks': [self.my_progress_hook],
            'postprocessor_hooks': [self.ffmpeg_hook],
            'no_warnings': True, # Suppresses the JS runtime warning
            'quiet': True,
            'logger': self,
        }

        # Mode specific settings
        if self.is_playlist_mode:
            ydl_opts.update({
                'outtmpl': os.path.join(target_path, '%(playlist_title)s', '%(title)s.%(ext)s'),
                'noplaylist': False,
                'ignoreerrors': True,  # Skip deleted/private videos in playlists
                'noprogress': True,    # Hides the default yt-dlp console spam for playlists
            })
        else:
            # Single Video download settings
            ydl_opts.update({
                'outtmpl': os.path.join(target_path, '%(title)s.%(ext)s'),
                'noplaylist': True,
            })

        # Portion for Audio only to make post-processor output mp3/m4a
        if quality.lower() == "audio":
            ydl_opts['postprocessors'] = [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }]


        return self._run_download(url, ydl_opts)
    
    # Capture failed videos
    def error(self, msg):
        self.failed_videos.append(msg)

    # Other methods for yt-dlp per video failures - we are not using currently but need for function
    def warning(self, msg):
        pass

    def debug(self, msg):
        pass


    def _run_download(self, url, ydl_opts):
        """
        Checks URL to make sure it's a YouTube video/playlist then runs the YDL download function.
        """
        if not url.startswith("ytsearch1:") and not self.is_youtube_url(url):
            return {
                "success": False,
                "error": "Invalid YouTube URL"
            }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)

                # Incase address was a top result on yt
                if "entries" in info:
                    info = next(
                        (entry for entry in info["entries"] if entry),
                        None
                    )

                    if info is None:
                        raise ValueError("No search results found")

                file_path = ydl.prepare_filename(info)
                file_path = os.path.splitext(file_path)[0] + ".mp3"

                return {
                    "success": True,
                    "title": info["title"],
                    "path": file_path,
                    "failed": self.failed_videos
                }
                
        except DownloadError as e:
            self.failed_videos.append(str(e))
            return {"success": False, "error": f"Download failed: {e}", "failed": self.failed_videos}

        except Exception as e:
            return {"success": False, "error": f"Unexpected system error: {e}", "failed": self.failed_videos}


# ------------------HELPER METHODS--------------------------------------------------------#
    @staticmethod
    def is_youtube_url(url):
        """
        This function checks if the input URL is a YouTube video/Playlist URL, so that app functionality
        is limited to just YouTube content.
        :return: True if url == youtube.com or youtu.be url
        """
        try:
            parsed = urlparse(url)
            domain = parsed.netloc.lower()
            return domain.endswith('youtube.com') or domain == 'youtu.be'
        except Exception:
            return False


    def my_progress_hook(self, d):
        """
        This function will be called by yt-dlp during download.
        'd' is a dictionary which contains the current download status.
        """
        info = d.get('info_dict', {})

        if d['status'] == 'downloading':
            percent = d.get('_percent_str','0%').strip()
            speed = d.get('_speed_str', 'N/A')
            eta = d.get('_eta_str', 'N/A')

            if self.is_playlist_mode:
                current_idx = info.get('playlist_index') or d.get('playlist_index') or 1
                total_videos = info.get('playlist_count') or info.get('n_entries') or d.get('playlist_count')

                if not total_videos:
                    total_videos = '?'

                print("HOOK FIRED: ", current_idx, total_videos)

                if self.progress_callback:
                    self.progress_callback(current_idx, total_videos)

                print(f"[Playlist] Video {current_idx}/{total_videos} | Progress: {percent} | Speed: {speed} | ETA {eta}", end="\r", flush=True)
            else:
                print(f"Downloading: {percent} | Speed: {speed} | ETA {eta}", end="\r")
        elif d['status'] == 'finished':
            if self.is_playlist_mode:
                print(f"\nFinished Video {d.get('playlist_index', '?')}. Beginning Postprocessing...")
            else:
                print("\nDownload Complete! Beginning Postprocessing...")

    def ffmpeg_hook(self, d):
        """
        Progress hooks to track the FFmpeg merging process to prevent UI freezing
        and provide status updates post-download.
        """
        if d['status'] == 'started':
            print("[System] FFmpeg merging audio/video streams.")
        elif d['status'] == 'finished':
            print("[System] Merge complete! File has been saved.")
# ---------------------------------------------------------------------------------------------
if __name__ == "__main__":
    downloader = AudioDownload()
    # The following is just for backend testing
    print("--- YT-DLP Console Testing ---")
    # Prompt the user for a URL
    test_url = input("Enter a YouTube URL to test: ").strip()


    # Hardcoded download location
    success = downloader.download(url=test_url, save_path="C:\\Users\\zachm\\.vscode\\Python\\downloads")

    # Check the final status
    if success.get("success"):
        print("\nDownload completed successfully!")
    else:
        print(f"\nDownload failed: {success.get('error')} \nCheck the error messages above.")