[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$ResourceGroup,

    [Parameter(Mandatory = $true)]
    [string]$Location,

    [ValidatePattern('^[a-z][a-z0-9-]{2,13}$')]
    [string]$NamePrefix = "powerwise",

    [ValidatePattern('^[a-zA-Z][a-zA-Z0-9_]{0,62}$')]
    [string]$PostgresAdminLogin = "pwadmin",

    [string]$PostgresSkuName = "Standard_B1ms",

    [ValidateSet("Burstable", "GeneralPurpose", "MemoryOptimized")]
    [string]$PostgresSkuTier = "Burstable",

    [ValidateScript({ $_ -ge 32 })]
    [int]$PostgresStorageSizeGB = 32,

    [string]$DeploymentPrincipalObjectId,

    [securestring]$PostgresAdminPassword,

    [securestring]$DatabaseAppPassword,

    [securestring]$SmtpPassword
)

$ErrorActionPreference = "Stop"
$rootDirectory = Split-Path -Parent $PSScriptRoot
$infraTemplate = Join-Path $PSScriptRoot "main.bicep"
$bootstrapTemplate = Join-Path $PSScriptRoot "database-bootstrap.bicep"
$appsTemplate = Join-Path $PSScriptRoot "apps.bicep"
$parameterFiles = @()
$postgresPasswordText = $null
$databaseAppPasswordText = $null
$smtpPasswordText = ""
$bootstrapJobName = "$NamePrefix-db-init"
$bootstrapJobCreated = $false
$postgresPasswordPointer = [IntPtr]::Zero

function New-DeploymentParameterFile {
    param([hashtable]$Values)

    $parameters = [ordered]@{
        '$schema' = "https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#"
        contentVersion = "1.0.0.0"
        parameters = @{}
    }
    foreach ($key in $Values.Keys) {
        $parameters.parameters[$key] = @{ value = $Values[$key] }
    }

    $path = Join-Path ([System.IO.Path]::GetTempPath()) "powerwise-$([guid]::NewGuid().ToString('N')).parameters.json"
    $json = $parameters | ConvertTo-Json -Depth 10
    $encoding = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($path, $json, $encoding)
    return $path
}

function Remove-DeploymentParameterFile {
    param([string]$Path)

    if (Test-Path -LiteralPath $Path) {
        Remove-Item -LiteralPath $Path -Force
    }
    $script:parameterFiles = @($script:parameterFiles | Where-Object { $_ -ne $Path })
}

function Convert-SecureStringToPlainText {
    param([securestring]$Value)

    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Value)
    try {
        return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer)
    }
    finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
    }
}

function Assert-AzSucceeded {
    param([string]$Operation)

    if ($LASTEXITCODE -ne 0) {
        throw "Azure CLI operation failed: $Operation (exit code $LASTEXITCODE)."
    }
}

function Get-DeploymentPrincipal {
    $accountOutput = & az account show --output json
    Assert-AzSucceeded "reading the active Azure principal"
    $account = $accountOutput | ConvertFrom-Json
    $principalType = switch ($account.user.type) {
        "user" { "User" }
        "servicePrincipal" { "ServicePrincipal" }
        default { throw "Unsupported Azure principal type '$($account.user.type)'." }
    }

    if ($DeploymentPrincipalObjectId) {
        return [pscustomobject]@{
            ObjectId = $DeploymentPrincipalObjectId
            PrincipalType = $principalType
        }
    }

    if ($principalType -eq "User") {
        $objectId = & az ad signed-in-user show --query id --output tsv
    }
    else {
        $objectId = & az ad sp show --id $account.user.name --query id --output tsv
    }
    Assert-AzSucceeded "resolving the active Azure principal object ID"
    if (-not $objectId) {
        throw "Azure returned an empty deployment principal object ID. Supply -DeploymentPrincipalObjectId and try again."
    }

    return [pscustomobject]@{
        ObjectId = $objectId.Trim()
        PrincipalType = $principalType
    }
}

