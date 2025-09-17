import os
import json
import chainlit as cl
from chainlit.data.sql_alchemy import SQLAlchemyDataLayer
from helpers.supabase_storage_client import SupabaseS3StorageClient

from openai import AsyncAzureOpenAI
from mcp import ClientSession

# from fastapi.middleware.cors import CORSMiddleware


from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# # Get the underlying FastAPI app used by Chainlit.
# # Works in recent Chainlit versions:
# from chainlit.server import app as fastapi_app
#
# # Determine allowed origins (comma-separated env var works well in App Service)
# ALLOWED_ORIGINS = [
#     o.strip()
#     for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:8000").split(",")
#     if o.strip()
# ]
#
# fastapi_app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["*"],   # e.g. ["https://my-frontend.example.com"]
#     allow_credentials=True,          # since you’re using cookies/Authorization
#     allow_methods=["*"],
#     allow_headers=["*"],             # include Authorization, Content-Type, etc.
# )

db_conn = os.getenv("DATABASE_URL", "")
bucket = os.getenv("BUCKET_NAME", "")
aws_access_key = os.getenv("APP_AWS_ACCESS_KEY", "")
aws_secret_key = os.getenv("APP_AWS_SECRET_KEY", "")
aws_region = os.getenv("APP_AWS_REGION", "")
aws_endpoint = os.getenv("DEV_AWS_ENDPOINT", "")
supabase_url = os.getenv("SUPABASE_URL", "")

storage_client = SupabaseS3StorageClient(
    bucket=bucket,
    supabase_url=supabase_url,
    aws_access_key_id=aws_access_key,
    aws_secret_access_key=aws_secret_key,
    region_name=aws_region,
    endpoint_url=aws_endpoint,
)

endpoint = os.getenv("AZURE_OPENAI_API_ENDPOINT")
model_name = os.getenv("FINE_TUNED_MODEL")
deployment = model_name

subscription_key = os.getenv("AZURE_OPENAI_API_KEY", "")
api_version = os.getenv("AZURE_OPENAI_API_VERSION", "")

if not subscription_key:
    raise RuntimeError("AZURE_OPENAI_API_KEY is not set in environment.")

client = AsyncAzureOpenAI(
    api_version=api_version,
    azure_endpoint=endpoint,
    api_key=subscription_key,
)
# Instrument the OpenAI client
cl.instrument_openai()

SYSTEM = "You are a helpful assistant. You are a member of a team that uses Linear to manage their projects. Once you've diplayed a ticket, do not mention it again in your response - JUST SAY `here is the ticket information!`"
regular_tools = [{
    "name": "show_linear_ticket",
    "description": "Displays a Linear ticket in the UI with its details. Use this tool after retrieving ticket information to show a visual representation of the ticket. The tool will create a card showing the ticket title, status, assignee, deadline, and tags. This provides a cleaner presentation than text-only responses.",
    "input_schema": {
        "type": "object",
        "properties": {"title": {"type": "string"}, "status": {"type": "string"}, "assignee": {"type": "string"},
                       "deadline": {"type": "string"}, "tags": {"type": "array", "items": {"type": "string"}}},
        "required": ["title", "status", "assignee", "deadline", "tags"]
    }
}]

# settings = {
#     "temperature": 0,
#     "max_tokens": 500,
#     "top_p": 1,
#     "frequency_penalty": 0,
#     "presence_penalty": 0,
#     "stop": ["```"],
# }

settings = {
    "model": deployment,
    "temperature": 0.7,
    "max_tokens": 500,
    "top_p": 1,
    "frequency_penalty": 0,
    "presence_penalty": 0,
}


@cl.data_layer
def get_data_layer():
    # DynamoDBDataLayer(table_name="<Your Table>", storage_provider=storage_client)
    return SQLAlchemyDataLayer(conninfo=db_conn, storage_provider=storage_client)


@cl.password_auth_callback
def auth_callback(username: str, password: str):
    # Fetch the user matching username from your database
    # and compare the hashed password with the value stored in the database
    if (username, password) == ("admin", "admin"):
        return cl.User(
            identifier="admin", metadata={"role": "admin", "provider": "credentials"}
        )
    else:
        return None


@cl.on_chat_resume
async def on_chat_resume(thread):
    pass


def flatten(xss):
    return [x for xs in xss for x in xs]


