#!/usr/bin/env python3
"""AWS CDK entrypoint for the Quillora Blog Writing Agent."""
from __future__ import annotations

import os

from aws_cdk import App, Environment, Tags

from quillora_stack import QuilloraStack

app = App()

stack = QuilloraStack(
    app,
    "QuilloraStack",
    env=Environment(
        account=os.environ.get("CDK_DEFAULT_ACCOUNT"),
        region=os.environ.get("CDK_DEFAULT_REGION"),
    ),
)

Tags.of(app).add("Project", "Quillora")
Tags.of(app).add("ManagedBy", "aws-cdk-python")

app.synth()
