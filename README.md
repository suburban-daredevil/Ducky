# Ducky - AI-Powered Software Developer Assistant

Ducky is an AI-powered assistant designed to help developers deliver software faster and better. It's built with Streamlit and leverages LLM technology to provide instant answers to software development and coding questions.

## Features

- **Quick Chat**: Get instant answers to your software development and coding questions
- **RAG Integration**: Ask questions about "The Pragmatic Programmer" book with context-aware responses
- **Interactive UI**: User-friendly interface built with Streamlit

## Prerequisites

- Python 3.12 or higher
- pip (Python package installer)
- poppler-utils (for PDF processing)

## Running with Docker (Recommended)

The easiest way to run the application is using Docker, which handles all dependencies and environment setup for you.

1. Clone the repository:
   ```bash
   git clone https://git.cs.vt.edu/sriramsrinivasan/cs5740-project6.git
   cd cs5740-project6
   ```

2. Build and run the Docker container:
   ```bash
   docker build -t cs5740-project6 .
   docker run -p 8501:8501 -v .:/app cs5740-project6
   ```

The application will be available at http://localhost:8501

## Alternative: Local Installation

If you prefer not to use Docker, you can run the application locally:

1. Clone the repository:
   ```bash
   git clone https://git.cs.vt.edu/sriramsrinivasan/cs5740-project6.git
   cd cs5740-project6
   ```

2. Install the required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Install poppler-utils (for PDF processing):
   - On Ubuntu/Debian: `sudo apt-get install poppler-utils`
   - On macOS: `brew install poppler`
   - On Windows: Download from [poppler for Windows](http://blog.alivate.com.au/poppler-windows/) and add to PATH

4. Run the application:
   ```bash
   streamlit run 🏠_Home.py
   ```

The application will be available at http://localhost:8501

## Usage

1. **Quick Chat**: Ask any software development or coding question in the chat input
2. **Ask the Pragmatic Programmer book**: Check the "Ask the Pragmatic Programmer book?" checkbox to query the book directly
3. **View Evidence**: When asking about the book, you can expand the evidence section to see the relevant page

## Troubleshooting

- **Authentication Error**: If you encounter an "Invalid credentials" error, ensure your API key is correctly formatted
- **PDF Processing Error**: Make sure poppler-utils is installed correctly
- **Missing Dependencies**: Run `pip install -r requirements.txt` to ensure all dependencies are installed

## License

This project is licensed under the MIT License - see the LICENSE file for details.
