"""
LLM helper for Pivot Paşa - AWS Bedrock Claude integration
"""
import json
import os
import boto3
from botocore.config import Config


def get_bedrock_client():
    """Create and return AWS Bedrock Runtime client"""
    return boto3.client(
        service_name="bedrock-runtime",
        region_name=os.getenv("AWS_DEFAULT_REGION", "us-east-1"),
        aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
        aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
        config=Config(read_timeout=120, retries={"max_attempts": 3}),
    )


def ask_claude(prompt: str, system_prompt: str = None) -> str:
    """
    Send a prompt to Claude via AWS Bedrock and get response.
    
    Args:
        prompt: User message/question
        system_prompt: Optional system instructions
    
    Returns:
        Claude's response text
    """
    client = get_bedrock_client()
    
    messages = [
        {
            "role": "user",
            "content": prompt,
        }
    ]
    
    body = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": int(os.getenv("LLM_MAX_TOKENS", 2000)),
        "temperature": float(os.getenv("LLM_TEMPERATURE", 0.2)),
        "messages": messages,
    }
    
    if system_prompt:
        body["system"] = system_prompt
    
    try:
        response = client.invoke_model(
            modelId=os.getenv("BEDROCK_MODEL_ID", "anthropic.claude-3-haiku-20240307-v1:0"),
            body=json.dumps(body),
        )
        
        response_body = json.loads(response["body"].read())
        result = response_body["content"][0]["text"]
        print(f"[LLM Response] Length: {len(result)} chars")
        return result
    
    except Exception as e:
        import traceback
        error_details = traceback.format_exc()
        print(f"[LLM Error]\n{error_details}")
        raise Exception(f"Claude API error: {str(e)}")
