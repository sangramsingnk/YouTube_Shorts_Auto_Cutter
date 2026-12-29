# YouTube Shorts Auto Video Cutter

A local Python + FFmpeg tool for turning your own long videos into consecutive,
ready-to-upload vertical Shorts, Reels or TikTok clips.

## Features

- Exactly 57 seconds per full clip (1,710 video frames at 30 fps).
- First 0.3 seconds (9 frames) show the opening thumbnail.
- Opening images rotate in natural filename order: image1, image2, image10...
- Default 4K vertical 2160 × 3840 (9:16); optional 1080 × 1920.
- Center-crops footage and images to fill the screen without black bars.
- Preserves the first original audio track, when present.
- H.264 video, AAC audio when present, MP4 container.
- On macOS, tries VideoToolbox hardware encoding, then software encoding.
- Verified files are skipped on restart. Failed encodes do not replace them.
- Full remaining clips are generated sequentially; any source tail shorter than
  57 seconds is not exported.
- No Google login, YouTube API, Internet connection or third-party Python
  libraries are needed to create the videos.

## Project structure

    YouTube_Shorts_Auto_Cutter/
    ├── video_cutter.py      # The only Python script you need
    ├── README.md            # This guide
    ├── requirements.txt    # Documents that no pip packages are needed
    ├── .gitignore          # Keeps private media and generated files out of Git
    ├── input/
    │   └── .gitkeep
    ├── images/
    │   └── .gitkeep
    └── output/
        └── .gitkeep

The original ZIP's old scripts, local virtual environment, Mac metadata,
and personal photos are deliberately not included. Copy your own media locally.

## 1. Install on macOS (one time only)

Open Terminal. Verify Homebrew, Python 3 and FFmpeg:

    brew --version
    python3 --version
    ffmpeg -version
    ffprobe -version

If Homebrew is not installed, follow https://brew.sh/ first. If Python 3
or FFmpeg is missing, install them:

    brew install python ffmpeg

Python 3.9 or newer is required. No pip or virtual environment is needed.
Do not install OpenCV or NumPy for this version.

## 2. Open the project

Download and extract the ZIP. If your extracted folder is inside Downloads:

    cd ~/Downloads/YouTube_Shorts_Auto_Cutter

If it is on your SanDisk drive instead, adapt the path:

    cd "/Volumes/SanDisk/YouTube_Shorts_Auto_Cutter"

Confirm the folder contains the script:

    ls -la

## 3. Add your video and thumbnails

Copy exactly one source file, for example Ayodhya.mp4, inside input/.
Copy your own vertical PNG or JPG thumbnail images inside images/. These
may be the Ayodhya1.png and Ayodhya2.png from the original ZIP.

    input/
        Ayodhya.mp4
    images/
        Ayodhya1.png
        Ayodhya2.png

Supported video extensions: MP4, MOV, MKV, M4V, WebM, AVI.
Supported image extensions: PNG, JPG, JPEG, WebP, BMP, TIFF and TIF.
FFmpeg must be able to decode the actual files.

Use actual 9:16 images for best results. Wider images and source clips are
center-cropped; subjects at the edges may be cut off. The tool does not
perform face tracking or smart reframing. Hidden AppleDouble files and
.DS_Store are ignored.

## 4. Preview your project (no files are encoded)

    python3 video_cutter.py --prefix Ayodhya_Trip --preview

The script displays the video length, number of complete clips, resolution,
first thumbnail assignments and final remainder.

## 5. Generate one test Short

    python3 video_cutter.py --prefix Ayodhya_Trip --limit 1

Open the result from Finder or with:

    open output/Ayodhya_Trip_001.mp4

Check the framing, opening image, sound, and 57-second duration.
The first 0.3 seconds replace the first nine frames of the source segment;
the original audio continues unchanged in timing. This is not a 57.3-second
video.

## 6. Create all remaining clips

    python3 video_cutter.py --prefix Ayodhya_Trip

The first verified video is skipped, and all remaining videos are created,
e.g.:

    output/
        Ayodhya_Trip_001.mp4
        Ayodhya_Trip_002.mp4
        Ayodhya_Trip_003.mp4
        ...

Thumbnail assignment example with two images:

    Clip 001 -> Ayodhya1.png
    Clip 002 -> Ayodhya2.png
    Clip 003 -> Ayodhya1.png
    Clip 004 -> Ayodhya2.png

## 7. Pause and resume

Press Ctrl+C in Terminal to stop. Rerun exactly the same command:

    python3 video_cutter.py --prefix Ayodhya_Trip

