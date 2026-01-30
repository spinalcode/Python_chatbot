"""
Optimized conversation memory management with better context handling.
"""

import json
import os
import requests
from datetime import datetime
from config_enhanced import *

conversation_history = []
conversation_summary = ""

def estimate_tokens(text):
    """Rough token estimate (~4 chars per token)."""
    return len(text) // 4

def load_conversation_history():
    """Load conversation history from file."""
    global conversation_history, conversation_summary
    
    if os.path.exists(CONVERSATION_FILE):
        try:
            with open(CONVERSATION_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            if isinstance(data, list):
                conversation_history = data
                conversation_summary = ""
            else:
                conversation_history = data.get('messages', [])
                conversation_summary = data.get('summary', '')
            
            print(f"[MEMORY] ✓ Loaded {len(conversation_history)} messages")
            if conversation_summary:
                print(f"[MEMORY] 📝 Summary: {len(conversation_summary)} chars")
        except Exception as e:
            print(f"[MEMORY] ⚠️ Load error: {e}")
            conversation_history = []
            conversation_summary = ""
    else:
        print("[MEMORY] 📝 Starting fresh")
        conversation_history = []
        conversation_summary = ""

def save_conversation_history():
    """Save conversation history with summary."""
    try:
        data = {
            'summary': conversation_summary,
            'messages': conversation_history
        }
        with open(CONVERSATION_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"[MEMORY] ✓ Saved {len(conversation_history)} messages")
    except Exception as e:
        print(f"[MEMORY] ⚠️ Save error: {e}")

def add_to_history(role, content):
    """Add message to history with timestamp."""
    global conversation_history
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conversation_history.append({
        "role": role,
        "content": content,
        "timestamp": timestamp
    })

def summarize_old_messages():
    """Summarize older messages to save tokens."""
    global conversation_history, conversation_summary
    
    if len(conversation_history) <= KEEP_RECENT_MESSAGES:
        return
    
    total_tokens = sum(estimate_tokens(msg['content']) for msg in conversation_history)
    if conversation_summary:
        total_tokens += estimate_tokens(conversation_summary)
    
    if total_tokens < SUMMARIZE_THRESHOLD:
        return
    
    print(f"[MEMORY] 🔄 Summarizing ({total_tokens} tokens)...")
    
    messages_to_summarize = conversation_history[:-KEEP_RECENT_MESSAGES]
    conversation_history = conversation_history[-KEEP_RECENT_MESSAGES:]
    
    text_to_summarize = ""
    if conversation_summary:
        text_to_summarize = f"PREVIOUS: {conversation_summary}\n\nNEW:\n"
    
    for msg in messages_to_summarize:
        role = "U" if msg['role'] == 'user' else "A"
        text_to_summarize += f"{role}: {msg['content']}\n"
    
    prompt = f"Summarize this conversation briefly (under 300 words):\n\n{text_to_summarize}\n\nSummary:"
    
    try:
        payload = {
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.3, "num_predict": 400}
        }
        
        response = requests.post(OLLAMA_URL, json=payload, timeout=60)
        
        if response.status_code == 200:
            result = response.json()
            conversation_summary = result.get("response", "").strip()
            print(f"[MEMORY] ✓ Summarized {len(messages_to_summarize)} messages")
        else:
            print(f"[MEMORY] ⚠️ Summary failed")
    except Exception as e:
        print(f"[MEMORY] ⚠️ Summary error: {e}")

def trim_history_to_fit(max_tokens):
    """Trim history to fit token limit."""
    global conversation_history
    
    summarize_old_messages()
    
    total_tokens = sum(estimate_tokens(msg['content']) for msg in conversation_history)
    if conversation_summary:
        total_tokens += estimate_tokens(conversation_summary)
    
    while total_tokens > max_tokens and len(conversation_history) > 2:
        removed = conversation_history.pop(0)
        total_tokens -= estimate_tokens(removed['content'])
        print(f"[MEMORY] 🗑️ Trimmed message")

def build_messages_for_chat_api():
    """
    Build message array for Ollama's chat API.
    
    IMPORTANT: Ollama's chat API is STATELESS - it doesn't remember previous requests.
    We must include the system prompt in EVERY request, along with recent conversation history.
    
    The speed optimization comes from:
    1. Using chat API instead of generate API (better caching)
    2. Only sending recent messages (not entire history)
    3. Summarizing old context
    """
    messages = []
    
    # ALWAYS include system prompt - Ollama doesn't remember it!
    messages.append({
        "role": "system",
        "content": SYSTEM_PROMPT
    })
    
    # Add context summary as additional system message if we have one
    if conversation_summary:
        summary = conversation_summary[:400]
        if len(conversation_summary) > 400:
            summary += "..."
        messages.append({
            "role": "system",
            "content": f"Previous conversation context: {summary}"
        })
    
    # Add recent conversation history
    for msg in conversation_history[-KEEP_RECENT_MESSAGES:]:
        messages.append({
            "role": msg["role"],
            "content": msg["content"]
        })
    
    return messages

def build_context_prompt(user_message):
    """
    DEPRECATED: This function builds the full prompt each time.
    Use build_messages_for_chat_api() instead with the /chat endpoint.
    Keeping this for backward compatibility.
    """
    now = datetime.now()
    current_datetime = now.strftime("%A, %B %d, %Y at %I:%M %p")
    
    context = f"DATE: {current_datetime}\n\n"
    
    # Add compressed summary if we have one
    if conversation_summary:
        summary = conversation_summary[:400]
        if len(conversation_summary) > 400:
            summary += "..."
        context += f"CONTEXT: {summary}\n\n"
    
    # Add recent messages
    if conversation_history:
        context += "RECENT:\n"
        for msg in conversation_history[-KEEP_RECENT_MESSAGES:]:
            role = "U" if msg['role'] == 'user' else "A"
            context += f"{role}: {msg['content']}\n"
        context += "\n"
    
    context += f"U: {user_message}\nA:"
    
    return context