function Ensure-AcrPushRole {
    param(
        [string]$RegistryResourceId,
        [pscustomobject]$Principal
    )

    $assignmentId = & az role assignment list `
        --scope $RegistryResourceId `
        --assignee $Principal.ObjectId `
        --include-inherited `
        --query "[?roleDefinitionName=='AcrPush'].id | [0]" `
        --output tsv
    Assert-AzSucceeded "checking ACR push permissions"

    if (-not $assignmentId) {
        & az role assignment create `
            --role "AcrPush" `
            --assignee-object-id $Principal.ObjectId `
            --assignee-principal-type $Principal.PrincipalType `
            --scope $RegistryResourceId `
            --output none
        Assert-AzSucceeded "granting the deployment principal ACR push access"
        Start-Sleep -Seconds 30
    }
}

try {
    if (-not (Get-Command az -ErrorAction SilentlyContinue)) {
        throw "Azure CLI is required. Install it and run 'az login' before deploying."
    }

    if (-not $PostgresAdminPassword) {
        $PostgresAdminPassword = Read-Host "PostgreSQL administrator password" -AsSecureString
    }
    if ($PostgresAdminPassword.Length -lt 12) {
        throw "Use a PostgreSQL administrator password with at least 12 characters."
    }
    if ($PostgresAdminPassword.Length -gt 128) {
        throw "The PostgreSQL administrator password must not exceed 128 characters."
    }
    $postgresPasswordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($PostgresAdminPassword)
    $postgresPasswordText = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($postgresPasswordPointer)

    if (-not $DatabaseAppPassword) {
        $DatabaseAppPassword = Read-Host "Application database user password (reuse the same value when redeploying)" -AsSecureString
    }
    if ($DatabaseAppPassword.Length -lt 24) {
        throw "Use an application database password with at least 24 characters."
    }
    if ($DatabaseAppPassword.Length -gt 128) {
        throw "The application database password must not exceed 128 characters."
    }
    $databaseAppPasswordText = Convert-SecureStringToPlainText -Value $DatabaseAppPassword

    if ($SmtpPassword) {
        $smtpPasswordText = Convert-SecureStringToPlainText -Value $SmtpPassword
    }
    elseif ($env:SMTP_PASSWORD) {
        $smtpPasswordText = $env:SMTP_PASSWORD
    }
    elseif ($env:SMTP_HOST -and $env:SMTP_USERNAME) {
        $SmtpPassword = Read-Host "SMTP password" -AsSecureString
        $smtpPasswordText = Convert-SecureStringToPlainText -Value $SmtpPassword
    }

    $smtpHost = if ($env:SMTP_HOST) { $env:SMTP_HOST } else { "" }
    $smtpUsername = if ($env:SMTP_USERNAME) { $env:SMTP_USERNAME } else { "" }
    $smtpFromEmail = if ($env:SMTP_FROM_EMAIL) { $env:SMTP_FROM_EMAIL } else { "" }
    $smtpPort = 587
    if ($env:SMTP_PORT) {
        $smtpPort = [int]$env:SMTP_PORT
    }
    if ($smtpPort -lt 1 -or $smtpPort -gt 65535) {
        throw "SMTP_PORT must be between 1 and 65535."
    }
    $smtpStarttls = $true
    if ($env:SMTP_STARTTLS) {
        $smtpStarttls = [bool]::Parse($env:SMTP_STARTTLS)
    }
    $smtpUseSsl = $false
    if ($env:SMTP_USE_SSL) {
        $smtpUseSsl = [bool]::Parse($env:SMTP_USE_SSL)
    }

    & az account show --output none
    Assert-AzSucceeded "checking the active Azure login"

    & az bicep build --file $infraTemplate --stdout | Out-Null
    Assert-AzSucceeded "compiling infra/main.bicep"
    & az bicep build --file $bootstrapTemplate --stdout | Out-Null
    Assert-AzSucceeded "compiling infra/database-bootstrap.bicep"
    & az bicep build --file $appsTemplate --stdout | Out-Null
    Assert-AzSucceeded "compiling infra/apps.bicep"

    & az group create --name $ResourceGroup --location $Location --output none
    Assert-AzSucceeded "creating or checking resource group $ResourceGroup"

    $infraParametersFile = New-DeploymentParameterFile @{
        namePrefix = $NamePrefix
        location = $Location
        postgresAdminLogin = $PostgresAdminLogin
        postgresAdminPassword = $postgresPasswordText
        postgresSkuName = $PostgresSkuName
        postgresSkuTier = $PostgresSkuTier
        postgresStorageSizeGB = $PostgresStorageSizeGB
    }
    $parameterFiles += $infraParametersFile

    $infraOutput = & az deployment group create `
        --resource-group $ResourceGroup `
        --name "$NamePrefix-infrastructure" `
        --template-file $infraTemplate `
        --parameters "@$infraParametersFile" `
        --output json
    Assert-AzSucceeded "deploying Azure infrastructure"
    $infraDeployment = $infraOutput | ConvertFrom-Json
    Remove-DeploymentParameterFile -Path $infraParametersFile
    $outputs = $infraDeployment.properties.outputs

    $registryName = $outputs.containerRegistryName.value
    $registryLoginServer = $outputs.containerRegistryLoginServer.value
    $postgresHost = $outputs.postgresHost.value
    $encodedAdminLogin = [uri]::EscapeDataString($PostgresAdminLogin)
    $encodedAdminPassword = [uri]::EscapeDataString($postgresPasswordText)
    $adminDatabaseUrl = "postgresql://${encodedAdminLogin}:${encodedAdminPassword}@${postgresHost}:5432/powerwise?sslmode=require"
    $encodedAppLogin = [uri]::EscapeDataString("powerwise_app")
    $encodedAppPassword = [uri]::EscapeDataString($databaseAppPasswordText)
    $applicationDatabaseUrl = "postgresql+psycopg://${encodedAppLogin}:${encodedAppPassword}@${postgresHost}:5432/powerwise?sslmode=require"
    $deploymentPrincipal = Get-DeploymentPrincipal
    Ensure-AcrPushRole -RegistryResourceId $outputs.containerRegistryId.value -Principal $deploymentPrincipal
    $imageTag = (Get-Date).ToUniversalTime().ToString("yyyyMMddHHmmss")
    $backendImageTag = "powerwise-api:$imageTag"
    $frontendImageTag = "powerwise-web:$imageTag"
    $backendImage = "$registryLoginServer/$backendImageTag"
    $frontendImage = "$registryLoginServer/$frontendImageTag"
    $backendContext = Join-Path $rootDirectory "backend"
    $frontendContext = Join-Path $rootDirectory "frontend"
    $backendAppName = $outputs.backendAppName.value
    $environmentDomain = $outputs.managedEnvironmentDefaultDomain.value
    $backendApiUrl = "https://$backendAppName.$environmentDomain/api"

    Write-Output "Building backend image $backendImage"
    & az acr build `
        --registry $registryName `
        --image $backendImageTag `
        --file "Dockerfile" `
        $backendContext
    Assert-AzSucceeded "building and pushing the backend image"

    Write-Output "Building frontend image $frontendImage"
    & az acr build `
        --registry $registryName `
        --image $frontendImageTag `
        --file "Dockerfile" `
        --build-arg "NEXT_PUBLIC_API_URL=$backendApiUrl" `
        $frontendContext
    Assert-AzSucceeded "building and pushing the frontend image"

    $bootstrapParametersFile = New-DeploymentParameterFile @{
        namePrefix = $NamePrefix
        location = $Location
        managedEnvironmentName = $outputs.managedEnvironmentName.value
        containerRegistryName = $registryName
        pullIdentityName = $outputs.pullIdentityName.value
        adminDatabaseUrl = $adminDatabaseUrl
        databaseAppLogin = "powerwise_app"
        databaseAppPassword = $databaseAppPasswordText
        backendImage = $backendImage
    }
    $parameterFiles += $bootstrapParametersFile

    $bootstrapOutput = & az deployment group create `
        --resource-group $ResourceGroup `
        --name "$NamePrefix-database-bootstrap" `
        --template-file $bootstrapTemplate `
        --parameters "@$bootstrapParametersFile" `
        --output json
    Assert-AzSucceeded "deploying the temporary database bootstrap job"
    $bootstrapDeployment = $bootstrapOutput | ConvertFrom-Json
    Remove-DeploymentParameterFile -Path $bootstrapParametersFile
    $bootstrapJobName = $bootstrapDeployment.properties.outputs.bootstrapJobName.value
    $bootstrapJobCreated = $true

    & az containerapp job start `
        --name $bootstrapJobName `
        --resource-group $ResourceGroup `
        --output none
    Assert-AzSucceeded "starting the database user provisioning job"

    $jobDeadline = (Get-Date).AddMinutes(8)
    $jobExecution = $null
    do {
        $executionOutput = & az containerapp job execution list `
            --name $bootstrapJobName `
            --resource-group $ResourceGroup `
            --output json
        Assert-AzSucceeded "checking database user provisioning status"
        $executions = @($executionOutput | ConvertFrom-Json)
        if ($executions.Count -gt 0) {
            $latestExecution = $executions |
                Sort-Object { $_.properties.startTime } -Descending |
                Select-Object -First 1
            $jobExecution = $latestExecution.properties.status
            if ($jobExecution -eq "Succeeded") {
                break
            }
            if ($jobExecution -in @("Failed", "Stopped", "Canceled")) {
                throw "Database user provisioning job ended with status '$jobExecution'. Check the environment's Log Analytics logs before retrying."
            }
        }
        Start-Sleep -Seconds 10
    } while ((Get-Date) -lt $jobDeadline)

    if ($jobExecution -ne "Succeeded") {
        throw "Timed out waiting for the database user provisioning job. Check the environment's Log Analytics logs before retrying."
    }

    & az containerapp job delete `
        --name $bootstrapJobName `
        --resource-group $ResourceGroup `
        --yes `
        --output none
    Assert-AzSucceeded "removing the temporary database bootstrap job"
    $bootstrapJobCreated = $false

    $appsParametersFile = New-DeploymentParameterFile @{
        namePrefix = $NamePrefix
        location = $Location
        managedEnvironmentName = $outputs.managedEnvironmentName.value
        containerRegistryName = $registryName
        pullIdentityName = $outputs.pullIdentityName.value
        databaseUrl = $applicationDatabaseUrl
        backendImage = $backendImage
        frontendImage = $frontendImage
        smtpHost = $smtpHost
        smtpPort = $smtpPort
        smtpUsername = $smtpUsername
        smtpFromEmail = $smtpFromEmail
        smtpStarttls = $smtpStarttls
        smtpUseSsl = $smtpUseSsl
        smtpPassword = $smtpPasswordText
    }
    $parameterFiles += $appsParametersFile

    $appsOutput = & az deployment group create `
        --resource-group $ResourceGroup `
        --name "$NamePrefix-applications" `
        --template-file $appsTemplate `
        --parameters "@$appsParametersFile" `
        --output json
    Assert-AzSucceeded "deploying the Container Apps"
    $appsDeployment = $appsOutput | ConvertFrom-Json
    Remove-DeploymentParameterFile -Path $appsParametersFile

    Write-Output "Frontend: $($appsDeployment.properties.outputs.frontendUrl.value)"
    Write-Output "Backend: $($appsDeployment.properties.outputs.backendUrl.value)"
    Write-Output "Images tagged: $imageTag"
    if (-not $smtpHost -or -not $smtpFromEmail) {
        Write-Warning "SMTP is not configured. Registration and email recovery require SMTP_HOST and SMTP_FROM_EMAIL."
    }
}
finally {
    if ($bootstrapJobCreated) {
        & az containerapp job delete `
            --name $bootstrapJobName `
            --resource-group $ResourceGroup `
            --yes `
            --output none
        if ($LASTEXITCODE -ne 0) {
            Write-Warning "The temporary database bootstrap job could not be removed. Remove '$bootstrapJobName' from resource group '$ResourceGroup' and rotate its database administrator secret."
        }
    }
    foreach ($parameterFile in $parameterFiles) {
        if (Test-Path -LiteralPath $parameterFile) {
            Remove-Item -LiteralPath $parameterFile -Force
        }
    }
    if ($postgresPasswordPointer -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($postgresPasswordPointer)
    }
}
