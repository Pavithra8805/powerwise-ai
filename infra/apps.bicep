targetScope = 'resourceGroup'

@description('Short lowercase prefix used by infra/main.bicep.')
@minLength(3)
@maxLength(14)
param namePrefix string = 'powerwise'

@description('Azure region for both Container Apps.')
param location string = resourceGroup().location

param managedEnvironmentName string
param containerRegistryName string
param pullIdentityName string

@secure()
param databaseUrl string

@description('Full ACR image references, including the release tag.')
param backendImage string
param frontendImage string

@description('SMTP provider host. Leave empty to disable email actions until SMTP is configured.')
param smtpHost string = ''
param smtpPort int = 587
param smtpUsername string = ''
param smtpFromEmail string = ''
param smtpStarttls bool = true
param smtpUseSsl bool = false

@secure()
param smtpPassword string = ''

var backendAppName = '${namePrefix}-api'
var frontendAppName = '${namePrefix}-web'
var frontendUrl = 'https://${frontendAppName}.${managedEnvironment.properties.defaultDomain}'
var smtpSecrets = empty(smtpPassword) ? [] : [
  {
    name: 'smtp-password'
    value: smtpPassword
  }
]
var smtpEnvironmentVariables = empty(smtpPassword) ? [] : [
  {
    name: 'SMTP_PASSWORD'
    secretRef: 'smtp-password'
  }
]

resource managedEnvironment 'Microsoft.App/managedEnvironments@2026-07-01' existing = {
  name: managedEnvironmentName
}

resource containerRegistry 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: containerRegistryName
}

resource acrPullIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: pullIdentityName
}

resource backendApp 'Microsoft.App/containerApps@2026-07-01' = {
  name: backendAppName
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${acrPullIdentity.id}': {}
    }
  }
  properties: {
    managedEnvironmentId: managedEnvironment.id
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: true
        targetPort: 8000
        allowInsecure: false
        transport: 'auto'
      }
      registries: [
        {
          server: containerRegistry.properties.loginServer
          identity: acrPullIdentity.id
        }
      ]
      secrets: concat([
        {
          name: 'database-url'
          value: databaseUrl
        }
      ], smtpSecrets)
    }
    template: {
      containers: [
        {
          name: 'api'
          image: backendImage
          resources: {
            cpu: any('0.5')
            memory: '1Gi'
          }
          env: concat([
            {
              name: 'DATABASE_URL'
              secretRef: 'database-url'
            }
            {
              name: 'CORS_ORIGINS'
              value: frontendUrl
            }
            {
              name: 'FRONTEND_BASE_URL'
              value: frontendUrl
            }
            {
              name: 'AUTH_COOKIE_SECURE'
              value: 'true'
            }
            {
              name: 'SMTP_HOST'
              value: smtpHost
            }
            {
              name: 'SMTP_PORT'
              value: string(smtpPort)
            }
            {
              name: 'SMTP_USERNAME'
              value: smtpUsername
            }
            {
              name: 'SMTP_FROM_EMAIL'
              value: smtpFromEmail
            }
            {
              name: 'SMTP_STARTTLS'
              value: string(smtpStarttls)
            }
            {
              name: 'SMTP_USE_SSL'
              value: string(smtpUseSsl)
            }
          ], smtpEnvironmentVariables)
          probes: [
            {
              type: 'Readiness'
              httpGet: {
                path: '/api/health'
                port: 8000
                scheme: 'HTTP'
              }
              initialDelaySeconds: 10
              periodSeconds: 15
            }
            {
              type: 'Liveness'
              httpGet: {
                path: '/api/health'
                port: 8000
                scheme: 'HTTP'
              }
              initialDelaySeconds: 20
              periodSeconds: 30
            }
          ]
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 3
      }
    }
  }
}

resource frontendApp 'Microsoft.App/containerApps@2026-07-01' = {
  name: frontendAppName
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${acrPullIdentity.id}': {}
    }
  }
  properties: {
    managedEnvironmentId: managedEnvironment.id
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: true
        targetPort: 3000
        allowInsecure: false
        transport: 'auto'
      }
      registries: [
        {
          server: containerRegistry.properties.loginServer
          identity: acrPullIdentity.id
        }
      ]
    }
    template: {
      containers: [
        {
          name: 'web'
          image: frontendImage
          resources: {
            cpu: any('0.5')
            memory: '1Gi'
          }
          probes: [
            {
              type: 'Readiness'
              httpGet: {
                path: '/'
                port: 3000
                scheme: 'HTTP'
              }
              initialDelaySeconds: 15
              periodSeconds: 15
            }
          ]
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 3
      }
    }
  }
  dependsOn: [
    backendApp
  ]
}

output frontendUrl string = frontendUrl
output backendUrl string = 'https://${backendAppName}.${managedEnvironment.properties.defaultDomain}'
