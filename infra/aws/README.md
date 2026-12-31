# Quillora AWS Infrastructure (Python CDK v2)

This folder holds the AWS CDK app that provisions Quillora's cloud environment:
**ECS + Fargate** (backend + frontend), **RDS PostgreSQL**, **Secrets Manager**, **ECR**, **ALB**, **CloudFront**, and CloudWatch alarms.

For the full step-by-step deployment guide, see [AWS Deployment in the root README](../../README.md#aws-deployment-python-cdk--ecs-fargate--rds).

## Layout
| Path | Purpose |
| --- | --- |
| `app.py`, `cdk.json`, `quillora_stack.py` | CDK app entrypoint and stack |
| `components/networking.py` | VPC, public/private/isolated subnets, single NAT, VPC endpoints, private Cloud Map namespace |
| `components/database.py` | RDS PostgreSQL 16 (encrypted, TLS enforced, 7-day backups) |
| `components/secrets.py` | Secrets Manager DB credentials (generated) + API key placeholders |
| `components/compute.py` | ECR repos, ECS cluster, Fargate tasks/services, ALB routing |
| `components/edge.py` | CloudFront HTTPS distribution (SSE-safe caching) |
| `components/monitoring.py` | CloudWatch alarms + SNS topic |
| `deploy.ps1` / `deploy.sh` | Build, push to ECR, and roll out ECS services |
| `diagrams/quillora-aws.eraser` | Paste into [eraser.io](https://app.eraser.io) to generate the cloud architecture diagram |
| `diagrams/quillora-aws.mmd` | Mermaid version (renders on GitHub) |

## CDK context options (`-c key=value`)
| Key | Default | Description |
| --- | --- | --- |
| `env_name` | `quillora-dev` | Prefix for resource and secret names |
| `vpc_cidr` | `10.0.0.0/16` | VPC CIDR |
| `backend_image_tag` | `latest` | ECR tag used in the backend task definition |
| `frontend_image_tag` | `latest` | ECR tag used in the frontend task definition |
| `clerk_publishable_key` | `""` | Backend Clerk pk (needed to derive JWKS URL) |
| `clerk_jwks_url` | `""` | Optional explicit Clerk JWKS URL |
| `langsmith_endpoint` | `https://api.smith.langchain.com` | Current LangSmith regional API endpoint |
| `langsmith_project` | `blog-writing-agent` | LangSmith project (ignored when agent addressing is set) |
| `langsmith_workspace_id` | `""` | For org-scoped LangSmith keys |
| `langsmith_agent_id` / `langsmith_agent_environment` | `""` | Modern LangSmith agent addressing |
| `alert_email` | `""` | Optional email subscription for CloudWatch SNS alerts |

## Local validation (no AWS account needed)
```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
cdk synth
```
