import asyncio
import os
from typing import (
    Any,
    Iterable,
    Optional,
    Type,
    TypeVar,
)

from aiobotocore.config import AioConfig
from aiobotocore.session import get_session
from botocore.exceptions import ClientError
from pydantic import BaseModel

from trendsetter.example_service.infrastructure.mock_service_models import MockConfig


T = TypeVar("T", bound=BaseModel)


def _dereference_schema(schema: dict) -> dict:
    """
    Recursively dereference $ref in JSON schema by inlining definitions from $defs.
    Also adds additionalProperties: false to all object types (required by Bedrock).
    """
    defs = schema.get("$defs", schema.get("definitions", {}))

    def resolve(obj):
        if isinstance(obj, dict):
            if "$ref" in obj:
                ref_path = obj["$ref"]
                # Handle #/$defs/ModelName or #/definitions/ModelName
                if ref_path.startswith("#/$defs/"):
                    ref_name = ref_path.split("/")[-1]
                    if ref_name in defs:
                        # Recursively resolve the referenced definition
                        return resolve(defs[ref_name].copy())
                elif ref_path.startswith("#/definitions/"):
                    ref_name = ref_path.split("/")[-1]
                    if ref_name in defs:
                        return resolve(defs[ref_name].copy())
                return obj
            else:
                resolved_obj = {k: resolve(v) for k, v in obj.items()}
                # Add additionalProperties: false to all object types
                if resolved_obj.get("type") == "object":
                    resolved_obj["additionalProperties"] = False
                return resolved_obj
        elif isinstance(obj, list):
            return [resolve(item) for item in obj]
        else:
            return obj

    result = resolve(schema)
    assert isinstance(result, dict)
    return result


class BaseAiService():

    def __init__(self, config: MockConfig):

        self._session = get_session()
        self._region = config.aws_region
        self.aws_bearer_token_bedrock = config.aws_bedrock_bearer_token
        self._max_retries = 5
        self._backoff_base = 1
        self._model_id = config.aws_bedrock_model_id
        self._temperature = config.llm_temperature
        self._client = None
        self._client_context = None
        self._client_lock = asyncio.Lock()

        # Set bearer token as environment variable for boto3 to pick up automatically
        if self.aws_bearer_token_bedrock:
            os.environ['AWS_BEARER_TOKEN_BEDROCK'] = self.aws_bearer_token_bedrock

    async def _get_client(self) -> Any:
        """Get or create the Bedrock client (lazy initialization with reuse)."""
        async with self._client_lock:
            if self._client is None:
                # When using bearer token, don't pass IAM credentials - let boto use the env var
                client_kwargs = {
                    "region_name": self._region,
                    "endpoint_url": f"https://bedrock-runtime.{self._region}.amazonaws.com",
                    "config": AioConfig(
                        read_timeout=300,
                        retries={"max_attempts": 3, "mode": "adaptive"},
                    ),
                }

                self._client_context = self._session.create_client(
                    "bedrock-runtime",
                    **client_kwargs,
                )
                self._client = await self._client_context.__aenter__()
            return self._client

    async def close(self):
        """Close the Bedrock client and release resources."""
        if self._client_context is not None:
            await self._client_context.__aexit__(None, None, None)
            self._client_context = None
            self._client = None

    async def _parse(
            self,
            response_text: str,
            response_format: Type[T],
    ) -> T:
        """
        Use Converse API with tool use for structured JSON output.
        """
        print(f"\n[_parse] response_format={response_format.__name__}")
        print(
            f"[_parse] response_text length={len(response_text) if response_text else 'None'}")
        model_id = self._model_id

        # Build JSON schema from Pydantic model
        schema = response_format.model_json_schema()
        dereferenced_schema = _dereference_schema(schema)
        dereferenced_schema.pop("title", None)
        dereferenced_schema.pop("$defs", None)
        dereferenced_schema.pop("definitions", None)

        # Define a tool with the schema for structured output
        tool_name = "extract_structured_data"
        tool_config = {
            "tools": [
                {
                    "toolSpec": {
                        "name": tool_name,
                        "description": "Extract and return structured data from the provided text.",
                        "inputSchema": {
                            "json": dereferenced_schema,
                        },
                    },
                },
            ],
            "toolChoice": {
                "tool": {
                    "name": tool_name,
                },
            },
        }

        prompt = f"Extract structured data from this text and return it using the extract_structured_data tool: {response_text}"
        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "text": prompt,
                    },
                ],
            },
        ]

        request_params = {
            "modelId": model_id,
            "messages": messages,
            "inferenceConfig": {
                "temperature": self._temperature,
            },
            "toolConfig": tool_config,
        }

        retries = 0
        while retries < self._max_retries:
            try:
                client = await self._get_client()
                response = await client.converse(**request_params)

                usage = response.get("usage", {})
                output = response.get("output", {})
                message = output.get("message", {})
                content_blocks = message.get("content", [])

                # Extract tool use content from response
                for block in content_blocks:
                    if "toolUse" in block:
                        tool_input = block["toolUse"].get("input", {})
                        return response_format.model_validate(tool_input)

                return response_format()

            except ClientError as e:
                error_code = e.response.get("Error", {}).get("Code", "")
                if error_code == "ThrottlingException":
                    retries += 1
                    wait_time = self._backoff_base * (2 ** (retries - 1))
                    await asyncio.sleep(wait_time)
                else:
                    return response_format()
            except Exception as e:
                print(f"[_parse] Exception: {e}")
                return response_format()

        return response_format()

    async def _process(
            self,
            messages: Iterable[dict[str, str]],
            custom_model_id: Optional[str] = None,
    ) -> str | None:
        """
        Parse messages using AWS Bedrock Converse API.
        Returns raw text response, stripping markdown wrappers if present.
        """
        print(f"\n[_process] model={custom_model_id or self._model_id}")
        model_id = custom_model_id or self._model_id

        # Separate system messages from user/assistant messages
        messages_list = list(messages)
        system_content = []
        conversation_messages = []

        for msg in messages_list:
            if msg.get("role") == "system":
                content = msg.get("content")
                if isinstance(content, list):
                    system_content.extend(content)
                elif isinstance(content, str):
                    system_content.append({"text": content})
                else:
                    system_content.append(content)
            else:
                conversation_messages.append(msg)

        retries = 0
        while retries < self._max_retries:
            try:
                request_params = {
                    "modelId": model_id,
                    "messages": conversation_messages,
                    "inferenceConfig": {
                        "temperature": self._temperature,
                    },
                }

                # Add system content if present
                if system_content:
                    request_params["system"] = system_content

                client = await self._get_client()
                response = await client.converse(**request_params)

                output = response.get("output", {})
                message = output.get("message", {})
                content_blocks = message.get("content", [])

                # Extract text response
                raw_text = None
                for block in content_blocks:
                    if "text" in block:
                        raw_text = block["text"].strip()
                        break

                if not raw_text:
                    print("[_process] no text in response")
                    return None

                print(f"[_process] got response, length={len(raw_text)}")
                return raw_text

            except ClientError as e:
                error_code = e.response.get("Error", {}).get("Code", "")
                print(f"[_process] ClientError: {error_code} — {e}")
                if error_code == "ThrottlingException":
                    retries += 1
                    wait_time = self._backoff_base * (2 ** (retries - 1))
                    print(
                        f"[_process] throttled, retry {retries}/{self._max_retries} in {wait_time}s")
                    await asyncio.sleep(wait_time)
                else:
                    return None
            except Exception as e:
                print(f"[_process] Exception: {e}")
                return None

        return None
