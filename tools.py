## Importing libraries and files
import os
import json
import requests
from dotenv import load_dotenv
load_dotenv()

from crewai.tools import tool
from langchain_community.document_loaders import PyPDFLoader

## Creating search tool using Serper API
@tool("Search the Internet")
def search_tool(query: str) -> str:
    """Search the internet for current information about a topic using Google Search.

    Args:
        query: The search query string.

    Returns:
        Search results as formatted text.
    """
    api_key = os.getenv("SERPER_API_KEY")
    if not api_key:
        return "Search unavailable: SERPER_API_KEY not configured in .env file."

    url = "https://google.serper.dev/search"
    headers = {"X-API-KEY": api_key, "Content-Type": "application/json"}
    payload = json.dumps({"q": query})

    try:
        response = requests.post(url, headers=headers, data=payload, timeout=10)
        response.raise_for_status()
        data = response.json()

        results = []
        if "organic" in data:
            for item in data["organic"][:5]:
                title = item.get("title", "")
                snippet = item.get("snippet", "")
                link = item.get("link", "")
                results.append(f"Title: {title}\nSnippet: {snippet}\nURL: {link}\n")

        return "\n".join(results) if results else "No results found."
    except Exception as e:
        return f"Search error: {str(e)}"

## Creating custom pdf reader tool
@tool("Read Financial Document")
def read_financial_document(file_path: str = "data/sample.pdf") -> str:
    """Read and extract text content from a financial PDF document.

    Args:
        file_path: Path to the PDF file to read. Defaults to 'data/sample.pdf'.

    Returns:
        The full text content of the financial document.
    """
    loader = PyPDFLoader(file_path=file_path)
    docs = loader.load()

    full_report = ""
    for data in docs:
        # Clean and format the financial document data
        content = data.page_content

        # Remove extra whitespaces and format properly
        while "\n\n" in content:
            content = content.replace("\n\n", "\n")

        full_report += content + "\n"

    return full_report
