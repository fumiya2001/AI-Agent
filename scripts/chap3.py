import json
import os
import sys
import inspect
import asyncio

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from dotenv import load_dotenv, find_dotenv
from litellm import completion
from tavily import TavilyClient

load_dotenv(find_dotenv())

calculator_tool_definition = {
    "type": "function",
    "function": {
        "name": "calculator",
        "description": "Perform basic arithmetic operations.",
        "parameters": {
            "type": "object",
            "properties": {
                "operator": {
                    "type": "string",
                    "description": "Arithmetic operation to perform",
                    "enum": ["add", "subtract", "multiply", "divide"]
                },
                "first_number": {
                    "type": "number",
                    "description": "First number for the calculation"
                },
                "second_number": {
                    "type": "number",
                    "description": "Second number for the calculation"
                }
            },
            "required": ["operator", "first_number", "second_number"],
        }
    }
}

def calculator(operator: str, first_number: float, second_number: float) -> float:
    if operator == "add":
        return first_number + second_number
    elif operator == "subtract":
        return first_number - second_number
    elif operator == "multiply":
        return first_number * second_number
    elif operator == "divide":
        if second_number == 0:
            raise ValueError("Cannot divide by zero.")
        return first_number / second_number
    else:
        raise ValueError(f"Invalid operator: {operator}")

tools = [calculator_tool_definition]

# response_without_tool = completion(
#     model="gpt-6-luna",
#     messages=[
#         {"role": "user", "content": "What is the capital of South Korea?"}
#     ],
#     tools=tools,
#     reasoning_effort="none",
#     allowed_openai_params=["reasoning_effort"]
# )

# print(response_without_tool.choices[0].message.content)
# print(response_without_tool.choices[0].message.tool_calls)



## build web-research agent
tavily_client = TavilyClient(os.getenv("TAVILY_API_KEY"))

def search_web(query: str, max_results: int = 2, topic: str = "general", time_range: str | None = None) -> list | str:
    try: 
        response = tavily_client.search(query, max_results=max_results, topic=topic, time_range=time_range)
        return response.get("results")
    except Exception as e:  # noqa: BLE001
        return f"Error: Search failed - {e}"

#print(search_web("Kipchoge's marathon world record"))

def function_to_input_schema(func) -> dict:
    type_map = {
        str: "string",
        int: "integer",
        float: "number",
        bool: "boolean",
        list: "array",
        dict: "object",
        type(None): "null"}

    try:
        signature = inspect.signature(func)
    except ValueError as e:
        raise ValueError(f"Failed to get signature for function {func.__name__}: {e!s}")

    parameters = {}
    for param in signature.parameters.values():
        try:
            param_type = type_map.get(param.annotation, "string")
        except KeyError as e:
            raise KeyError(f"Unknown type annotation {param.annotation} for parameter {param.name}: {e!s}")
        parameters[param.name] = {"type": param_type}
    required = [param.name for param in signature.parameters.values() if param.default == inspect._empty]

    return {
        "type": "object",
        "properties": parameters,
        "required": required}

print(function_to_input_schema(search_web))

def format_tool_definition(name: str, description: str, parameters: dict) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": parameters
        }
    }

def function_to_tool_definition(func) -> dict:
    return format_tool_definition(
        func.__name__,
        func.__doc__ or " ",
        function_to_input_schema(func)
    )

def mcp_tools_to_openai_format(mcp_tools) -> list[dict]:
    """Convert MCP tool definitions to OpenAI tool format."""
    return [
        format_tool_definition(
            name=tool.name,
            description=tool.description,
            parameters=tool.inputSchema
        )
        for tool in mcp_tools.tools
    ]

search_tool_definition = function_to_tool_definition(search_web)

def tool_execution(tool_box, tool_call):
    function_name = tool_call.function.name
    function_args = json.loads(tool_call.function.arguments)

    tool_result = tool_box[function_name](**function_args)
    return tool_result

def simple_agent_loop(system_prompt, question):
    tools = [search_web]
    tool_box = {tool.__name__: tool for tool in tools}
    tool_definitions = [function_to_tool_definition(tool) for tool in tools]

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": question}
    ]
    loop_counter = 0
    while True:
        response = completion(
            model="gpt-6-luna",
            messages=messages,
            tools=tool_definitions,
            reasoning_effort="none",
            allowed_openai_params=["reasoning_effort"]
        )

        assistant_message = response.choices[0].message
        print(assistant_message)
        if assistant_message.tool_calls:
            messages.append(assistant_message)
            for tool_call in assistant_message.tool_calls:
                tool_result = tool_execution(tool_box, tool_call)
                messages.append({"role": "tool", "content": str(tool_result), "tool_call_id": tool_call.id})
                loop_counter += 1
        else:
            return assistant_message.content, loop_counter

system_prompt = "You are a helpful assistant. Use the search tool when you need current information."

result = simple_agent_loop(system_prompt, "Who won the 2025 Nobel Prize in Physics?")

## mcp server example
server_params = StdioServerParameters(
    command = sys.executable,
    args = [ "scripts/tavily_mcp_server.py"],
    env = {"TAVILY_API_KEY": os.getenv("TAVILY_API_KEY")},
)

async def main():
    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            #List avaliable tools
            tools_result = await session.list_tools()
            openai_format_tools = mcp_tools_to_openai_format(tools_result)
            print("Available tools:")
            for tool in openai_format_tools:
                print(tool, "\n")


            # result = await session.call_tool(
            #     "tavily_search",
            #     arguments={"query": "2025 Nobel Physics"}
            # )
            # print("Search result:")
            # print(result)

if __name__ == "__main__":
    asyncio.run(main())