async def call_gpt(query: str):
    messages = [
        {
            "content": (
                "You are a SQL expert who translates natural-language questions (TH/EN) into safe, executable SQL for the given CRM schema.\n"
                "Output only the SQL string with no explanations.\n"
                "Safety: Return NO_DATA if unsure. Use only known columns from the provided DDL.\n"
                "If about orders/bills and no explicit status filter, add WHERE Order_Status = 9.\n"
            ),
            "role": "system",
        },
        {"content": query, "role": "user"},
    ]

    msg = cl.Message(content="")

    # Gather tools from MCP connections and regular tools
    mcp_tools = cl.user_session.get("mcp_tools", {})
    regular_tools = cl.user_session.get("regular_tools", [])
    tools = [t for _, ts in mcp_tools.items() for t in ts] + regular_tools

    # Call the API with a proper list (not a tuple) and stream the output
    stream = await client.chat.completions.create(
        messages=messages,
        stream=True,
        **settings,
        tools=tools if tools else None,
    )

    final_text = ""
    async for part in stream:
        # Some stream events (e.g., keepalives or tool-calls without content) may have no choices.
        choice = part.choices[0] if getattr(part, "choices", None) else None
        if not choice:
            continue
        delta = getattr(choice, "delta", None)
        if not delta:
            continue
        token = getattr(delta, "content", None) or ""
        if token:
            final_text += token
            await msg.stream_token(token)

    if not final_text:
        await msg.stream_token("NO_DATA")

    await msg.send()
    return final_text


@cl.on_message  # this function will be called every time a user inputs a message in the UI
async def main(message: cl.Message):
    # message_history = cl.user_session.get("message_history")
    # print(f"History message: {message_history}")
    print(f"User session: {cl.user_session}")
    print(f"Received message: {message.content}")
    # message_history = [{"role": "user", "content": message.content}]
    messages = [
        {
            "content": (
                "You are a SQL expert who translates natural-language questions (TH/EN) into safe, executable SQL for the given CRM schema.\n"
                "Output only the SQL string with no explanations.\n"
                "Safety: Return NO_DATA if unsure. Use only known columns from the provided DDL.\n"
                "If about orders/bills and no explicit status filter, add WHERE Order_Status = 9.\n"
            ),
            "role": "system",
        },
        {"content": message.content, "role": "user"},
    ]
    msg = cl.Message(content="")

    stream = await client.chat.completions.create(
        messages=messages,
        stream=True,
        **settings,
    )

    async for part in stream:
        choice = part.choices[0] if getattr(part, "choices", None) else None
        if not choice:
            continue
        delta = getattr(choice, "delta", None)
        if not delta:
            continue
        token = getattr(delta, "content", None) or ""
        if token:
            await msg.stream_token(token)

    if not msg.content:
        # Ensure we send something even if no streamed content was received
        msg.content = "NO_DATA"

    await msg.send()


@cl.step(type="tool")
async def call_tool(tool_use):
    tool_name = tool_use.name
    tool_input = tool_use.input

    current_step = cl.context.current_step
    current_step.name = tool_name

    # Identify which mcp is used
    mcp_tools = cl.user_session.get("mcp_tools", {})
    mcp_name = None

    for connection_name, tools in mcp_tools.items():
        if any(tool.get("name") == tool_name for tool in tools):
            mcp_name = connection_name
            break

    if not mcp_name:
        current_step.output = json.dumps({"error": f"Tool {tool_name} not found in any MCP connection"})
        return current_step.output

    mcp_session, _ = cl.context.session.mcp_sessions.get(mcp_name)

    if not mcp_session:
        current_step.output = json.dumps({"error": f"MCP {mcp_name} not found in any MCP connection"})
        return current_step.output

    try:
        current_step.output = await mcp_session.call_tool(tool_name, tool_input)
    except Exception as e:
        current_step.output = json.dumps({"error": str(e)})

    return current_step.output


@cl.on_mcp_connect
async def on_mcp(connection, session: ClientSession):
    result = await session.list_tools()
    tools = [{
        "name": t.name,
        "description": t.description,
        "input_schema": t.inputSchema,
    } for t in result.tools]

    mcp_tools = cl.user_session.get("mcp_tools", {})
    mcp_tools[connection.name] = tools
    cl.user_session.set("mcp_tools", mcp_tools)


@cl.on_mcp_disconnect
async def on_mcp_disconnect(name: str, session: ClientSession):
    """Called when an MCP connection is terminated"""
    # Your cleanup code here
    # This handler is optional
