"""
Enhanced GUI window with streaming sentence updates.
Shows each sentence as it's being spoken, not just at the end.
"""

import tkinter as tk
from tkinter import scrolledtext

def create_input_window(input_queue, bot_response_queue):
    """Create Tkinter window with streaming sentence support."""
    root = tk.Tk()
    root.title("AI Chatbot - Chat Interface (STREAMING)")
    root.geometry("600x400")
    
    # Track current bot message being built
    current_bot_message = {"text": "", "position": None}
    
    # Chat history display
    history_frame = tk.Frame(root)
    history_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
    
    tk.Label(history_frame, text="Chat History (Live Streaming):", font=("Arial", 10, "bold")).pack(anchor=tk.W)
    
    chat_display = scrolledtext.ScrolledText(
        history_frame, 
        wrap=tk.WORD, 
        height=15, 
        font=("Arial", 10)
    )
    chat_display.pack(fill=tk.BOTH, expand=True)
    chat_display.config(state=tk.DISABLED)
    
    # Input frame
    input_frame = tk.Frame(root)
    input_frame.pack(fill=tk.X, padx=10, pady=10)
    
    tk.Label(input_frame, text="Your message:", font=("Arial", 10, "bold")).pack(anchor=tk.W)
    
    input_text = tk.Text(input_frame, height=3, font=("Arial", 10))
    input_text.pack(fill=tk.X, pady=(5, 5))
    
    def send_message(event=None):
        message = input_text.get("1.0", tk.END).strip()
        if message:
            # Add to display
            chat_display.config(state=tk.NORMAL)
            chat_display.insert(tk.END, f"You: {message}\n", "user")
            chat_display.config(state=tk.DISABLED)
            chat_display.see(tk.END)
            
            # Clear input
            input_text.delete("1.0", tk.END)
            
            # Reset current bot message
            current_bot_message["text"] = ""
            current_bot_message["position"] = None
            
            # Queue message
            input_queue.put(message)
        return "break"
    
    def update_bot_response():
        """Check for bot responses and update display incrementally."""
        try:
            while True:
                response_item = bot_response_queue.get_nowait()
                
                # Handle different message types
                if isinstance(response_item, tuple):
                    msg_type, content = response_item
                    
                    if msg_type == "sentence":
                        # Add this sentence to the current message
                        chat_display.config(state=tk.NORMAL)
                        
                        # If first sentence, add "Bot: " prefix
                        if not current_bot_message["text"]:
                            current_bot_message["position"] = chat_display.index(tk.END)
                            chat_display.insert(tk.END, "Bot: ", "bot_label")
                        
                        # Add the sentence with a space
                        current_bot_message["text"] += content + " "
                        chat_display.insert(tk.END, content + " ", "bot")
                        
                        chat_display.config(state=tk.DISABLED)
                        chat_display.see(tk.END)
                        
                    elif msg_type == "complete":
                        # Final message - add newline
                        chat_display.config(state=tk.NORMAL)
                        chat_display.insert(tk.END, "\n\n", "bot")
                        chat_display.config(state=tk.DISABLED)
                        chat_display.see(tk.END)
                        
                        # Reset for next message
                        current_bot_message["text"] = ""
                        current_bot_message["position"] = None
                        
                else:
                    # Fallback: complete message at once (for compatibility)
                    chat_display.config(state=tk.NORMAL)
                    chat_display.insert(tk.END, f"Bot: {response_item}\n\n", "bot")
                    chat_display.config(state=tk.DISABLED)
                    chat_display.see(tk.END)
        except:
            pass
        
        root.after(50, update_bot_response)  # Check more frequently for streaming
    
    # Configure text colors
    chat_display.tag_config("user", foreground="blue")
    chat_display.tag_config("bot_label", foreground="green", font=("Arial", 10, "bold"))
    chat_display.tag_config("bot", foreground="green")
    
    # Bind Enter key
    input_text.bind("<Return>", send_message)
    
    send_button = tk.Button(
        input_frame, 
        text="Send", 
        command=send_message, 
        font=("Arial", 10)
    )
    send_button.pack(pady=(0, 5))
    
    # Start checking for bot responses
    update_bot_response()
    
    root.mainloop()
