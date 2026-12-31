"""VPC, subnets, NAT and VPC endpoints for ECS Fargate + RDS."""
from __future__ import annotations

from constructs import Construct
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_servicediscovery as servicediscovery


class Networking(Construct):
    def __init__(self, scope: Construct, construct_id: str, *, cidr: str = "10.0.0.0/16") -> None:
        super().__init__(scope, construct_id)

        self.vpc = ec2.Vpc(
            self,
            "Vpc",
            ip_addresses=ec2.IpAddresses.cidr(cidr),
            max_azs=2,
            nat_gateways=1,  # dev cost optimization; use 2+ for production HA
            enable_dns_hostnames=True,
            enable_dns_support=True,
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="Public",
                    subnet_type=ec2.SubnetType.PUBLIC,
                    cidr_mask=24,
                ),
                ec2.SubnetConfiguration(
                    name="PrivateApp",
                    subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS,
                    cidr_mask=24,
                ),
                ec2.SubnetConfiguration(
                    name="IsolatedData",
                    subnet_type=ec2.SubnetType.PRIVATE_ISOLATED,
                    cidr_mask=24,
                ),
            ],
        )

        # Private DNS namespace lets nginx on the frontend Fargate task reach
        # the backend task at backend.<namespace>:8000 without leaving the VPC.
        self.namespace = servicediscovery.PrivateDnsNamespace(
            self,
            "InternalDns",
            name="quillora.internal",
            vpc=self.vpc,
        )

        # Cutting NAT data processing for AWS API calls (Groq/Tavily/Clerk/LangSmith
        # still egress through the NAT gateway).
        self.vpc.add_gateway_endpoint("S3Gateway", service=ec2.GatewayVpcEndpointAwsService.S3)
        private_subnets = ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS)
        for endpoint_id, service in (
            ("EcrApi", ec2.InterfaceVpcEndpointAwsService.ECR),
            ("EcrDocker", ec2.InterfaceVpcEndpointAwsService.ECR_DOCKER),
            ("SecretsManager", ec2.InterfaceVpcEndpointAwsService.SECRETS_MANAGER),
            ("CloudWatchLogs", ec2.InterfaceVpcEndpointAwsService.CLOUDWATCH_LOGS),
        ):
            self.vpc.add_interface_endpoint(endpoint_id, service=service, subnets=private_subnets)
