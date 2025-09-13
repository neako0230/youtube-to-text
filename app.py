
import streamlit as st
import yt_dlp
import whisper
import translators as ts
import os
import logging

# Setup basic logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Use Streamlit's caching to load the model only once.
@st.cache_resource
def load_whisper_model():
    """Loads the Whisper model and caches it."""
    logging.info("Loading Whisper model...")
    model = whisper.load_model("base")
    logging.info("Whisper model loaded.")
    return model

def download_youtube_audio(url):
    """
    Downloads audio from a YouTube URL using yt-dlp.
    Returns the path to the downloaded audio file or None on failure.
    """
    output_template = 'temp_audio.%(ext)s'
    final_filepath = 'temp_audio.mp3'
    
    # Clean up old temp files if they exist
    if os.path.exists(final_filepath):
        os.remove(final_filepath)

    ydl_opts = {
        'format': 'bestaudio/best',
        'outtmpl': output_template,
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }],
        'logger': logging.getLogger(),
        'noplaylist': True, # Ensure we only download a single video
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            logging.info(f"Starting download for URL: {url}")
            ydl.download([url])
        
        if os.path.exists(final_filepath) and os.path.getsize(final_filepath) > 0:
            logging.info(f"Successfully downloaded and converted audio to {final_filepath}")
            return final_filepath
        else:
            logging.error("Download failed. The output file was not created or is empty.")
            st.error("音訊下載或轉檔失敗。這通常是因為缺少 FFmpeg。請確認您已安裝 FFmpeg 並將其加入系統 PATH 環境變數中。")
            return None
            
    except yt_dlp.utils.DownloadError as e:
        logging.error(f"yt-dlp download error: {e}")
        st.error(f"下載 YouTube 影片時發生錯誤：{e}")
        return None
    except Exception as e:
        logging.error(f"An unexpected error occurred during download: {e}")
        st.error(f"下載過程中發生未知錯誤：{e}")
        return None

def transcribe_audio(model, file_path):
    """
    Transcribes an audio file using the provided Whisper model.
    Returns the transcribed text or None on failure.
    """
    if not file_path or not os.path.exists(file_path):
        logging.error(f"Transcription failed: File not found at {file_path}")
        return None
        
    try:
        logging.info(f"Starting transcription for file: {file_path}")
        result = model.transcribe(file_path, fp16=False) # Set fp16=False for better CPU compatibility
        logging.info("Transcription finished.")
        return result["text"]
    except Exception as e:
        logging.error(f"An error occurred during transcription: {e}")
        st.error(f"語音轉文字過程中發生錯誤：{e}")
        return None

def translate_text(text):
    """
    Translates a long text by splitting it into chunks.
    Returns the translated text or None on failure.
    """
    if not text:
        return ""
        
    try:
        logging.info("Starting translation...")
        # Split text into chunks of 4000 characters to avoid API limits
        chunks = [text[i:i+4000] for i in range(0, len(text), 4000)]
        translated_chunks = []
        for chunk in chunks:
            # Using 'google' translator as it's generally reliable
            translated_chunk = ts.translate_text(chunk, translator='google', to_language='zh-TW')
            translated_chunks.append(translated_chunk)
        
        full_translation = "".join(translated_chunks)
        logging.info("Translation finished.")
        return full_translation
    except Exception as e:
        logging.error(f"An error occurred during translation: {e}")
        st.error(f"翻譯過程中發生錯誤：{e}")
        return None

# --- Streamlit App UI ---

st.title("影音翻譯工具")

# Load the model once
model = load_whisper_model()

source = st.radio("請選擇來源：", ("YouTube 影片網址", "上傳音訊檔案"), horizontal=True)

if source == "YouTube 影片網址":
    youtube_url = st.text_input("請輸入 YouTube 影片網址：")
    if st.button("開始翻譯", key="youtube_translate"):
        if youtube_url and model:
            audio_file_path = None
            try:
                with st.spinner("正在下載並轉檔 YouTube 音訊..."):
                    audio_file_path = download_youtube_audio(youtube_url)
                
                if audio_file_path:
                    with st.spinner("正在進行語音轉文字..."):
                        transcribed_text = transcribe_audio(model, audio_file_path)
                    
                    if transcribed_text is not None:
                        with st.spinner("正在翻譯文字..."):
                            translated_text = translate_text(transcribed_text)
                        
                        st.subheader("原始轉錄文字：")
                        st.text_area(" ", transcribed_text, height=150)

                        if translated_text is not None:
                            st.subheader("繁體中文翻譯結果：")
                            st.text_area(" ", translated_text, height=150)
                            st.download_button(
                                label="下載翻譯結果",
                                data=translated_text.encode('utf-8'),
                                file_name="translation.txt",
                                mime="text/plain"
                            )
                        else:
                            st.error("文字翻譯失敗。")
                    else:
                        st.error("語音轉文字失敗，無法取得轉錄內容。")
            finally:
                # Clean up the temporary audio file
                if audio_file_path and os.path.exists(audio_file_path):
                    os.remove(audio_file_path)
        else:
            st.warning("請輸入有效的 YouTube 影片網址。")

elif source == "上傳音訊檔案":
    uploaded_file = st.file_uploader("請選擇要上傳的音訊檔案", type=["mp3", "wav", "m4a", "mp4"])
    if st.button("開始翻譯", key="upload_translate"):
        if uploaded_file is not None and model:
            temp_upload_path = None
            try:
                # Save uploaded file to a temporary location
                temp_upload_path = f"temp_upload_{uploaded_file.name}"
                with open(temp_upload_path, "wb") as f:
                    f.write(uploaded_file.getbuffer())
                
                with st.spinner("正在進行語音轉文字..."):
                    transcribed_text = transcribe_audio(model, temp_upload_path)
                
                if transcribed_text is not None:
                    with st.spinner("正在翻譯文字..."):
                        translated_text = translate_text(transcribed_text)
                    
                    st.subheader("原始轉錄文字：")
                    st.text_area(" ", transcribed_text, height=150)

                    if translated_text is not None:
                        st.subheader("繁體中文翻譯結果：")
                        st.text_area(" ", translated_text, height=150)
                        st.download_button(
                            label="下載翻譯結果",
                            data=translated_text.encode('utf-8'),
                            file_name="translation.txt",
                            mime="text/plain"
                        )
                    else:
                        st.error("文字翻譯失敗。")
                else:
                    st.error("語音轉文字失敗，無法取得轉錄內容。")
            finally:
                # Clean up the temporary uploaded file
                if temp_upload_path and os.path.exists(temp_upload_path):
                    os.remove(temp_upload_path)
        else:
            st.warning("請上傳音訊檔案。")
