from trendsetter.example_service.infrastructure.mock_service_models import MockConfig


def get_config():
    config: MockConfig = MockConfig(
        aws_region='secret',
        aws_bedrock_bearer_token='secret',
        aws_bedrock_model_id='secret',
        llm_temperature=1.0)
    return config
