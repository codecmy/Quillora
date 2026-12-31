"""RDS PostgreSQL (encrypted, TLS-enforced, private subnets)."""
from __future__ import annotations

from constructs import Construct
from aws_cdk import Duration, RemovalPolicy
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_rds as rds
from aws_cdk import aws_secretsmanager as secretsmanager


class Database(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        vpc: ec2.Vpc,
        credentials_secret: secretsmanager.ISecret,
        prefix: str,
    ) -> None:
        super().__init__(scope, construct_id)

        self.security_group = ec2.SecurityGroup(
            self,
            "RdsSecurityGroup",
            vpc=vpc,
            description="Allow PostgreSQL from ECS backend tasks only",
            allow_all_outbound=False,
        )

        parameter_group = rds.ParameterGroup(
            self,
            "PostgresParams",
            engine=rds.DatabaseInstanceEngine.postgres(
                version=rds.PostgresEngineVersion.VER_16_1
            ),
            parameters={
                "rds.force_ssl": "1",
                "log_min_duration_statement": "500",
            },
        )

        self.instance = rds.DatabaseInstance(
            self,
            "Postgres",
            engine=rds.DatabaseInstanceEngine.postgres(
                version=rds.PostgresEngineVersion.VER_16_1
            ),
            instance_type=ec2.InstanceType.of(ec2.InstanceClass.T4G, ec2.InstanceSize.MICRO),
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_ISOLATED),
            security_groups=[self.security_group],
            credentials=rds.Credentials.from_secret(credentials_secret),
            database_name="quillora",
            allocated_storage=20,
            max_allocated_storage=50,
            storage_type=rds.StorageType.GP3,
            storage_encrypted=True,
            multi_az=False,
            publicly_accessible=False,
            deletion_protection=False,  # dev profile; enable for production
            removal_policy=RemovalPolicy.SNAPSHOT,
            backup_retention=Duration.days(7),
            parameter_group=parameter_group,
            monitoring_interval=Duration.seconds(60),
        )
