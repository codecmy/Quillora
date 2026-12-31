<#
.SYNOPSIS
  Build & push Quillora images to ECR and roll out ECS Fargate services.
  Run AFTER `cdk deploy` from the infra/aws directory, with AWS CLI credentials configured.
.EXAMPLE
  .\deploy.ps1 -ClerkPublishableKey "pk_live_..." -Tag "v1"
#>
param(
    [string]$Tag = "latest",
    [string]$ClerkPublishableKey = "pk_test_replace_me",
    [string]$StackName = "QuilloraStack"
)

$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path

$outputs = (aws cloudformation describe-stacks --stack-name $StackName --query "Stacks[0].Outputs" | ConvertFrom-Json)
function Get-Output([string]$key) {
    ($outputs | Where-Object { $_.OutputKey -eq $key }).OutputValue
}

$backendEcr = Get-Output "BackendEcrUri"
$frontendEcr = Get-Output "FrontendEcrUri"
$cluster = Get-Output "EcsClusterName"
$backendService = Get-Output "BackendServiceName"
$frontendService = Get-Output "FrontendServiceName"
$cloudFrontUrl = Get-Output "CloudFrontUrl"

if (-not $backendEcr) { throw "Stack outputs not found. Deploy the CDK stack first: cdk deploy" }

$registry = ($backendEcr -split "/")[0]
aws ecr get-login-password | docker login --username AWS --password-stdin $registry
if ($LASTEXITCODE -ne 0) { throw "ECR login failed" }

Write-Host "Building and pushing backend:$Tag ..."
docker build -t "$backendEcr`:$Tag" (Join-Path $repoRoot "backend")
if ($LASTEXITCODE -ne 0) { throw "Backend build failed" }
docker push "$backendEcr`:$Tag"
if ($LASTEXITCODE -ne 0) { throw "Backend push failed" }

Write-Host "Building and pushing frontend:$Tag ..."
docker build `
    --build-arg "VITE_API_BASE_URL=/api" `
    --build-arg "VITE_CLERK_PUBLISHABLE_KEY=$ClerkPublishableKey" `
    -t "$frontendEcr`:$Tag" (Join-Path $repoRoot "frontend")
if ($LASTEXITCODE -ne 0) { throw "Frontend build failed" }
docker push "$frontendEcr`:$Tag"
if ($LASTEXITCODE -ne 0) { throw "Frontend push failed" }

function Update-EcsImage([string]$serviceName, [string]$ecrUri) {
    $raw = aws ecs describe-task-definition --task-definition $serviceName
    if ($LASTEXITCODE -ne 0) { throw "Could not describe task definition for $serviceName" }
    $td = ($raw | ConvertFrom-Json).taskDefinition
    $td.containerDefinitions[0].image = "$ecrUri`:$Tag"
    foreach ($field in @('taskDefinitionArn','revision','status','requiresAttributes','compatibilities','registeredAt','registeredBy','enableFaultInjection')) {
        $td.PSObject.Properties.Remove($field)
    }
    $tdJson = $td | ConvertTo-Json -Depth 60 -Compress
    $newArn = (aws ecs register-task-definition --cli-input-json $tdJson | ConvertFrom-Json).taskDefinition.taskDefinitionArn
    aws ecs update-service --cluster $cluster --service $serviceName --task-definition $newArn --force-new-deployment | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "ECS update failed for $serviceName" }
    Write-Host "Rolled out $serviceName -> $newArn"
}

Update-EcsImage $backendService $backendEcr
Update-EcsImage $frontendService $frontendEcr

Write-Host ""
Write-Host "App URL: $cloudFrontUrl"
Write-Host "Backend service name: $backendService"
Write-Host "Set API keys: aws secretsmanager put-secret-value --secret-id <AppSecretName> --secret-string '{`"GROQ_API_KEY`":`"...`"}'"