A complete file with validated H.264, resolution, frame rate, frame count
and duration is skipped; an incomplete or invalid one is regenerated.
If encoding an image fails, the script stops at that clip. Repair the image
under its original filename and rerun. Already created clips do not change.

The hidden project manifest in output/ records the source's name, file size
and modification time, thumbnail filenames/order, resolution and timing
settings. Keep it with your outputs. Adding/removing/reordering thumbnails
or changing the source file requires a new output folder or prefix. You can
replace a damaged image under the same name without changing the order.
This manifest is a safety check, not a cryptographic media fingerprint.

Do not run two copies of the tool on the same output folder and prefix
at the same time. It does not import outputs from the old script automatically.

## 8. Other trips or different videos

Choose another video explicitly (use quotes around paths with spaces) and
use a different prefix and, preferably, output folder:

    python3 video_cutter.py --video "input/Denmark.mp4" --prefix Denmark_Trip --output "output/Denmark"

For faster, smaller 1080p Shorts:

    python3 video_cutter.py --video "input/Denmark.mp4" --prefix Denmark_HD --resolution 1080p --output "output/Denmark_HD"

To force software encoding if your Mac hardware encoder has an issue:

    python3 video_cutter.py --prefix Ayodhya_Trip --encoder software

The preview and test should use the same video, prefix, output and resolution
as the full run. See all settings:

    python3 video_cutter.py --help

## 9. Verify an exported file

    ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,width,height,avg_frame_rate,nb_frames,duration -of default=nw=1 output/Ayodhya_Trip_001.mp4

Expected values at the default resolution:

    codec_name=h264
    width=2160
    height=3840
    avg_frame_rate=30/1
    duration=57.000000
    nb_frames=1710

The script performs metadata checks but cannot guarantee the entire file is
visually perfect. Review representative clips: fixed center-cropping and
static source scenes are intentional possibilities. The older OpenCV
freeze heuristic was removed because it could reject valid static footage.

## 10. Clip count and storage

    number of complete clips = floor(source duration in seconds / 57)

| Source length | Full 57-second clips | Unused tail |
| --- | ---: | ---: |
| 10 minutes | 10 | 30 seconds |
| 1 hour | 63 | 9 seconds |
| 2 hours | 126 | 18 seconds |
| 10 hours | 631 | 33 seconds |

Actual file sizes depend on source complexity and encoder. At the target
35 Mb/s hardware video bitrate, one 57-second clip is roughly 250 MB plus
audio/container overhead. Hundreds of 4K clips may need over 100 GB of free
storage. Check free space before a large run.

## 11. Optional: upload the code to your own GitHub repository

This is a local video creator, not an automatic YouTube uploader. A GitHub
repository stores code; running the generator remains a local Terminal task.

### Using Git from Terminal (recommended)

Create an empty repository in your GitHub account, for example
youtube-shorts-auto-cutter (do not initialize it with another README if
you plan to push this existing README). From this project folder:

    git init
    git add .
    git status --short

Review the staged list. It should include video_cutter.py, README.md,
requirements.txt, .gitignore and the three .gitkeep files, but no personal
video, image or output files. If Git asks for your name/email, configure
your own Git identity before committing.

    git commit -m "Initial YouTube Shorts video cutter"
    git branch -M main
    git remote add origin https://github.com/YOUR_USERNAME/youtube-shorts-auto-cutter.git
    git push -u origin main

Replace YOUR_USERNAME and the repository name with your real values.
Authenticate using your normal GitHub authentication method when requested.
Do not put login credentials in any project file.

### Browser-only alternative

Create an empty repository on github.com. Open its file upload interface
and drag in the project contents (not the ZIP itself). Include the hidden
.gitignore file; on Mac, Cmd+Shift+. shows hidden files in Finder.
Upload only the code, README, requirements, ignore file and empty-folder
placeholders. Review the upload list, then commit. Do not select private
video or generated output folders containing media.

## YouTube thumbnail note

The image is embedded in the opening video frames. This does not set the
thumbnail metadata on YouTube. When uploading a Short, manually choose an
available frame from the opening section if your YouTube upload interface
supports that option. The platform controls cover selection and display.

## Troubleshooting

- **python3: command not found:** install Python via Homebrew.
- **ffmpeg/ffprobe missing:** run brew install ffmpeg.
- **Put exactly one video in input/:** add one source or use --video PATH.
- **No supported images:** add PNG or JPG thumbnails to images/.
- **Encoding failure:** read the FFmpeg error. Repair the source/image,
  check disk space, or try --encoder software.
- **Source or settings changed:** choose a new prefix/output folder.
- **Unexpected crop:** use vertical source files or prepare images in 9:16.
