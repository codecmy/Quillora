"""CloudFront HTTPS front door in front of the ALB (SSE-safe caching settings)."""
from __future__ import annotations

from constructs import Construct
from aws_cdk import Duration
from aws_cdk import aws_cloudfront as cf
from aws_cdk import aws_cloudfront_origins as origins
from aws_cdk import aws_elasticloadbalancingv2 as elbv2


class Edge(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        alb: elbv2.ApplicationLoadBalancer,
    ) -> None:
        super().__init__(scope, construct_id)

        alb_origin = origins.HttpOrigin(
            alb.load_balancer_dns_name,
            protocol_policy=cf.OriginProtocolPolicy.HTTP_ONLY,
            http_port=80,
            # CloudFront max origin read timeout is 180s (time to first byte);
            # SSE sends a keepalive every ~10s so long streams keep flowing.
            read_timeout=Duration.seconds(180),
            keepalive_timeout=Duration.seconds(180),
            connection_timeout=Duration.seconds(10),
        )

        # Backend already sends X-Accel-Buffering: no; reinforce on /api/*.
        api_headers = cf.ResponseHeadersPolicy(
            self,
            "ApiResponseHeaders",
            custom_headers_behavior=cf.ResponseCustomHeadersBehavior(
                custom_headers=[
                    cf.ResponseCustomHeader(header="X-Accel-Buffering", value="no", override=False),
                ]
            ),
        )

        common_viewer = cf.ViewerProtocolPolicy.REDIRECT_TO_HTTPS
        all_headers = cf.OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER

        self.distribution = cf.Distribution(
            self,
            "Cdn",
            comment="Quillora HTTPS entry point",
            default_root_object="",
            http_version=cf.HttpVersion.HTTP2,
            price_class=cf.PriceClass.PRICE_CLASS_100,
            default_behavior=cf.BehaviorOptions(
                origin=alb_origin,
                viewer_protocol_policy=common_viewer,
                cache_policy=cf.CachePolicy.CACHING_DISABLED,
                origin_request_policy=all_headers,
                allowed_methods=cf.AllowedMethods.ALLOW_ALL,
                compress=False,
            ),
            additional_behaviors={
                "/api/*": cf.BehaviorOptions(
                    origin=alb_origin,
                    viewer_protocol_policy=common_viewer,
                    cache_policy=cf.CachePolicy.CACHING_DISABLED,
                    origin_request_policy=all_headers,
                    allowed_methods=cf.AllowedMethods.ALLOW_ALL,
                    compress=False,
                    response_headers_policy=api_headers,
                ),
                "/assets/*": cf.BehaviorOptions(
                    origin=alb_origin,
                    viewer_protocol_policy=common_viewer,
                    cache_policy=cf.CachePolicy.CACHING_OPTIMIZED,
                    origin_request_policy=all_headers,
                    allowed_methods=cf.AllowedMethods.ALLOW_GET_HEAD_OPTIONS,
                    compress=True,
                ),
            },
        )
