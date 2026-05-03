"""
RAG query pipeline with improved intent matching and retrieval.
"""

import re

FALLBACK_RESPONSE = "I will help you step by step. Tell me what you want to do on your phone."
TOP_K = 5

# Intent keyword mapping for better task matching
INTENT_MAP = {
    "whatsapp": "OPEN WHATSAPP",
    "open whatsapp": "OPEN WHATSAPP",
    "launch whatsapp": "OPEN WHATSAPP",
    
    "message": "SEND A WHATSAPP MESSAGE",
    "send message": "SEND A WHATSAPP MESSAGE",
    "text": "SEND A WHATSAPP MESSAGE",
    "chat": "SEND A WHATSAPP MESSAGE",
    
    "voice message": "SEND A VOICE MESSAGE ON WHATSAPP",
    "voice note": "SEND A VOICE MESSAGE ON WHATSAPP",
    "audio message": "SEND A VOICE MESSAGE ON WHATSAPP",
    
    "call": "MAKE A PHONE CALL",
    "phone call": "MAKE A PHONE CALL",
    "dial": "MAKE A PHONE CALL",
    "ring": "MAKE A PHONE CALL",
    
    "answer": "ANSWER OR REJECT A CALL",
    "answer call": "ANSWER OR REJECT A CALL",
    "reject call": "ANSWER OR REJECT A CALL",
    "incoming call": "ANSWER OR REJECT A CALL",
    
    "google assistant": "USE GOOGLE ASSISTANT",
    "assistant": "USE GOOGLE ASSISTANT",
    "hey google": "USE GOOGLE ASSISTANT",
    "voice command": "USE GOOGLE ASSISTANT",
    
    "talkback": "TURN ON TALKBACK",
    "screen reader": "TURN ON TALKBACK",
    "enable talkback": "TURN ON TALKBACK",
    
    "gesture": "BASIC TALKBACK GESTURES",
    "swipe": "BASIC TALKBACK GESTURES",
    "navigate": "BASIC TALKBACK GESTURES",
    
    "search": "USE SEARCH TO FIND APPS",
    "find app": "USE SEARCH TO FIND APPS",
    "locate app": "USE SEARCH TO FIND APPS",
}


def normalize_query(query: str) -> str:
    """Normalize user query for better matching."""
    return query.lower().strip()


def detect_intent(query: str) -> str | None:
    """Detect user intent from query using keyword matching."""
    query_lower = normalize_query(query)
    
    # Check for exact phrase matches first
    for keyword, task in INTENT_MAP.items():
        if keyword in query_lower:
            print(f"[intent] Detected: '{task}' from keyword '{keyword}'")
            return task
    
    return None


def clean_context(context: str) -> str:
    """Remove headers from retrieved context."""
    lines = context.split('\n')
    cleaned = []
    
    for line in lines:
        stripped = line.strip()
        # Skip header lines
        if re.match(r'^(TASK|GOAL|CONTEXT|STEPS|FEEDBACK|TIPS|NOTES):\s*.*$', stripped, re.IGNORECASE):
            continue
        # Skip empty lines
        if not stripped:
            continue
        # Keep actual content
        cleaned.append(stripped)
    
    return '\n'.join(cleaned)


def boost_relevant_docs(docs, target_task: str | None):
    """Prioritize documents that match the detected task."""
    if not target_task:
        return docs
    
    # Separate docs into matching and non-matching
    matching = []
    others = []
    
    for doc in docs:
        if target_task.upper() in doc.page_content.upper():
            matching.append(doc)
        else:
            others.append(doc)
    
    # Return matching docs first, then others
    boosted = matching + others
    print(f"[boost] Found {len(matching)} docs matching '{target_task}'")
    return boosted


def ask_question(query: str, index, llm_model) -> str:
    """Query RAG system with improved intent matching and retrieval."""
    
    # Step 1: Normalize query
    normalized_query = normalize_query(query)
    print(f"[rag] Original query: '{query}'")
    print(f"[rag] Normalized query: '{normalized_query}'")
    
    # Step 2: Detect intent
    detected_task = detect_intent(normalized_query)
    if detected_task:
        print(f"[rag] Detected task: '{detected_task}'")
    else:
        print(f"[rag] No specific task detected, using semantic search")
    
    # Step 3: Retrieve documents
    docs = index.similarity_search(normalized_query, k=TOP_K)
    print(f"[rag] Retrieved {len(docs)} documents")
    
    # Step 4: Boost relevant documents
    docs = boost_relevant_docs(docs, detected_task)
    
    # Step 5: Build context from top documents
    context_parts = []
    for i, doc in enumerate(docs[:3]):  # Use top 3 after boosting
        content = doc.page_content.strip()
        if content:
            context_parts.append(content)
            print(f"[rag] Doc {i+1} preview: {content[:80]}...")
    
    if not context_parts:
        print(f"[rag] No relevant context found, returning fallback")
        return FALLBACK_RESPONSE
    
    context = "\n\n".join(context_parts)
    context = clean_context(context)
    print(f"[rag] Final context length: {len(context)} chars")
    
    # Step 6: Build prompt with task hint if available
    if detected_task:
        prompt = (
            f"The user wants to: {detected_task}\n\n"
            f"Based on this information, provide step-by-step instructions.\n\n"
            f"Information:\n{context}\n\n"
            f"User question: {query}\n\n"
            f"CRITICAL RULES:\n"
            f"- FIRST LINE MUST be the prerequisite (e.g., 'Make sure WhatsApp is open.')\n"
            f"- Then list each step on a NEW LINE\n"
            f"- Each step: ONE short sentence, ONE action only\n"
            f"- Use simple words for blind users\n"
            f"- NEVER include headers like GOAL, CONTEXT, STEPS, TASK\n"
            f"- Output ONLY the prerequisite and steps\n"
            f"- Focus on the task: {detected_task}\n"
        )
    else:
        prompt = (
            f"Based on this information, provide step-by-step instructions.\n\n"
            f"Information:\n{context}\n\n"
            f"User question: {query}\n\n"
            f"CRITICAL RULES:\n"
            f"- FIRST LINE MUST be the prerequisite (e.g., 'Make sure WhatsApp is open.')\n"
            f"- Then list each step on a NEW LINE\n"
            f"- Each step: ONE short sentence, ONE action only\n"
            f"- Use simple words for blind users\n"
            f"- NEVER include headers like GOAL, CONTEXT, STEPS, TASK\n"
            f"- Output ONLY the prerequisite and steps\n"
        )
    
    # Step 7: Call LLM
    print(f"[rag] Calling Gemini with prompt length: {len(prompt)} chars")
    try:
        response = llm_model.generate_content(prompt)
        answer = response.text if response.text else FALLBACK_RESPONSE
        print(f"[rag] Generated answer: '{answer[:100]}...'")
        return answer
    except Exception as e:
        error_msg = str(e)
        print(f"[rag] Error: {error_msg}")
        
        # Handle API errors gracefully
        if "429" in error_msg or "quota" in error_msg.lower():
            return "I've reached my API quota limit. Please wait a moment and try again."
        elif "rate limit" in error_msg.lower():
            return "I'm being rate limited. Please wait a few seconds and try again."
        else:
            return FALLBACK_RESPONSE
