# Voice Assistant for Blind Users

Interactive voice assistant that provides step-by-step guidance for blind users. Speak your question, and the assistant guides you through each step one at a time.

## Features

- **Voice Input**: Hands-free operation using Whisper speech recognition
- **Step-by-Step Guidance**: One step at a time with voice confirmation
- **RAG-Powered**: Retrieves relevant information from knowledge base
- **Voice Commands**: Control the flow with simple voice commands
- **Modern UI**: Clean dark theme with real-time status updates

## Tech Stack

- **UI**: Streamlit
- **Speech-to-Text**: OpenAI Whisper (local)
- **Text-to-Speech**: gTTS + pygame
- **Embeddings**: Sentence-Transformers (MiniLM)
- **Vector Store**: FAISS
- **LLM**: Google Gemini 2.5 Flash

## Project Structure

```
voice_rag_blind_assistant/
├── app.py              # Main application (all-in-one)
├── rag/
│   └── query.py        # Improved RAG retrieval logic
├── data/
│   └── docs.txt        # Knowledge base
├── faiss_index/        # Vector store (auto-generated)
├── .env                # API keys (create this file)
└── requirements.txt    # Python dependencies
```

## Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Create .env file and add your API key
echo GEMINI_API_KEY=your_key_here > .env

# 3. Run the app
streamlit run app.py
```

## Voice Commands

**During Guide:**
- **"done"** / "next" → Move to next step
- **"repeat"** / "again" → Repeat current step
- **"abort"** / "cancel" → Cancel guide and return to listening

**Anytime:**
- **"close assistant"** → Close the application
- **"stop"** / "exit" / "goodbye" → End session

**Note:** The system automatically corrects common speech recognition errors:
- "dun dun" / "dan dan" → "done"
- "a bot" / "about" → "abort"

## Updating Knowledge Base

1. Edit `data/docs.txt` with new instructions
2. Rebuild FAISS index:
   ```bash
   python -c "from langchain_community.embeddings import HuggingFaceEmbeddings; from langchain_community.vectorstores import FAISS; from langchain.text_splitter import RecursiveCharacterTextSplitter; embeddings = HuggingFaceEmbeddings(model_name='all-MiniLM-L6-v2'); with open('data/docs.txt') as f: text = f.read(); splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50); chunks = splitter.split_text(text); index = FAISS.from_texts(chunks, embeddings); index.save_local('faiss_index')"
   ```
3. Restart the app

## How It Works

1. **Greeting**: App greets user and starts listening
2. **Question**: User asks a question (10 seconds to speak)
3. **Processing**: RAG retrieves relevant info and generates steps
4. **Step-by-Step**: Assistant speaks one step at a time
5. **Confirmation**: Waits for "done" before next step (2 seconds)
6. **Completion**: After all steps, asks "What else may I help you with?"

## License

MIT
