from typing import List, Dict, Union, Tuple

import streamlit as st
from streamlit.delta_generator import DeltaGenerator

import services.llm
import services.rag

async def run_conversation(messages: List[Dict[str, str]], message_placeholder: Union[DeltaGenerator, None] = None, 
                          current_mode: str = "regular") \
        -> Tuple[List[Dict[str, str]], str]:
    full_response = ""
    
    # Filter messages based on the current mode
    filtered_messages = []
    for msg in messages:
        # Always include system messages
        if msg.get("role") == "system":
            filtered_messages.append(msg)
        # Include messages that match the current mode or don't have a mode tag
        elif not msg.get("mode") or msg.get("mode") == current_mode:
            filtered_messages.append(msg)
    
    # Debug logging
    print(f"Current mode: {current_mode}")
    print(f"Original messages count: {len(messages)}")
    print(f"Filtered messages count: {len(filtered_messages)}")
    
    chunks = services.llm.converse(filtered_messages)
    chunk = await anext(chunks, "END OF CHAT")
    while chunk != "END OF CHAT":
        print(f"Received chunk from LLM service: {chunk}")
        if chunk.startswith("EXCEPTION"):
            full_response = ":red[We are having trouble generating advice.  Please wait a minute and try again.]"
            break
        full_response = full_response + chunk

        if message_placeholder is not None:
            message_placeholder.code(full_response + "▌")

        chunk = await anext(chunks, "END OF CHAT")

    if message_placeholder is not None:
        message_placeholder.code(full_response)

    # Add the mode tag to the assistant's response
    messages.append({"role": "assistant", "content": full_response, "mode": current_mode})
    return messages, full_response


# Chat with the LLM, and update the messages list with the response.
# Handles the chat UI and partial responses along the way.
async def chat(messages, prompt):
    # Get the current mode from session state
    current_mode = st.session_state.get("current_mode", "regular")
    
    # Add the user's message with mode tag
    messages.append({"role": "user", "content": prompt, "mode": current_mode})
    
    with st.chat_message("user"):
        st.markdown(prompt)

    message_placeholder = st.empty()
    spinner_placeholder = st.empty()

    with st.chat_message("assistant"):
        # Step 1: Display spinner while processing the response
        with spinner_placeholder:
            with st.spinner("Receiving response..."):
                messages, response = await run_conversation(messages, message_placeholder, current_mode)

        message_placeholder.empty()  # Clear the streamed chunks
        spinner_placeholder.empty()  # Clear the spinner

        # Display the final response
        st.write(response)

        st.session_state.messages = messages
    return messages

async def ask_book(messages, prompt):
    """
    Ask the Pragmatic Programmer book a question and display the answer with evidence.
    
    Args:
        messages: The chat history
        prompt: The user's question
        
    Returns:
        The updated chat history
    """
    # Add the user's question to the messages list with rag mode tag
    messages.append({"role": "user", "content": prompt, "mode": "rag"})
    
    # 1. Display user message
    with st.chat_message("user"):
        st.markdown(prompt)
    
    # 2. Create placeholders for spinner and message
    spinner_placeholder = st.empty()
    
    with st.chat_message("assistant"):
        # 3a. Show loading spinner
        with spinner_placeholder:
            with st.spinner("Asking the Pragmatic Programmer book..."):
                # 3b. Call the RAG implementation
                rag_result = await services.rag.ask_book(prompt, return_image=True)
                
                # 3c. Extract results
                answer = rag_result["answer"]
                context = rag_result["context"]
                page_number = rag_result["page_number"]
                image_data = rag_result["image_data"]
        
        # 3d. Clear spinner
        spinner_placeholder.empty()
        
        # 4a. Display the answer
        st.write(f"{answer}")
        
        # 4b. Handle image display
        image_html = ""
        if image_data:
            # Convert image bytes to base64 for HTML display
            import base64
            image_base64 = base64.b64encode(image_data).decode('utf-8')
            image_html = f'<img src="data:image/png;base64,{image_base64}" style="max-width: 100%;">'
        else:
            image_html = "No image available."
        
        # 5. Create evidence section
        evidence = f"""
        <div style="color: gray; font-size: 10pt;">Page Number: {page_number}</div>
        {image_html}
        """
        
        # 6. Update chat history with mode tags
        messages.append({"role": "assistant", "content": answer, "mode": "rag"})
        messages.append({
            "role": "evidence",
            "content": evidence,
            "page_number": page_number,
            "mode": "rag"
        })
        
        st.session_state.messages = messages
    
    # 7. Return the messages list
    return messages
