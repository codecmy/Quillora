"""Quillora AWS stack: VPC, RDS, Secrets Manager, ECR, ECS Fargate, ALB, CloudFront."""
from __future__ import annotations

from constructs import Construct
from aws_cdk import CfnOutput, Stack

from components.compute import Compute
from components.database import Database
from components.edge import Edge
from components.monitoring import Monitoring
from components.networking import Networking
from components.secrets import AppSecrets


class QuilloraStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        def ctx(key: str, default: str = "") -> str:
            value = self.node.try_get_context(key)
            return str(value) if value not in (None, "") else default

        self.prefix = ctx("env_name", "quillora-dev")

        networking = Networking(self, "Networking", cidr=ctx("vpc_cidr", "10.0.0.0/16"))
        secrets = AppSecrets(self, "Secrets", prefix=self.prefix)
        database = Database(
            self,
            "Database",
            vpc=networking.vpc,
            credentials_secret=secrets.database,
            prefix=self.prefix,
        )
        compute = Compute(
            self,
            "Compute",
            prefix=self.prefix,
            networking=networking,
            database=database,
            app_secrets=secrets,
            backend_image_tag=ctx("backend_image_tag", "latest"),
            frontend_image_tag=ctx("frontend_image_tag", "latest"),
            clerk_publishable_key=ctx("clerk_publishable_key"),
            clerk_jwks_url=ctx("clerk_jwks_url"),
            langsmith_endpoint=ctx("langsmith_endpoint", "https://api.smith.langchain.com"),
            langsmith_project=ctx("langsmith_project", "blog-writing-agent"),
            langsmith_workspace_id=ctx("langsmith_workspace_id"),
            langsmith_agent_id=ctx("langsmith_agent_id"),
            langsmith_agent_environment=ctx("langsmith_agent_environment"),
        )
        edge = Edge(self, "Edge", alb=compute.alb)
        Monitoring(
            self,
            "Monitoring",
            compute=compute,
            database=database,
            alert_email=ctx("alert_email"),
        )

        CfnOutput(self, "CloudFrontUrl", value=f"https://{edge.distribution.distribution_domain_name}")
        CfnOutput(self, "AlbDnsName", value=compute.alb.load_balancer_dns_name)
        CfnOutput(self, "BackendEcrUri", value=compute.backend_repo.repository_uri)
        CfnOutput(self, "FrontendEcrUri", value=compute.frontend_repo.repository_uri)
        CfnOutput(self, "EcsClusterName", value=compute.cluster.cluster_name)
        CfnOutput(self, "BackendServiceName", value=compute.backend_service.service_name)
        CfnOutput(self, "FrontendServiceName", value=compute.frontend_service.service_name)
        CfnOutput(self, "DatabaseEndpoint", value=database.instance.instance_endpoint.hostname)
        CfnOutput(self, "DatabaseSecretName", value=secrets.database.secret_name)
        CfnOutput(self, "AppSecretName", value=secrets.app.secret_name)
