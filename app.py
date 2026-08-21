from flask import Flask, request, jsonify, send_file
from flask_cors import CORS

import yt_dlp
import tempfile
import os
import uuid
import re

# ==========================================================
# FLASK APP
# ==========================================================

app = Flask(__name__)
CORS(app)

# ==========================================================
# TEMP DIRECTORY
# ==========================================================

TEMP_DIR = tempfile.gettempdir()

# Stores user sessions temporarily
video_cache = {}

# ==========================================================
# HELPERS
# ==========================================================

def safe_filename(name):
    """
    Remove invalid filename characters.
    """

    return re.sub(r'[<>:"/\\|?*]', "", name).strip()


def create_video_id():
    """
    Generate a unique video id.
    """

    return str(uuid.uuid4())


# ==========================================================
# YT-DLP OPTIONS
# ==========================================================

def base_options():

    return {

        "quiet": True,

        "no_warnings": True,

        "socket_timeout": 30,

        "retries": 3,

        "fragment_retries": 3,

        "geo_bypass": True,

        "nocheckcertificate": True,

        "http_headers": {

            "User-Agent": (
                "Mozilla/5.0 "
                "(Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 "
                "(KHTML, like Gecko) "
                "Chrome/138.0 Safari/537.36"
            )

        }

    }


# ==========================================================
# DOWNLOAD OPTIONS
# ==========================================================

def video_options(output):

    options = base_options()

    options.update({

        "format": "best",

        "outtmpl": output

    })

    return options


def audio_options(output):

    options = base_options()

    options.update({

        "format": "bestaudio/best",

        "outtmpl": output,

        "postprocessors": [

            {

                "key": "FFmpegExtractAudio",

                "preferredcodec": "mp3",

                "preferredquality": "192"

            }

        ]

    })

    return options
# ==========================================================
# PROCESS VIDEO
# ==========================================================

@app.route("/process-video", methods=["POST"])
def process_video():

    data = request.get_json()

    if not data or "url" not in data:

        return jsonify({

            "success": False,

            "error": "Please provide a video URL."

        }), 400

    video_url = data["url"].strip()

    if not video_url:

        return jsonify({

            "success": False,

            "error": "Video URL cannot be empty."

        }), 400

    options = base_options()

    try:

        with yt_dlp.YoutubeDL(options) as ydl:

            info = ydl.extract_info(video_url, download=False)

        if not info:

            return jsonify({

                "success": False,

                "error": "Unable to extract video information."

            }), 400

        video_id = create_video_id()

        title = safe_filename(

            info.get("title", "video")

        )

        thumbnail = info.get("thumbnail", "")

        duration = info.get("duration", 0)

        uploader = (

            info.get("uploader")

            or

            info.get("channel")

            or

            "Unknown"

        )

        video_cache[video_id] = {

            "url": video_url,

            "title": title

        }

        return jsonify({

            "success": True,

            "video_id": video_id,

            "title": title,

            "thumbnail": thumbnail,

            "duration": duration,

            "uploader": uploader

        })

    except yt_dlp.utils.DownloadError as e:

        return jsonify({

            "success": False,

            "error": str(e)

        }), 400

    except Exception as e:

        return jsonify({

            "success": False,

            "error": str(e)

        }), 500
    # ==========================================================
# DOWNLOAD
# ==========================================================

def download_media(video_id, audio=False):

    video = video_cache.get(video_id)

    if not video:

        return jsonify({

            "success": False,

            "error": "Video session expired."

        }), 404

    if audio:

        output = os.path.join(

            TEMP_DIR,

            f"{video_id}.%(ext)s"

        )

        options = audio_options(output)

    else:

        output = os.path.join(

            TEMP_DIR,

            f"{video_id}.%(ext)s"

        )

        options = video_options(output)

    try:

        with yt_dlp.YoutubeDL(options) as ydl:

            info = ydl.extract_info(

                video["url"],

                download=True

            )

            filename = ydl.prepare_filename(info)

        if audio:

            filename = os.path.splitext(filename)[0] + ".mp3"

        if not os.path.exists(filename):

            return jsonify({

                "success": False,

                "error": "Download failed."

            }), 500

        extension = ".mp3" if audio else ".mp4"

        download_name = safe_filename(

            video["title"]

        ) + extension

        response = send_file(

            filename,

            as_attachment=True,

            download_name=download_name

        )

        @response.call_on_close
        def cleanup():

            try:

                if os.path.exists(filename):

                    os.remove(filename)

            except Exception:

                pass

        return response

    except Exception as e:

        return jsonify({

            "success": False,

            "error": str(e)

        }), 500


# ==========================================================
# ROUTES
# ==========================================================

@app.route("/download/video/<video_id>")
def download_video(video_id):

    return download_media(video_id)


@app.route("/download/hd/<video_id>")
def download_hd(video_id):

    # Same as best quality in this simple version
    return download_media(video_id)


@app.route("/download/mp3/<video_id>")
def download_mp3(video_id):

    return download_media(video_id, audio=True)


# ==========================================================
# RUN APP
# ==========================================================

if __name__ == "__main__":

    app.run(

        host="0.0.0.0",

        port=5000,

        debug=True

    )