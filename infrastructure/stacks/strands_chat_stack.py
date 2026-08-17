"""CDK stack: Lambda/API backend + S3/CloudFront frontend."""

from __future__ import annotations

from pathlib import Path

from aws_cdk import (
    CfnOutput,
    Duration,
    RemovalPolicy,
    Stack,
    aws_apigatewayv2 as apigwv2,
    aws_apigatewayv2_integrations as apigwv2_integrations,
    aws_cloudfront as cloudfront,
    aws_cloudfront_origins as origins,
    aws_iam as iam,
    aws_lambda as lambda_,
    aws_logs as logs,
    aws_s3 as s3,
    aws_s3_deployment as s3deploy,
)
from constructs import Construct

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
FRONTEND_DIST = REPO_ROOT / "frontend" / "dist"


class StrandsChatStack(Stack):
    """Deploy the Strands chat MVP backend and static frontend."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        bedrock_model_id: str,
        knowledge_provider: str = "local",
        bedrock_knowledge_base_id: str | None = None,
        allowed_origins: str = "",
        backend_code: lambda_.Code | None = None,
        use_docker_image: bool = True,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        region = Stack.of(self).region
        account = Stack.of(self).account

        environment = {
            # AWS_REGION is reserved/injected by Lambda; do not set it here.
            "BEDROCK_MODEL_ID": bedrock_model_id,
            "KNOWLEDGE_PROVIDER": knowledge_provider,
            "BEDROCK_KNOWLEDGE_BASE_ID": bedrock_knowledge_base_id or "",
            "ALLOWED_ORIGINS": allowed_origins or "https://placeholder.invalid",
            "EXTERNAL_API_BASE_URL": "",
            "EXTERNAL_API_TIMEOUT_SECONDS": "10",
            "LOG_LEVEL": "INFO",
        }

        log_group = logs.LogGroup(
            self,
            "ChatBackendLogGroup",
            retention=logs.RetentionDays.ONE_WEEK,
            removal_policy=RemovalPolicy.DESTROY,
        )

        # Backend Lambda from Docker image (Dockerfile.lambda + Mangum).
        # Mangum is used instead of Lambda Web Adapter so the image stays a
        # single Python process with a standard Lambda handler entrypoint.
        # Tests can pass use_docker_image=False with inline Code to avoid Docker.
        if use_docker_image:
            backend_fn = lambda_.DockerImageFunction(
                self,
                "ChatBackendFunction",
                code=lambda_.DockerImageCode.from_image_asset(
                    directory=str(BACKEND_DIR),
                    file="Dockerfile.lambda",
                ),
                memory_size=1024,
                timeout=Duration.seconds(60),
                environment=environment,
                log_group=log_group,
            )
        else:
            if backend_code is None:
                raise ValueError("backend_code is required when use_docker_image=False")
            backend_fn = lambda_.Function(
                self,
                "ChatBackendFunction",
                runtime=lambda_.Runtime.PYTHON_3_12,
                handler="index.handler",
                code=backend_code,
                memory_size=1024,
                timeout=Duration.seconds(60),
                environment=environment,
                log_group=log_group,
            )

        # Bedrock invoke permissions.
        # Model ARNs vary by foundation model vs inference profile. We scope by
        # region/account where possible and include both model and inference-profile
        # ARN shapes for the configured ID. Documented limitation: cross-region
        # inference profiles may require additional ARNs.
        model_resources = [
            f"arn:aws:bedrock:{region}:{account}:foundation-model/*",
            f"arn:aws:bedrock:{region}::foundation-model/{bedrock_model_id}",
            f"arn:aws:bedrock:{region}:{account}:inference-profile/{bedrock_model_id}",
            f"arn:aws:bedrock:{region}:{account}:application-inference-profile/*",
        ]
        backend_fn.add_to_role_policy(
            iam.PolicyStatement(
                sid="BedrockInvokeModel",
                actions=[
                    "bedrock:InvokeModel",
                    "bedrock:InvokeModelWithResponseStream",
                ],
                resources=model_resources,
            )
        )

        if knowledge_provider == "bedrock" and bedrock_knowledge_base_id:
            kb_arn = (
                f"arn:aws:bedrock:{region}:{account}:"
                f"knowledge-base/{bedrock_knowledge_base_id}"
            )
            backend_fn.add_to_role_policy(
                iam.PolicyStatement(
                    sid="BedrockRetrieve",
                    actions=["bedrock:Retrieve"],
                    resources=[kb_arn],
                )
            )

        http_api = apigwv2.HttpApi(
            self,
            "ChatHttpApi",
            api_name="strands-chat-api",
            description="Strands Chat MVP HTTP API",
            cors_preflight=apigwv2.CorsPreflightOptions(
                allow_headers=["Content-Type", "X-Request-ID"],
                allow_methods=[
                    apigwv2.CorsHttpMethod.GET,
                    apigwv2.CorsHttpMethod.POST,
                    apigwv2.CorsHttpMethod.OPTIONS,
                ],
                allow_origins=self._parse_origins(allowed_origins),
                max_age=Duration.days(1),
            ),
        )

        integration = apigwv2_integrations.HttpLambdaIntegration(
            "BackendIntegration",
            backend_fn,
        )
        for path, methods in (
            ("/health", [apigwv2.HttpMethod.GET]),
            ("/api/config", [apigwv2.HttpMethod.GET]),
            ("/api/chat", [apigwv2.HttpMethod.POST]),
        ):
            http_api.add_routes(path=path, methods=methods, integration=integration)

        # After API URL is known, update CORS origins for the frontend URL if needed.
        # Callers should pass allowedOrigins including the CloudFront URL after first deploy
        # or use a known custom value via context.

        website_bucket = s3.Bucket(
            self,
            "FrontendBucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            versioned=False,
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )

        oac = cloudfront.S3OriginAccessControl(
            self,
            "FrontendOAC",
            signing=cloudfront.Signing.SIGV4_ALWAYS,
        )

        response_headers = cloudfront.ResponseHeadersPolicy(
            self,
            "FrontendSecurityHeaders",
            security_headers_behavior=cloudfront.ResponseSecurityHeadersBehavior(
                content_type_options=cloudfront.ResponseHeadersContentTypeOptions(
                    override=True
                ),
                frame_options=cloudfront.ResponseHeadersFrameOptions(
                    frame_option=cloudfront.HeadersFrameOption.DENY,
                    override=True,
                ),
                referrer_policy=cloudfront.ResponseHeadersReferrerPolicy(
                    referrer_policy=cloudfront.HeadersReferrerPolicy.STRICT_ORIGIN_WHEN_CROSS_ORIGIN,
                    override=True,
                ),
                strict_transport_security=cloudfront.ResponseHeadersStrictTransportSecurity(
                    access_control_max_age=Duration.seconds(31536000),
                    include_subdomains=True,
                    override=True,
                ),
                xss_protection=cloudfront.ResponseHeadersXSSProtection(
                    protection=True,
                    mode_block=True,
                    override=True,
                ),
            ),
            custom_headers_behavior=cloudfront.ResponseCustomHeadersBehavior(
                custom_headers=[
                    cloudfront.ResponseCustomHeader(
                        header="Content-Security-Policy",
                        value=(
                            "default-src 'self'; "
                            "img-src 'self' data:; "
                            "style-src 'self' 'unsafe-inline'; "
                            "script-src 'self'; "
                            f"connect-src 'self' {http_api.api_endpoint}; "
                            "frame-ancestors 'none'; "
                            "base-uri 'self'"
                        ),
                        override=True,
                    )
                ]
            ),
        )

        distribution = cloudfront.Distribution(
            self,
            "FrontendDistribution",
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.S3BucketOrigin.with_origin_access_control(
                    website_bucket,
                    origin_access_control=oac,
                ),
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                allowed_methods=cloudfront.AllowedMethods.ALLOW_GET_HEAD_OPTIONS,
                cached_methods=cloudfront.CachedMethods.CACHE_GET_HEAD_OPTIONS,
                response_headers_policy=response_headers,
                compress=True,
            ),
            default_root_object="index.html",
            error_responses=[
                cloudfront.ErrorResponse(
                    http_status=403,
                    response_http_status=200,
                    response_page_path="/index.html",
                    ttl=Duration.minutes(1),
                ),
                cloudfront.ErrorResponse(
                    http_status=404,
                    response_http_status=200,
                    response_page_path="/index.html",
                    ttl=Duration.minutes(1),
                ),
            ],
        )

        if FRONTEND_DIST.exists() and any(FRONTEND_DIST.iterdir()):
            s3deploy.BucketDeployment(
                self,
                "DeployFrontend",
                sources=[s3deploy.Source.asset(str(FRONTEND_DIST))],
                destination_bucket=website_bucket,
                distribution=distribution,
                distribution_paths=["/*"],
            )

        # Wire backend CORS to CloudFront origin when caller did not override.
        if not allowed_origins:
            frontend_origin = f"https://{distribution.distribution_domain_name}"
            backend_fn.add_environment("ALLOWED_ORIGINS", frontend_origin)

        CfnOutput(self, "ApiUrl", value=http_api.api_endpoint, description="HTTP API URL")
        CfnOutput(
            self,
            "CloudFrontUrl",
            value=f"https://{distribution.distribution_domain_name}",
            description="CloudFront website URL",
        )
        CfnOutput(
            self,
            "FrontendBucketName",
            value=website_bucket.bucket_name,
            description="Frontend S3 bucket name",
        )
        CfnOutput(
            self,
            "LambdaFunctionName",
            value=backend_fn.function_name,
            description="Backend Lambda function name",
        )

    @staticmethod
    def _parse_origins(allowed_origins: str) -> list[str]:
        origins_list = [item.strip() for item in allowed_origins.split(",") if item.strip()]
        if not origins_list:
            # Placeholder until CloudFront URL is known; avoid "*" in production.
            return ["https://placeholder.invalid"]
        if "*" in origins_list:
            raise ValueError(
                "Wildcard CORS origin '*' is not allowed. "
                "Provide explicit origins via allowedOrigins."
            )
        return origins_list
