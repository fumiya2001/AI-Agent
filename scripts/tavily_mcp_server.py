import os
from dotenv import load_dotenv, find_dotenv
from mcp.server.fastmcp import FastMCP
from tavily import TavilyClient

load_dotenv(find_dotenv())

tavily_client = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))

mcp = FastMCP("custom-tavily-search")

@mcp.tool()
def search_web(query: str, max_results: int = 2) -> str:
    """
    Search the web using Tavily API.
    
    Args: 
        query: Search query string
        max_results: Maximum number of results to return (default: 2)
        
    Returns:
        Search results as formatted string"""
    try: 
        response = tavily_client.search(query, max_results=max_results)
        results = response.get("results", [])
        return "\n\n".join(
            f"Title: {r['title']}\nURL: {r['url']}\nContent: {r['content']}" for r in results
        )
    except Exception as e:  # noqa: BLE001
        return f"Error: Search failed - {e}"

if __name__ == "__main__":
    mcp.run(transport='stdio')