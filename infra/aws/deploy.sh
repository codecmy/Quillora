#!/usr/bin/env bash
# Build & push Quillora images to ECR and roll out ECS Fargate services.
# Run AFTER `cdk deploy` from the infra/aws directory, with AWS CLI credentials configured.
set -euo pipefail

TAG="${TAG:-latest}"
CLERK_PUBLISHABLE_KEY="${CLERK_PUBLISHABLE_KEY:-pk_test_replace_me}"
STACK_NAME="${STACK_NAME:-QuilloraStack}"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

out() {
  aws cloudformation describe-stacks --stack-name "$STACK_NAME" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}

BACKEND_ECR="$(out BackendEcrUri)"
FRONTEND_ECR="$(out FrontendEcrUri)"
CLUSTER="$(out EcsClusterName)"
BACKEND_SERVICE="$(out BackendServiceName)"
FRONTEND_SERVICE="$(out FrontendServiceName)"
CLOUDFRONT_URL="$(out CloudFrontUrl)"

if [ -z "$BACKEND_ECR" ] || [ "$BACKEND_ECR" = "None" ]; then
  echo "Stack outputs not found. Deploy the CDK stack first: cdk deploy" >&2
  exit 1
fi

REGISTRY="${BACKEND_ECR%%/*}"
aws ecr get-login-password | docker login --username AWS --password-stdin "$REGISTRY"

echo "Building and pushing backend:$TAG"
docker build -t "$BACKEND_ECR:$TAG" "$REPO_ROOT/backend"
docker push "$BACKEND_ECR:$TAG"

echo "Building and pushing frontend:$TAG"
docker build \
  --build-arg VITE_API_BASE_URL=/api \
  --build-arg "VITE_CLERK_PUBLISHABLE_KEY=$CLERK_PUBLISHABLE_KEY" \
  -t "$FRONTEND_ECR:$TAG" "$REPO_ROOT/frontend"
docker push "$FRONTEND_ECR:$TAG"

update_ecs_image() {
  local service="$1" ecr_uri="$2"
  local td_json
  td_json="$(aws ecs describe-task-definition --task-definition "$service" \
    | jq --arg image "$ecr_uri:$TAG" '
        .taskDefinition
        | .containerDefinitions[0].image = $image
        | del(.taskDefinitionArn, .revision, .status, .requiresAttributes,
              .compatibilities, .registeredAt, .registeredBy, .enableFaultInjection)
      ')"
  local new_arn
  new_arn="$(aws ecs register-task-definition --cli-input-json "$td_json" \
    | jq -r '.taskDefinition.taskDefinitionArn')"
  aws ecs update-service --cluster "$CLUSTER" --service "$service" \
    --task-definition "$new_arn" --force-new-deployment >/dev/null
  echo "Rolled out $service -> $new_arn"
}

update_ecs_image "$BACKEND_SERVICE" "$BACKEND_ECR"
update_ecs_image "$FRONTEND_SERVICE" "$FRONTEND_ECR"

echo ""
echo "App URL: $CLOUDFRONT_URL"
echo "Backend service name: $BACKEND_SERVICE"
