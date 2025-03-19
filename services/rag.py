import csv
import os
import base64
from typing import List, Tuple
import tiktoken as tkn
from PyPDF2 import PdfReader
from openai import OpenAI
from sklearn.neighbors import NearestNeighbors
import numpy as np
import services.llm
from pdf2image import convert_from_path
from PIL import Image
import io

# Global configuration
EMBEDDING_MODEL = "text-embedding-3-small"  # OpenAI's best embeddings as of Feb 2024
CSV_FILE_PATH = "data/ThePragmaticProgrammer.embeddings.csv"

async def ask_book(query: str, return_image: bool = False):
    """
    Main RAG (Retrieval Augmented Generation) implementation.
    Takes a query about the book and returns relevant information with optional page image.
    
    Returns:
    {
        "answer": str,           # Generated response using context
        "page_number": int,      # Page where context was found
        "context": str,          # Text chunk used for answer
        "image_data": bytes      # Optional PNG of page if return_image=True
    }
    """
    # Encode credentials for authentication
    def encode_credentials(username, password):
        credentials = f"{username}:{password}"
        encoded_credentials = base64.b64encode(credentials.encode()).decode()
        return encoded_credentials
    
    # Use the same credentials as in the notebook
    username = "sriramsrinivasan"
    password = "7675"
    api_key = encode_credentials(username, password)
    
    # Configure OpenAI client with proper authentication
    client = OpenAI(
        base_url='http://aitools.cs.vt.edu:7860/openai/v1',
        api_key=api_key
    )

    # Source PDF path
    pdf_path = "data/ThePragmaticProgrammer.pdf"

    # Check if embeddings exist
    embeddings_data = None
    if os.path.exists(CSV_FILE_PATH):
        print("Loading existing embeddings from CSV...")
        embeddings_data = load_embeddings_from_csv(CSV_FILE_PATH)
    else:
        print("Generating new embeddings...")
        # Extract text from PDF
        pages_text = __extract_text_from_pdf(pdf_path)
        
        # Chunk the text
        chunked_pages = await __chunk_prompt(pages_text)
        
        # Prepare data for embedding
        page_numbers = [page_num for page_num, _ in chunked_pages]
        contexts = [text for _, text in chunked_pages]
        
        # Calculate embeddings
        embeddings = await __calculate_embeddings(client, contexts)
        
        # Save to CSV
        save_embeddings_to_csv(
            CSV_FILE_PATH,
            "ThePragmaticProgrammer",
            page_numbers,
            embeddings,
            contexts
        )
        
        # Format for immediate use
        embeddings_data = [
            {
                'document_name': "ThePragmaticProgrammer",
                'page_number': page_num,
                'embedding': emb,
                'context': ctx
            }
            for page_num, emb, ctx in zip(page_numbers, embeddings, contexts)
        ]
    
    # Set up nearest neighbors search
    embeddings_array = np.array([item['embedding'] for item in embeddings_data])
    nn = NearestNeighbors(n_neighbors=min(5, len(embeddings_array)), algorithm='ball_tree')
    nn.fit(embeddings_array)
    
    # Get embedding for user's query
    query_embedding_response = client.embeddings.create(
        input=[query],
        model=EMBEDDING_MODEL
    )
    query_embedding = query_embedding_response.data[0].embedding
    
    # Find most similar chunks
    distances, indices = nn.kneighbors([query_embedding], n_neighbors=min(5, len(embeddings_array)))
    
    # Get the top relevant chunks
    top_chunks = []
    for i in indices[0]:
        top_chunks.append({
            'page_number': embeddings_data[i]['page_number'],
            'context': embeddings_data[i]['context'],
            'document_name': embeddings_data[i]['document_name']
        })
    
    # Use the first chunk's page number as reference
    reference_page = top_chunks[0]['page_number']
    
    # Combine contexts for LLM prompt
    combined_context = "\n\n".join([chunk['context'] for chunk in top_chunks])
    
    # Format prompt with context and query
    prompt = f"""
    Answer the following question based on the provided context from "The Pragmatic Programmer" book.
    
    Context:
    {combined_context}
    
    Question: {query}
    
    Provide a concise and accurate answer based only on the information in the context.
    """
    
    # Get response from LLM
    response = await services.llm.generate_text(prompt)
    
    # Extract page image if requested
    image_data = None
    if return_image:
        image_data = __extract_page_as_image(pdf_path, reference_page)
    
    # Return results
    return {
        "answer": response,
        "context": combined_context,
        "page_number": reference_page,
        "image_data": image_data
    }

