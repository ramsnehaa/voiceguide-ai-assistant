"""
Voice Assistant for Blind Users — Interactive Step-by-Step Guide

Features:
- Voice input via Whisper
- RAG-based responses from knowledge base
- Step-by-step guidance with voice commands
- Text-to-speech output

Run: streamlit run app.py
"""

import io
import os
import re
import tempfile
import time

import google.generativeai as genai
import numpy as np
import pygame
import scipy.signal as signal
import sounddevice as sd
import streamlit as st
import whisper
from dotenv import load_dotenv
from gtts import gTTS
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS

from rag.query import ask_question

# Audio & Speech Functions


WHISPER_RATE = 16000
INPUT_DEVICE = 15
DEVICE_RATE = int(sd.query_devices(INPUT_DEVICE)["default_samplerate"])


def record_audio(duration_seconds: float) -> np.ndarray:
    """Record audio from microphone and resample to 16kHz for Whisper."""
    print(f"[audio] Recording {duration_seconds}s from device {INPUT_DEVICE} at {DEVICE_RATE} Hz")
    
    num_samples = int(DEVICE_RATE * duration_seconds)
    audio = sd.rec(num_samples, samplerate=DEVICE_RATE, channels=1, dtype="float32", device=INPUT_DEVICE)
    sd.wait()
    
    audio = audio.flatten()
    max_amp = float(np.max(np.abs(audio)))
    rms = float(np.sqrt(np.mean(audio ** 2)))
    print(f"[audio] Recorded {len(audio)} samples, max={max_amp:.4f}, rms={rms:.4f}")
    
    # Resample to 16kHz
    if DEVICE_RATE != WHISPER_RATE:
        num_samples_16k = int(len(audio) * WHISPER_RATE / DEVICE_RATE)
        audio = signal.resample(audio, num_samples_16k)
        print(f"[audio] Resampled to {WHISPER_RATE} Hz ({len(audio)} samples)")
    
    return audio


def transcribe_audio(audio_array: np.ndarray, whisper_model) -> str:
    """Transcribe audio using Whisper."""
    try:
        print(f"[whisper] Transcribing {len(audio_array)} samples")
        result = whisper_model.transcribe(audio_array, fp16=False, language="en", condition_on_previous_text=False)
        text = result["text"].strip()
        print(f"[whisper] Result: '{text}'")
        return text
    except Exception as e:
        print(f"[whisper] Error: {e}")
        return ""


def speak(text: str) -> None:
    """Convert text to speech and play it."""
    try:
        tts = gTTS(text=text, lang="en")
        buf = io.BytesIO()
        tts.write_to_fp(buf)
        buf.seek(0)
        
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
            tmp.write(buf.read())
            tmp_path = tmp.name
        
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        
        pygame.mixer.music.load(tmp_path)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            pygame.time.wait(50)
        
        pygame.mixer.music.unload()
        os.unlink(tmp_path)
    except Exception as e:
        print(f"[speech] Error: {e}")


# Constants

SYSTEM_INSTRUCTION = (
    "You are a helpful assistant for blind beginners. "
    "CRITICAL RULES:\n"
    "1. FIRST LINE must ALWAYS state the prerequisite.\n"
    "2. Then provide step-by-step instructions.\n"
    "3. Each step on a NEW LINE.\n"
    "4. Each step is ONE short sentence with ONE action.\n"
    "5. Use simple words only.\n"
)

FALLBACK_ANSWER = "Sorry, I could not generate a response. Please try again."
GREETING = "Hello, I am your assistant. How can I help you?"
STOP_WORDS = {"stop", "exit", "quit", "goodbye", "bye"}

# States
S_GREET      = "greet"
S_LISTEN     = "listen"
S_TRANSCRIBE = "transcribe"
S_THINK      = "think"
S_SPEAK_STEP = "speak_step"
S_STOPPED    = "stopped"

# Init

