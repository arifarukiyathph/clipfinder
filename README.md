# Clip Finder

Clip Finder is an AI-powered web app that finds the most engaging, "hook-worthy" moments in a video. Upload a video, and the app transcribes the speech, analyses it with Google Gemini, and shows short clips you can preview and download.

## Features

- Upload a video (mp4, mov, avi, mkv, webm) and get an automatic transcript using Whisper
- AI hook detection with Google Gemini, working through the transcript in 35-second chunks
- Optional category selection (Education, Fashion, Food, Real Estate, or your own custom category) to tailor the results
- Each detected clip shows its hook type, timestamp, description and transcript text
- Preview every clip in the app and download it as an MP4
- Search the transcript by keyword, then preview or download the matching moment

## Tech Stack

- Python
- Streamlit (web interface)
- OpenAI Whisper (speech-to-text)
- Google Gemini API (hook detection)
- FFmpeg (audio reading and clip cutting)

## How to Run

1. Install Python 3.10 or newer, and install FFmpeg (it must be available on your PATH).

2. Install the libraries:

        pip install -r requirements.txt

3. Create a file named .env in the project folder and add your Gemini API key:

        GEMINI_API_KEY=your_key_here

4. Start the app:

        streamlit run app.py

5. Upload a video, choose a category if you like, and click "Detect Clip".

## Note

Never share your .env file or your API key. The .env file is not included in this repository.
