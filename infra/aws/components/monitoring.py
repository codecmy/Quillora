"""CloudWatch alarms with optional SNS email notifications."""
from __future__ import annotations

from constructs import Construct
from aws_cdk import Duration
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_cloudwatch_actions as cloudwatch_actions
from aws_cdk import aws_sns as sns
from aws_cdk import aws_sns_subscriptions as subscriptions

from components.compute import Compute
from components.database import Database


class Monitoring(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        compute: Compute,
        database: Database,
        alert_email: str = "",
    ) -> None:
        super().__init__(scope, construct_id)

        self.topic = sns.Topic(self, "AlertsTopic", display_name="Quillora AWS alerts")
        if alert_email:
            self.topic.add_subscription(subscriptions.EmailSubscription(alert_email))

        action = cloudwatch_actions.SnsAction(self.topic)
        period = Duration.minutes(5)

        cloudwatch.Alarm(
            self,
            "BackendHighCpu",
            metric=compute.backend_service.metric_cpu_utilization().with_(period=period),
            threshold=80,
            evaluation_periods=3,
            alarm_description="Quillora backend Fargate CPU > 80%",
        ).add_alarm_action(action)

        elb_5xx = cloudwatch.Metric(
            namespace="AWS/ApplicationELB",
            metric_name="HTTPCode_Target_5XX_Count",
            dimensions_map={"LoadBalancer": compute.alb.load_balancer_full_name},
            statistic="Sum",
            period=period,
        )
        cloudwatch.Alarm(
            self,
            "AlbTarget5xx",
            metric=elb_5xx,
            threshold=5,
            evaluation_periods=1,
            alarm_description="Quillora ALB target 5XX errors > 5 in 5 minutes",
        ).add_alarm_action(action)

        cloudwatch.Alarm(
            self,
            "RdsLowStorage",
            metric=database.instance.metric_free_storage_space().with_(period=period),
            threshold=2 * 1024 * 1024 * 1024,  # 2 GiB
            evaluation_periods=2,
            alarm_description="Quillora RDS free storage < 2 GiB",
        ).add_alarm_action(action)

        cloudwatch.Alarm(
            self,
            "RdsHighCpu",
            metric=database.instance.metric_cpu_utilization().with_(period=period),
            threshold=80,
            evaluation_periods=3,
            alarm_description="Quillora RDS CPU > 80%",
        ).add_alarm_action(action)