def init_state():
    defaults = {
        "state": S_GREET,
        "history": [],
        "raw_audio": None,
        "transcript": "",
        "error": None,
        "steps": [],           # list of step strings
        "current_step": 0,     # index into steps
        "in_guide": False,     # True when actively guiding through steps
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

def load_models():
    if st.session_state.get("ready"):
        return

    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        st.error("GEMINI_API_KEY not set. Add it to .env and restart.")
        st.stop()

    with st.spinner("Loading models…"):
        print("[init] Loading embeddings")
        embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")

        print("[init] Loading FAISS index")
        try:
            index = FAISS.load_local(
                "faiss_index", embeddings, allow_dangerous_deserialization=True
            )
        except Exception as e:
            st.error(f"FAISS index not found: {e}")
            st.stop()

        print("[init] Configuring Gemini")
        genai.configure(api_key=api_key)
        
        print("[init] Listing available models...")
        available_models = []
        try:
            for m in genai.list_models():
                if 'generateContent' in m.supported_generation_methods:
                    available_models.append(m.name)
                    print(f"[init]   - {m.name}")
        except Exception as e:
            print(f"[init] Could not list models: {e}")
        
        if not available_models:
            st.error("No Gemini models available with your API key.")
            st.stop()
        
        # Try models in order of preference
        preferred_models = [
            'gemini-2.0-flash-lite',
            'gemini-2.0-flash', 
            'gemini-2.5-flash-lite',
            'gemini-2.5-flash',
            'gemini-flash-lite-latest',
            'gemini-flash-latest'
        ]
        
        model_name = None
        llm = None
        
        # Try preferred models first
        for preferred in preferred_models:
            full_name = f'models/{preferred}'
            if full_name in available_models:
                try:
                    print(f"[init] Trying model: {preferred}")
                    test_llm = genai.GenerativeModel(preferred)
                    test = test_llm.generate_content("Say OK")
                    print(f"[init] ✓ {preferred} works: {test.text}")
                    model_name = preferred
                    llm = test_llm
                    break
                except Exception as e:
                    print(f"[init] ✗ {preferred} failed: {str(e)[:100]}")
                    continue
        
        # If no preferred model works, try any available model
        if not llm:
            for model in available_models:
                try:
                    name = model.replace('models/', '')
                    print(f"[init] Trying fallback model: {name}")
                    test_llm = genai.GenerativeModel(name)
                    test = test_llm.generate_content("Say OK")
                    print(f"[init] ✓ {name} works: {test.text}")
                    model_name = name
                    llm = test_llm
                    break
                except Exception as e:
                    print(f"[init] ✗ {name} failed: {str(e)[:100]}")
                    continue
        
        if not llm:
            st.error("All Gemini models failed. Please check your API quota and try again later.")
            st.markdown("""
            **Quota Exceeded**: You've hit the free tier limit.
            
            **Solutions:**
            1. Wait 24 hours for quota reset
            2. Upgrade to paid tier at https://ai.google.dev/pricing
            3. Use a different API key
            """)
            st.stop()
        
        print(f"[init] Using model: {model_name}")

        print("[init] Loading Whisper")
        wmodel = whisper.load_model("base")
        print("[init] Ready")

    st.session_state.index  = index
    st.session_state.llm    = llm
    st.session_state.wmodel = wmodel
    st.session_state.ready  = True

# Helper: split response into steps

def split_into_steps(text: str) -> list[str]:
    """Split response into individual steps."""
    # Split by newlines first
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    
    steps = []
    for line in lines:
        # Remove numbering like "1.", "Step 1:", etc.
        line = re.sub(r'^\d+[\.\)]\s*', '', line)
        line = re.sub(r'^Step\s+\d+[\:\.\)]\s*', '', line, flags=re.IGNORECASE)
        line = line.strip()
        
        if line and len(line) > 5:  # ignore very short fragments
            steps.append(line)
    
    print(f"[steps] Split into {len(steps)} steps")
    return steps

# Fuzzy Matching & Command Detection

from difflib import SequenceMatcher

# Command synonym maps
DONE_COMMANDS = ['done', 'dun', 'don', 'next', 'continue', 'proceed', 'move on', 'go on']
REPEAT_COMMANDS = ['repeat', 'repeats', 'repeated', 'again', 'once more', 'say again', 'replay']
ABORT_COMMANDS = ['abort', 'a board', 'about', 'the board', 'a bot', 'cancel', 'stop guide', 'cancel guide', 'terminate']
CLOSE_COMMANDS = ['close assistant', 'close the assistant', 'shut down', 'shutdown']


def fuzzy_match(text: str, target: str, threshold: float = 0.75) -> bool:
    """Check if text fuzzy matches target with given threshold."""
    ratio = SequenceMatcher(None, text.lower(), target.lower()).ratio()
    return ratio >= threshold


def detect_command(text: str, command_list: list[str], threshold: float = 0.75) -> str | None:
    """
    Detect if any command from command_list is present in text.
    Uses exact match, fuzzy match, and embedded word detection.
    
    Args:
        text: The input text to search for commands
        command_list: List of command variations to match against
        threshold: Similarity threshold for fuzzy matching (default 0.75)
    
    Returns:
        The detected command string or None if no command found
    """
    text_lower = text.lower().strip()
    
    # Fast path: exact substring match
    for cmd in command_list:
        if cmd in text_lower:
            return cmd
    
    # Fuzzy match on full text
    for cmd in command_list:
        if fuzzy_match(text_lower, cmd, threshold):
            return cmd
    
    # Embedded word detection: tokenize and check each word
    words = text_lower.split()
    for word in words:
        for cmd in command_list:
            if fuzzy_match(word, cmd, threshold):
                return cmd
    
    return None


# State handlers

def do_greet():
    print("[state] GREET")
    speak(GREETING)
    # Set listen duration for initial question BEFORE transitioning
    st.session_state.listen_duration = 10.0
    st.session_state.state = S_LISTEN


def do_listen():
    # Use 5 seconds when in guide mode, 10 seconds for initial question
    duration = 5.0 if st.session_state.in_guide else 10.0
    st.session_state.listen_duration = duration
    print(f"[state] LISTEN — {duration}s (in_guide={st.session_state.in_guide})")
    try:
        audio = record_audio(duration)
        st.session_state.raw_audio = audio
        st.session_state.state = S_TRANSCRIBE
    except Exception as e:
        print(f"[state] Mic error: {e}")
        st.session_state.error = f"Microphone error: {e}"
        st.session_state.state = S_LISTEN

def do_transcribe():
    print("[state] TRANSCRIBE")
    audio = st.session_state.raw_audio
    if audio is None:
        # Set appropriate duration before returning to listen
        duration = 5.0 if st.session_state.in_guide else 10.0
        st.session_state.listen_duration = duration
        st.session_state.state = S_LISTEN
        return

    # Check audio level
    max_amp = float(np.max(np.abs(audio)))
    
    if max_amp < 0.01:
        print(f"[state] Audio too quiet (max={max_amp:.4f})")
        # Set appropriate duration before returning to listen
        duration = 5.0 if st.session_state.in_guide else 10.0
        st.session_state.listen_duration = duration
        if st.session_state.in_guide:
            st.session_state.state = S_LISTEN
        else:
            st.session_state.error = "Microphone volume too low."
            st.session_state.state = S_LISTEN
        return

    text = transcribe_audio(audio, st.session_state.wmodel)
    st.session_state.raw_audio = None

    if not text:
        print("[state] Empty transcription")
        # Set appropriate duration before returning to listen
        duration = 5.0 if st.session_state.in_guide else 10.0
        st.session_state.listen_duration = duration
        if st.session_state.in_guide:
            st.session_state.state = S_LISTEN
        else:
            st.session_state.error = "Could not hear you."
            st.session_state.state = S_LISTEN
        return

    print(f"[state] Heard: '{text}'")
    st.session_state.transcript = text
    st.session_state.history.append({"role": "user", "content": text})
    st.session_state.state = S_THINK

def do_think():
    text = st.session_state.transcript
    lower = text.lower().strip()
    print(f"[state] THINK: '{text}'")

    # Check for "close assistant" (works anywhere)
    if detect_command(lower, CLOSE_COMMANDS):
        print("[state] Close assistant")
        speak("Closing assistant. Goodbye!")
        st.session_state.in_guide = False
        st.session_state.steps = []
        st.session_state.state = S_STOPPED
        return

    # Handle commands during guide
    if st.session_state.in_guide:
        if detect_command(lower, ABORT_COMMANDS):
            print("[state] Abort guide")
            speak("Guide cancelled. What else may I help you with?")
            st.session_state.in_guide = False
            st.session_state.steps = []
            st.session_state.current_step = 0
            st.session_state.listen_duration = 10.0  # Back to initial question mode
            st.session_state.state = S_LISTEN
            return

        elif detect_command(lower, DONE_COMMANDS):
            print("[state] Next step")
            st.session_state.current_step += 1
            st.session_state.state = S_SPEAK_STEP
            return

        elif detect_command(lower, REPEAT_COMMANDS):
            print("[state] Repeat step")
            st.session_state.state = S_SPEAK_STEP
            return

        elif any(word in lower for word in STOP_WORDS):
            print("[state] Stop")
            speak("Goodbye! Have a great day.")
            st.session_state.in_guide = False
            st.session_state.steps = []
            st.session_state.state = S_STOPPED
            return

        else:
            speak("Say done to proceed, repeat to hear this step again, or abort to cancel.")
            st.session_state.listen_duration = 5.0  # Still in guide mode
            st.session_state.state = S_LISTEN
            return

    # Handle stop when not in guide
    if any(word in lower for word in STOP_WORDS):
        speak("Goodbye! Have a great day.")
        st.session_state.state = S_STOPPED
        return

    # Generate new guide
    print("[state] Calling RAG")
    try:
        answer = ask_question(text, st.session_state.index, st.session_state.llm)
    except Exception as e:
        print(f"[state] RAG error: {e}")
        answer = FALLBACK_ANSWER
        st.session_state.error = f"Error: {e}"

    # Split into steps
    steps = split_into_steps(answer)
    if not steps:
        steps = [answer]

    st.session_state.steps = steps
    st.session_state.current_step = 0
    st.session_state.in_guide = True
    st.session_state.history.append({"role": "assistant", "content": f"Starting guide with {len(steps)} steps"})
    st.session_state.state = S_SPEAK_STEP

def do_speak_step():
    """Speak current step and wait for confirmation."""
    step_idx = st.session_state.current_step
    steps = st.session_state.steps
    
    if step_idx >= len(steps):
        print("[state] All steps completed")
        speak("You have completed all steps. Well done!")
        time.sleep(0.5)
        speak("What else may I help you with?")
        st.session_state.in_guide = False
        st.session_state.steps = []
        st.session_state.listen_duration = 10.0  # Back to initial question mode
        st.session_state.state = S_LISTEN
        return
    
    step_text = steps[step_idx]
    step_num = step_idx + 1
    total = len(steps)
    
    print(f"[state] Speaking step {step_num}/{total}: '{step_text}'")
    
    speak(f"Step {step_num} of {total}.")
    time.sleep(0.3)
    speak(step_text)
    time.sleep(0.5)
    speak("Say done to proceed, repeat to hear this step again, or abort to cancel.")
    
    # Set listen duration BEFORE transitioning to S_LISTEN so UI shows correct value
    st.session_state.listen_duration = 5.0
    st.session_state.state = S_LISTEN

# UI

st.set_page_config(
    page_title="Voice Assistant",
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');
    
    * {
        font-family: 'Inter', sans-serif;
    }
    
    /* Glassmorphism Background */
    body, .stApp, .main {
        min-height: 100vh;
        background: radial-gradient(circle at top left, rgba(99,102,241,0.14), transparent 28%),
                    radial-gradient(circle at bottom right, rgba(139,92,246,0.18), transparent 24%),
                    linear-gradient(135deg, #0f0f23 0%, #151727 45%, #212138 100%);
        color: #e0e0e0;
        position: relative;
        overflow-x: hidden;
    }
    
    .main::before {
        content: '';
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background: linear-gradient(135deg, rgba(8, 12, 32, 0.96), rgba(16, 22, 50, 0.92));
        z-index: -1;
        pointer-events: none;
    }
    
    .block-container {
        padding: 2.5rem 3rem;
        max-width: 1200px;
        background: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 28px;
        box-shadow: 0 24px 80px rgba(0, 0, 0, 0.35);
        backdrop-filter: blur(30px);
        -webkit-backdrop-filter: blur(30px);
    }
    
    /* Hide streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
    
    /* Title */
    .app-title {
        color: #ffffff;
        font-size: 3rem;
        font-weight: 800;
        margin-bottom: 0.25rem;
        letter-spacing: -1px;
        text-align: center;
        background: linear-gradient(135deg, #ffffff 0%, #e0e0e0 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }

    .app-subtitle {
        color: rgba(255, 255, 255, 0.72);
        text-align: center;
        margin-bottom: 2.5rem;
        font-size: 1rem;
        font-weight: 500;
    }
    
    /* Glass Card Base */
    .glass-card {
        background: rgba(255, 255, 255, 0.08);
        backdrop-filter: blur(28px);
        -webkit-backdrop-filter: blur(28px);
        border: 1px solid rgba(255, 255, 255, 0.22);
        border-radius: 24px;
        box-shadow: 0 20px 60px rgba(0, 0, 0, 0.28);
        padding: 2rem;
        margin: 2rem 0;
        transition: transform 0.35s ease, background 0.35s ease, box-shadow 0.35s ease;
        position: relative;
        overflow: hidden;
    }
    
    .glass-card::before {
        content: '';
        position: absolute;
        inset: 0;
        background: linear-gradient(180deg, rgba(255,255,255,0.18) 0%, rgba(255,255,255,0.02) 100%);
        opacity: 0.45;
        pointer-events: none;
        mix-blend-mode: screen;
    }
    
    .glass-card:hover {
        transform: translateY(-3px);
        background: rgba(255, 255, 255, 0.12);
        box-shadow: 0 24px 80px rgba(0, 0, 0, 0.35);
    }
    
    @supports not ((-webkit-backdrop-filter: blur(28px)) or (backdrop-filter: blur(28px))) {
        .glass-card {
            background: rgba(30, 35, 55, 0.94);
        }
    }
    
    /* Status Card */
    .status-card {
        text-align: center;
        animation: fadeIn 0.5s ease;
    }
    
    .status-icon {
        width: 70px;
        height: 70px;
        border-radius: 24px;
        margin: 0 auto 1.25rem auto;
        position: relative;
        display: flex;
        align-items: center;
        justify-content: center;
        box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.12), 0 18px 40px rgba(22, 25, 44, 0.45);
    }
    
    .status-icon::before {
        content: '';
        width: 18px;
        height: 18px;
        border-radius: 50%;
        box-shadow: 0 0 18px rgba(255, 255, 255, 0.22);
        position: absolute;
        opacity: 0.75;
    }
    
    .status-greet {
        background: radial-gradient(circle at top left, rgba(115, 103, 255, 0.45), rgba(79, 70, 229, 0.18));
    }
    
    .status-listen {
        background: radial-gradient(circle at top left, rgba(56, 189, 248, 0.4), rgba(59, 130, 246, 0.2));
    }
    
    .status-transcribe {
        background: radial-gradient(circle at top left, rgba(16, 185, 129, 0.35), rgba(34, 197, 94, 0.18));
    }
    
    .status-think {
        background: radial-gradient(circle at top left, rgba(168, 85, 247, 0.4), rgba(124, 58, 237, 0.2));
    }
    
    .status-speak {
        background: radial-gradient(circle at top left, rgba(79, 70, 229, 0.38), rgba(129, 140, 248, 0.2));
    }
    
    .status-stopped {
        background: radial-gradient(circle at top left, rgba(248, 113, 113, 0.4), rgba(244, 63, 94, 0.2));
    }
    
    @keyframes float {
        0%, 100% { transform: translateY(0px); }
        50% { transform: translateY(-10px); }
    }
    
    @keyframes fadeIn {
        from { opacity: 0; transform: translateY(20px); }
        to { opacity: 1; transform: translateY(0); }
    }
    
    .status-text {
        color: #ffffff;
        font-size: 1.8rem;
        font-weight: 700;
        margin: 0;
    }
    
    .status-subtext {
        color: rgba(255, 255, 255, 0.8);
        font-size: 1.1rem;
        margin-top: 0.5rem;
        font-weight: 400;
    }
    
    /* Step Container */
    .step-container {
        animation: fadeIn 0.5s ease;
    }
    
    .step-header {
        display: flex;
        align-items: center;
        gap: 1rem;
        margin-bottom: 1.5rem;
    }
    
    .step-badge {
        background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
        color: white;
        padding: 0.75rem 1.5rem;
        border-radius: 50px;
        font-weight: 700;
        font-size: 1.1rem;
        box-shadow: 0 4px 15px rgba(99, 102, 241, 0.4);
    }
    
    .step-content {
        color: #ffffff;
        font-size: 1.4rem;
        line-height: 1.7;
        font-weight: 500;
    }
    
    /* Progress Container */
    .progress-container {
        animation: fadeIn 0.5s ease;
    }
    
    .progress-bar {
        background: rgba(255, 255, 255, 0.1);
        backdrop-filter: blur(10px);
        height: 12px;
        border-radius: 50px;
        overflow: hidden;
        margin-bottom: 1rem;
        border: 1px solid rgba(255, 255, 255, 0.2);
    }
    
    .progress-fill {
        background: linear-gradient(90deg, #6366f1 0%, #8b5cf6 100%);
        height: 100%;
        border-radius: 50px;
        transition: width 0.5s ease;
        box-shadow: 0 0 10px rgba(99, 102, 241, 0.6);
    }
    
    .progress-text {
        color: rgba(255, 255, 255, 0.8);
        font-size: 1rem;
        text-align: center;
        font-weight: 500;
    }
    
    /* Conversation Container */
    .conversation-container {
        animation: fadeIn 0.5s ease;
        max-height: 400px;
        overflow-y: auto;
    }
    
    .message {
        margin: 1rem 0;
        padding: 1.5rem 2rem;
        border-radius: 15px;
        animation: slideUp 0.3s ease;
        backdrop-filter: blur(10px);
        border: 1px solid rgba(255, 255, 255, 0.1);
    }
    
    @keyframes slideUp {
        from { opacity: 0; transform: translateY(10px); }
        to { opacity: 1; transform: translateY(0); }
    }
    
    .user-message {
        background: rgba(99, 102, 241, 0.2);
        border-left: 4px solid #6366f1;
        color: #e0e0e0;
    }
    
    .assistant-message {
        background: rgba(139, 92, 246, 0.2);
        border-left: 4px solid #8b5cf6;
        color: #e0e0e0;
    }
    
    .message-label {
        font-weight: 700;
        font-size: 0.9rem;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        margin-bottom: 0.5rem;
        opacity: 0.8;
    }
    
    .message-content {
        font-size: 1.1rem;
        line-height: 1.6;
        font-weight: 400;
    }
    
    /* Info boxes */
    .stAlert {
        background: rgba(239, 68, 68, 0.2) !important;
        backdrop-filter: blur(20px) !important;
        border: 1px solid rgba(239, 68, 68, 0.3) !important;
        border-radius: 20px !important;
        color: #ffffff !important;
        box-shadow: 0 8px 32px rgba(239, 68, 68, 0.2) !important;
    }
    
    /* Scrollbar */
    ::-webkit-scrollbar {
        width: 10px;
    }
    
    ::-webkit-scrollbar-track {
        background: rgba(255, 255, 255, 0.1);
        border-radius: 10px;
    }
    
    ::-webkit-scrollbar-thumb {
        background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
        border-radius: 10px;
        box-shadow: 0 2px 10px rgba(99, 102, 241, 0.3);
    }
    
    ::-webkit-scrollbar-thumb:hover {
        background: linear-gradient(135deg, #8b5cf6 0%, #6366f1 100%);
    }
</style>
""", unsafe_allow_html=True)

st.markdown("<div class='app-title'>Voice Assistant</div><div class='app-subtitle'>A premium voice guidance experience for blind users</div>", unsafe_allow_html=True)

init_state()
load_models()

state = st.session_state.state

if st.session_state.error:
    st.markdown(f"""
    <div class="glass-card status-card" style="background: rgba(239, 68, 68, 0.18); border: 1px solid rgba(239, 68, 68, 0.28);">
        <div class="status-icon status-stopped"></div>
        <p class="status-text">Error</p>
        <p class="status-subtext">{st.session_state.error}</p>
    </div>
    """, unsafe_allow_html=True)
    st.session_state.error = None

STATUS = {
    S_GREET:      ("status-greet", "Starting up", "Initializing assistant..."),
    S_LISTEN:     ("status-listen", "Listening", "Speak now..."),
    S_TRANSCRIBE: ("status-transcribe", "Processing", "Converting speech to text..."),
    S_THINK:      ("status-think", "Thinking", "Generating response..."),
    S_SPEAK_STEP: ("status-speak", "Speaking", "Playing audio..."),
    S_STOPPED:    ("status-stopped", "Stopped", "Session ended"),
}

# Status display
if state in STATUS:
    icon_class, title, subtitle = STATUS[state]
    duration = st.session_state.get('listen_duration', 10.0)
    if state == S_LISTEN:
        subtitle = f"Listening for {int(duration)} seconds..."

    st.markdown(f"""
    <div class="glass-card status-card">
        <div class="status-icon {icon_class}"></div>
        <p class="status-text">{title}</p>
        <p class="status-subtext">{subtitle}</p>
    </div>
    """, unsafe_allow_html=True)

# Show current step progress
if st.session_state.in_guide and st.session_state.steps:
    step_idx = st.session_state.current_step
    total = len(st.session_state.steps)
    if step_idx < total:
        progress_percent = (step_idx / total) * 100
        
        st.markdown(f"""
        <div class="glass-card progress-container">
            <div class="progress-bar">
                <div class="progress-fill" style="width: {progress_percent}%"></div>
            </div>
            <p class="progress-text">Step {step_idx + 1} of {total}</p>
        </div>
        """, unsafe_allow_html=True)
        
        st.markdown(f"""
        <div class="glass-card step-container">
            <div class="step-header">
                <span class="step-badge">STEP {step_idx + 1}</span>
            </div>
            <div class="step-content">{st.session_state.steps[step_idx]}</div>
        </div>
        """, unsafe_allow_html=True)

# Conversation history
if st.session_state.history:
    st.markdown('<div class="glass-card conversation-container">', unsafe_allow_html=True)
    for msg in reversed(st.session_state.history[-6:]):
        if msg["role"] == "user":
            st.markdown(f"""
            <div class="message user-message">
                <div class="message-label">You</div>
                <div class="message-content">{msg['content']}</div>
            </div>
            """, unsafe_allow_html=True)
        else:
            st.markdown(f"""
            <div class="message assistant-message">
                <div class="message-label">Assistant</div>
                <div class="message-content">{msg['content']}</div>
            </div>
            """, unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

# State machine

if state == S_STOPPED:
    st.stop()

elif state == S_GREET:
    do_greet()
    st.rerun()

elif state == S_LISTEN:
    do_listen()
    st.rerun()

elif state == S_TRANSCRIBE:
    do_transcribe()
    st.rerun()

elif state == S_THINK:
    do_think()
    st.rerun()

elif state == S_SPEAK_STEP:
    do_speak_step()
    st.rerun()
