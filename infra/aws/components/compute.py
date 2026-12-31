"""ECS Fargate cluster, ECR repos, ALB, and backend/frontend services."""
from __future__ import annotations

from constructs import Construct
from aws_cdk import Duration, RemovalPolicy
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_ecr as ecr
from aws_cdk import aws_ecs as ecs
from aws_cdk import aws_iam as iam
from aws_cdk import aws_elasticloadbalancingv2 as elbv2
from aws_cdk import aws_logs as logs
from aws_cdk import aws_servicediscovery as servicediscovery

from components.database import Database
from components.networking import Networking
from components.secrets import AppSecrets


class Compute(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        prefix: str,
        networking: Networking,
        database: Database,
        app_secrets: AppSecrets,
        backend_image_tag: str = "latest",
        frontend_image_tag: str = "latest",
        clerk_publishable_key: str = "",
        clerk_jwks_url: str = "",
        langsmith_endpoint: str = "https://api.smith.langchain.com",
        langsmith_project: str = "blog-writing-agent",
        langsmith_workspace_id: str = "",
        langsmith_agent_id: str = "",
        langsmith_agent_environment: str = "",
    ) -> None:
        super().__init__(scope, construct_id)

        self.backend_repo = ecr.Repository(
            self,
            "BackendRepo",
            repository_name=f"{prefix}-backend",
            image_tag_mutability=ecr.TagMutability.MUTABLE,
            lifecycle_rules=[ecr.LifecycleRule(max_image_count=10)],
            removal_policy=RemovalPolicy.RETAIN,
        )
        self.frontend_repo = ecr.Repository(
            self,
            "FrontendRepo",
            repository_name=f"{prefix}-frontend",
            image_tag_mutability=ecr.TagMutability.MUTABLE,
            lifecycle_rules=[ecr.LifecycleRule(max_image_count=10)],
            removal_policy=RemovalPolicy.RETAIN,
        )

        self.cluster = ecs.Cluster(
            self,
            "Cluster",
            cluster_name=f"{prefix}-cluster",
            vpc=networking.vpc,
            container_insights=True,
        )

        # ---- Load balancer (frontend default, /api/* -> backend) ----
        self.alb = elbv2.ApplicationLoadBalancer(
            self,
            "Alb",
            load_balancer_name=prefix[:32],
            vpc=networking.vpc,
            internet_facing=True,
            http2_enabled=True,
        )
        # CloudFront -> ALB uses HTTP; SSE streams can stay open for up to 1 hour.
        self.alb.set_attribute("idle_timeout.seconds", "3600")
        self.alb.connections.allow_from_any_ipv4(
            ec2.Port.tcp(80), "HTTP from CloudFront origin-facing IPs"
        )

        listener = self.alb.add_listener("HttpListener", port=80, open=True)

        # ---- Security groups ----
        backend_sg = ec2.SecurityGroup(
            self,
            "BackendSg",
            vpc=networking.vpc,
            description="ECS backend service",
            allow_all_outbound=False,
        )
        backend_sg.add_egress_rule(
            ec2.Peer.any_ipv4(), ec2.Port.tcp(443), "HTTPS to Groq/Tavily/Clerk/LangSmith and VPC endpoints"
        )
        backend_sg.add_egress_rule(ec2.Peer.any_ipv4(), ec2.Port.udp(53), "DNS")
        frontend_sg = ec2.SecurityGroup(
            self,
            "FrontendSg",
            vpc=networking.vpc,
            description="ECS frontend nginx service",
            allow_all_outbound=False,
        )
        frontend_sg.add_egress_rule(ec2.Peer.any_ipv4(), ec2.Port.udp(53), "DNS")
        self.alb.connections.allow_to(backend_sg, ec2.Port.tcp(8000), "ALB -> backend")
        self.alb.connections.allow_to(frontend_sg, ec2.Port.tcp(80), "ALB -> frontend")
        backend_sg.connections.allow_to(
            database.security_group, ec2.Port.tcp(5432), "Backend -> RDS PostgreSQL"
        )

        # ---- Backend task & service ----
        backend_logs = logs.LogGroup(
            self,
            "BackendLogs",
            log_group_name=f"/ecs/{prefix}/backend",
            retention=logs.RetentionDays.TWO_WEEKS,
            removal_policy=RemovalPolicy.DESTROY,
        )
        execution_role = iam.Role(
            self,
            "BackendExecutionRole",
            assumed_by=iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "service-role/AmazonECSTaskExecutionRolePolicy"
                )
            ],
        )
        app_secrets.database.grant_read(execution_role)
        app_secrets.app.grant_read(execution_role)

        backend_task = ecs.FargateTaskDefinition(
            self,
            "BackendTask",
            cpu=512,
            memory_limit_mib=1024,
            execution_role=execution_role,
        )

        backend_container = backend_task.add_container(
            "Backend",
            image=ecs.ContainerImage.from_ecr_repository(self.backend_repo, tag=backend_image_tag),
            logging=ecs.LogDrivers.aws_logs(stream_prefix="backend", log_group=backend_logs),
            health_check=ecs.HealthCheck(
                command=[
                    "CMD-SHELL",
                    "python -c \"import urllib.request; "
                    "urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)\"",
                ],
                interval=Duration.seconds(30),
                timeout=Duration.seconds(5),
                retries=3,
                start_period=Duration.seconds(60),
            ),
            environment={
                "BACKEND_HOST": "0.0.0.0",
                "BACKEND_PORT": "8000",
                "DEV_AUTH_BYPASS": "false",
                "GROQ_MODEL": "openai/gpt-oss-120b",
                "GROQ_TEMPERATURE": "0.2",
                "LOG_LEVEL": "INFO",
                "CORS_ORIGINS": "",  # same origin via CloudFront /api
                "CLERK_PUBLISHABLE_KEY": clerk_publishable_key,
                "CLERK_JWKS_URL": clerk_jwks_url,
                "DB_HOST": database.instance.instance_endpoint.hostname,
                "DB_PORT": "5432",
                "DB_NAME": "quillora",
                "DB_SSLMODE": "require",
                # Current LANGSMITH_* variables only (no legacy LANGCHAIN_*).
                "LANGSMITH_TRACING": "true",
                "LANGSMITH_ENDPOINT": langsmith_endpoint,
                "LANGSMITH_PROJECT": langsmith_project,
                "LANGSMITH_WORKSPACE_ID": langsmith_workspace_id,
                "LANGSMITH_AGENT_ID": langsmith_agent_id,
                "LANGSMITH_AGENT_ENVIRONMENT": langsmith_agent_environment,
            },
            secrets={
                "DB_USER": ecs.Secret.from_secrets_manager(app_secrets.database, "username"),
                "DB_PASSWORD": ecs.Secret.from_secrets_manager(app_secrets.database, "password"),
                "GROQ_API_KEY": ecs.Secret.from_secrets_manager(app_secrets.app, "GROQ_API_KEY"),
                "TAVILY_API_KEY": ecs.Secret.from_secrets_manager(app_secrets.app, "TAVILY_API_KEY"),
                "CLERK_SECRET_KEY": ecs.Secret.from_secrets_manager(app_secrets.app, "CLERK_SECRET_KEY"),
                "LANGSMITH_API_KEY": ecs.Secret.from_secrets_manager(app_secrets.app, "LANGSMITH_API_KEY"),
            },
        )
        backend_container.add_port_mappings(ecs.PortMapping(container_port=8000))

        self.backend_service = ecs.FargateService(
            self,
            "BackendService",
            service_name=f"{prefix}-backend",
            cluster=self.cluster,
            task_definition=backend_task,
            desired_count=1,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS),
            security_groups=[backend_sg],
            assign_public_ip=False,
            circuit_breaker=ecs.DeploymentCircuitBreaker(rollback=True),
            min_healthy_percent=0,
            max_healthy_percent=100,
            cloud_map_options=ecs.CloudMapOptions(
                name="backend",
                cloud_map_namespace=networking.namespace,
                dns_record_type=servicediscovery.DnsRecordType.A,
                dns_ttl=Duration.seconds(10),
            ),
        )

        # ---- Frontend nginx task & service ----
        frontend_logs = logs.LogGroup(
            self,
            "FrontendLogs",
            log_group_name=f"/ecs/{prefix}/frontend",
            retention=logs.RetentionDays.TWO_WEEKS,
            removal_policy=RemovalPolicy.DESTROY,
        )
        frontend_task = ecs.FargateTaskDefinition(
            self, "FrontendTask", cpu=256, memory_limit_mib=512
        )
        frontend_container = frontend_task.add_container(
            "Frontend",
            image=ecs.ContainerImage.from_ecr_repository(
                self.frontend_repo, tag=frontend_image_tag
            ),
            logging=ecs.LogDrivers.aws_logs(stream_prefix="frontend", log_group=frontend_logs),
            environment={
                "BACKEND_UPSTREAM": f"backend.{networking.namespace.namespace_name}:8000",
            },
        )
        frontend_container.add_port_mappings(ecs.PortMapping(container_port=80))

        self.frontend_service = ecs.FargateService(
            self,
            "FrontendService",
            service_name=f"{prefix}-frontend",
            cluster=self.cluster,
            task_definition=frontend_task,
            desired_count=1,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS),
            security_groups=[frontend_sg],
            assign_public_ip=False,
            circuit_breaker=ecs.DeploymentCircuitBreaker(rollback=True),
            min_healthy_percent=0,
            max_healthy_percent=100,
        )

        # ---- Target groups & listener rules ----
        self.backend_tg = elbv2.ApplicationTargetGroup(
            self,
            "BackendTg",
            vpc=networking.vpc,
            port=8000,
            protocol=elbv2.ApplicationProtocol.HTTP,
            deregistration_delay=Duration.seconds(30),
            slow_start=Duration.seconds(30),
            health_check=elbv2.HealthCheck(
                path="/api/health",
                port="8000",
                healthy_http_codes="200",
                interval=Duration.seconds(30),
                timeout=Duration.seconds(5),
                healthy_threshold_count=2,
                unhealthy_threshold_count=3,
            ),
        )
        self.backend_tg.add_target(self.backend_service)

        self.frontend_tg = elbv2.ApplicationTargetGroup(
            self,
            "FrontendTg",
            vpc=networking.vpc,
            port=80,
            protocol=elbv2.ApplicationProtocol.HTTP,
            deregistration_delay=Duration.seconds(30),
            health_check=elbv2.HealthCheck(
                path="/",
                port="80",
                healthy_http_codes="200-399",
                interval=Duration.seconds(30),
                timeout=Duration.seconds(5),
                healthy_threshold_count=2,
                unhealthy_threshold_count=3,
            ),
        )
        self.frontend_tg.add_target(self.frontend_service)

        listener.add_action("FrontendDefault", action=elbv2.ListenerAction.forward([self.frontend_tg]))
        elbv2.ApplicationListenerRule(
            self,
            "ApiRouting",
            listener=listener,
            priority=1,
            conditions=[elbv2.ListenerCondition.path_patterns(["/api", "/api/*"])],
            action=elbv2.ListenerAction.forward([self.backend_tg]),
        )