def __extract_text_from_pdf(pdf_path: str) -> List[Tuple[int, str]]:
    """
    Extract text content from each page of the PDF.
    Returns: List of (page_number, page_text) tuples
    """
    pages_text = []
    
    with open(pdf_path, 'rb') as file:
        reader = PdfReader(file)
        for page_num in range(len(reader.pages)):
            page = reader.pages[page_num]
            text = page.extract_text()
            # Store 1-indexed page numbers for user-friendly reference
            pages_text.append((page_num + 1, text))
    
    return pages_text

def __extract_page_as_image(pdf_path: str, page_number: int) -> bytes:
    """
    Convert a specific PDF page to a PNG image.
    Returns: Raw PNG image data as bytes
    """
    # Convert from 1-indexed (user-facing) to 0-indexed (internal)
    zero_indexed_page = page_number - 1
    
    # Convert PDF page to image
    images = convert_from_path(pdf_path, first_page=zero_indexed_page + 1, last_page=zero_indexed_page + 1)
    
    if not images:
        return None
    
    # Get the first (and only) image
    image = images[0]
    
    # Convert PIL Image to bytes
    img_byte_arr = io.BytesIO()
    image.save(img_byte_arr, format='PNG')
    return img_byte_arr.getvalue()

async def __chunk_prompt(pages_text: List[Tuple[int, str]], chunk_size: int = 1500, overlap: int = 50) -> List[Tuple[int, str]]:
    """
    Split text into chunks suitable for embedding.
    
    Args:
        pages_text: List of (page_number, text) tuples
        chunk_size: Target size for each chunk in tokens
        overlap: Number of tokens to overlap between chunks
    
    Returns: List of (page_number, chunk_text) tuples
    """
    # Initialize tokenizer for our embedding model
    encoding = tkn.encoding_for_model(EMBEDDING_MODEL)
    chunked_results = []
    
    for page_number, text in pages_text:
        # Tokenize the page text
        tokens = encoding.encode(text)
        
        # If page fits within token limit, keep it as one chunk
        if len(tokens) <= chunk_size:
            chunked_results.append((page_number, text))
            continue
            
        # For longer pages, split into overlapping chunks
        position = 0
        while position < len(tokens):
            start_pos = max(0, position - overlap if position > 0 else 0)
            end_pos = min(position + chunk_size, len(tokens))
            
            chunk_tokens = tokens[start_pos:end_pos]
            chunk_text = encoding.decode(chunk_tokens)
            
            # Store chunk with its page number
            chunked_results.append((page_number, chunk_text))
            
            # Move position forward by chunk_size
            position += chunk_size
    
    return chunked_results

async def __calculate_embeddings(client: OpenAI, documents: List[str], batch_size: int = 20) -> List[List[float]]:
    """
    Get embeddings for text chunks using OpenAI's API.

    Args:
        client: OpenAI client instance
        documents: List of text chunks to embed
        batch_size: Number of chunks to process at once
    
    Returns: List of embedding vectors (each vector is List[float])
    """
    all_embeddings = []
    
    # Process in batches to avoid rate limits
    for i in range(0, len(documents), batch_size):
        batch = documents[i:i+batch_size]
        
        response = client.embeddings.create(
            input=batch,
            model=EMBEDDING_MODEL
        )
        
        # Extract embeddings from response
        batch_embeddings = [item.embedding for item in response.data]
        all_embeddings.extend(batch_embeddings)
    
    return all_embeddings

def save_embeddings_to_csv(file_path: str, document_name: str, page_numbers: List[int], embeddings: List[List[float]], contexts: List[str]):
    """
    Cache embeddings to CSV for faster future lookups.
    
    CSV Format:
    document_name, page_number, embedding, context
    
    Args:
        file_path: Where to save the CSV
        document_name: Identifier for the source document
        page_numbers: List of page numbers for each chunk
        embeddings: List of embedding vectors
        contexts: List of text chunks
    """
    with open(file_path, 'w', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        # Write header
        writer.writerow(['document_name', 'page_number', 'embedding', 'context'])
        
        # Write data rows
        for page_num, embedding, context in zip(page_numbers, embeddings, contexts):
            # Convert embedding list to string
            embedding_str = str(embedding)
            writer.writerow([document_name, page_num, embedding_str, context])

def load_embeddings_from_csv(file_path: str) -> List[dict]:
    """
    Load previously cached embeddings from CSV.
    
    Returns: List of dicts with keys:
        - document_name: str
        - page_number: int  
        - embedding: List[float]
        - context: str
    """
    embeddings_data = []
    
    with open(file_path, 'r', encoding='utf-8') as file:
        reader = csv.reader(file)
        # Skip header
        next(reader)
        
        for row in reader:
            document_name, page_number, embedding_str, context = row
            # Convert embedding string back to list of floats
            embedding = eval(embedding_str)  # Safe since we control the CSV content
            
            embeddings_data.append({
                'document_name': document_name,
                'page_number': int(page_number),
                'embedding': embedding,
                'context': context
            })
    
    return embeddings_data
