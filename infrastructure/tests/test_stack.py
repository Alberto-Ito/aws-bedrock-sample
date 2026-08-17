"""CDK assertion tests for StrandsChatStack."""

from __future__ import annotations

from aws_cdk import App, Environment, aws_lambda as lambda_
from aws_cdk import assertions
from stacks.strands_chat_stack import StrandsChatStack


def _stack(**overrides) -> StrandsChatStack:
    app = App()
    kwargs = {
        "bedrock_model_id": "amazon.nova-lite-v1:0",
        "knowledge_provider": "local",
        "allowed_origins": "https://example.com",
        "backend_code": lambda_.Code.from_inline(
            "def handler(event, context):\n    return {'statusCode': 200, 'body': 'ok'}\n"
        ),
        "use_docker_image": False,
        "env": Environment(account="111111111111", region="us-east-1"),
    }
    kwargs.update(overrides)
    return StrandsChatStack(app, "TestStack", **kwargs)


def test_stack_resources_and_outputs() -> None:
    stack = _stack()
    template = assertions.Template.from_stack(stack)

    # Backend Lambda plus optional custom-resource Lambdas (e.g. S3 auto-delete).
    assert len(template.find_resources("AWS::Lambda::Function")) >= 1
    template.resource_count_is("AWS::ApiGatewayV2::Api", 1)
    template.has_resource_properties(
        "AWS::S3::Bucket",
        {
            "PublicAccessBlockConfiguration": {
                "BlockPublicAcls": True,
                "BlockPublicPolicy": True,
                "IgnorePublicAcls": True,
                "RestrictPublicBuckets": True,
            }
        },
    )
    template.resource_count_is("AWS::CloudFront::Distribution", 1)

    template.has_resource_properties(
        "AWS::IAM::Policy",
        {
            "PolicyDocument": {
                "Statement": assertions.Match.array_with(
                    [
                        assertions.Match.object_like(
                            {
                                "Action": assertions.Match.any_value(),
                                "Effect": "Allow",
                            }
                        )
                    ]
                )
            }
        },
    )

    outputs = template.find_outputs("*")
    assert "ApiUrl" in outputs
    assert "CloudFrontUrl" in outputs


def test_bedrock_retrieve_policy_when_kb_configured() -> None:
    stack = _stack(
        knowledge_provider="bedrock",
        bedrock_knowledge_base_id="kb-abc123",
    )
    template = assertions.Template.from_stack(stack)
    template.has_resource_properties(
        "AWS::IAM::Policy",
        {
            "PolicyDocument": {
                "Statement": assertions.Match.array_with(
                    [
                        assertions.Match.object_like(
                            {
                                "Action": "bedrock:Retrieve",
                                "Effect": "Allow",
                            }
                        )
                    ]
                )
            }
        },
    )


def test_invoke_model_permissions_present() -> None:
    stack = _stack()
    template = assertions.Template.from_stack(stack)
    template.has_resource_properties(
        "AWS::IAM::Policy",
        {
            "PolicyDocument": {
                "Statement": assertions.Match.array_with(
                    [
                        assertions.Match.object_like(
                            {
                                "Action": [
                                    "bedrock:InvokeModel",
                                    "bedrock:InvokeModelWithResponseStream",
                                ],
                                "Effect": "Allow",
                            }
                        )
                    ]
                )
            }
        },
    )


def test_wildcard_cors_rejected() -> None:
    try:
        _stack(allowed_origins="*")
        raised = False
    except ValueError:
        raised = True
    assert raised
