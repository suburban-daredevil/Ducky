import os
import traceback
from typing import List, Dict, AsyncGenerator, Tuple

import openai
from openai import AsyncOpenAI

from dotenv import load_dotenv
from openai import OpenAIError, OpenAI

# Load .env file
load_dotenv()


openai_model = os.getenv('OPENAI_API_MODEL')

def converse_sync(prompt: str, messages: List[Dict[str, str]], model="gpt-3.5-turbo") -> Tuple[str, List[Dict[str, str]]]:
    client = OpenAI(
        api_key=os.getenv('OPENAI_API_KEY'),
        base_url=os.getenv('OPENAI_API_BASE_URL'))

    # Add the user's message to the list of messages
    if messages is None:
        messages = []

    messages.append({"role": "user", "content": prompt})
    
    # Filter out messages with role "evidence" before sending to OpenAI
    filtered_messages = [msg for msg in messages if msg.get("role") != "evidence"]

    response = client.chat.completions.create(
        model=model,
        messages=filtered_messages,
    ).choices[0].message.content

    # Add the assistant's message to the list of messages
    messages.append({"role": "assistant", "content": response})

    return response, messages

async def converse(messages: List[Dict[str, str]]) -> AsyncGenerator[str, None]:
    """
    Given a conversation history, generate an iterative response of strings from the OpenAI API.

    :param messages: a conversation history with the following format:
    `[ { "role": "user", "content": "Hello, how are you?" },
       { "role": "assistant", "content": "I am doing well, how can I help you today?" } ]`

    :return: a generator of delta string responses
    """
    # Debug logging
    print("Original messages:", messages)
    
    # Filter out messages with role "evidence" before sending to OpenAI
    # OpenAI only accepts specific roles: 'system', 'assistant', 'user', 'function', 'tool', and 'developer'
    filtered_messages = [msg for msg in messages if msg.get("role") != "evidence"]
    
    # Debug logging
    print("Filtered messages:", filtered_messages)
    
    aclient = AsyncOpenAI(api_key=os.getenv('OPENAI_API_KEY'),
                          base_url=os.getenv('OPENAI_API_BASE_URL'))
    try:
        async for chunk in await aclient.chat.completions.create(model=openai_model,
                                                                 messages=filtered_messages,
                                                                 max_tokens=1600,
                                                                 stream=True):
            content = chunk.choices[0].delta.content
            if content:
                yield content

    except OpenAIError as e:
        traceback.print_exc()
        yield f"oaiEXCEPTION {str(e)}"
    except Exception as e:
        yield f"EXCEPTION {str(e)}"


def create_conversation_starter(user_prompt: str) -> List[Dict[str, str]]:
    """
    Given a user prompt, create a conversation history with the following format:
    `[ { "role": "user", "content": user_prompt } ]`

    :param user_prompt: a user prompt string
    :return: a conversation history
    """
    return [{"role": "user", "content": user_prompt}]

async def generate_text(prompt: str, model="gpt-3.5-turbo") -> str:
    """
    Generate text from a prompt using the OpenAI API.
    
    Args:
        prompt: The prompt to generate text from
        model: The model to use for generation
        
    Returns:
        The generated text
    """
    client = OpenAI(
        api_key=os.getenv('OPENAI_API_KEY'),
        base_url=os.getenv('OPENAI_API_BASE_URL'))
    
    # For generate_text, we're creating a new message list, so no need to filter
    # But adding the filter for consistency and future-proofing
    messages = [{"role": "user", "content": prompt}]
    
    response = client.chat.completions.create(
        model=model,
        messages=messages,
    ).choices[0].message.content
    
    return response
