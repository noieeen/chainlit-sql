import os
import chainlit as cl
from chainlit.data.sql_alchemy import SQLAlchemyDataLayer
from helpers.supabase_storage_client import SupabaseS3StorageClient


from openai import AsyncAzureOpenAI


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


settings = {
    "temperature": 0,
    "max_tokens": 500,
    "top_p": 1,
    "frequency_penalty": 0,
    "presence_penalty": 0,
    "stop": ["```"],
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


@cl.step(type="tool")
async def tool():
    # Fake tool
    await cl.sleep(2)
    return "Response from the tool!"


@cl.on_message  # this function will be called every time a user inputs a message in the UI
async def main(message: cl.Message):
    # """
    # This function is called every time a user inputs a message in the UI.
    # It sends back an intermediate response from the tool, followed by the final answer.

    # Args:
    #     message: The user's message.

    # Returns:
    #     None.
    # """

    response = await client.chat.completions.create(
        model=deployment,
        messages=[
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
        ],
        **settings,
    )
    # _record_usage(response, started_at=started, label="initial")
    # sql = (response.choices[0].message.content or "").strip().strip("`")

    # Call the tool
    # tool_res = await tool()

    resp_content = response.choices[0].message.content
    if resp_content != "NO_DATA":
        resp_content = f"```sql\n{resp_content}\n```\n\n"

    await cl.Message(content=resp_content).send()
