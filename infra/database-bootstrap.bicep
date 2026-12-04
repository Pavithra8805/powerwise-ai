targetScope = 'resourceGroup'

@minLength(3)
@maxLength(14)
param namePrefix string

param location string = resourceGroup().location
param managedEnvironmentName string
param containerRegistryName string
param pullIdentityName string
param databaseAppLogin string = 'powerwise_app'

@secure()
param adminDatabaseUrl string

@secure()
param databaseAppPassword string

param backendImage string

var bootstrapJobName = '${namePrefix}-db-init'

resource managedEnvironment 'Microsoft.App/managedEnvironments@2026-07-01' existing = {
  name: managedEnvironmentName
}

resource containerRegistry 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: containerRegistryName
}

resource pullIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: pullIdentityName
}

resource databaseBootstrapJob 'Microsoft.App/jobs@2026-07-01' = {
  name: bootstrapJobName
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${pullIdentity.id}': {}
    }
  }
  properties: {
    environmentId: managedEnvironment.id
    configuration: {
      triggerType: 'Manual'
      manualTriggerConfig: {
        parallelism: 1
        replicaCompletionCount: 1
      }
      replicaRetryLimit: 0
      replicaTimeout: 300
      registries: [
        {
          server: containerRegistry.properties.loginServer
          identity: pullIdentity.id
        }
      ]
      secrets: [
        {
          name: 'database-admin-url'
          value: adminDatabaseUrl
        }
        {
          name: 'database-app-password'
          value: databaseAppPassword
        }
      ]
    }
    template: {
      containers: [
        {
          name: 'database-bootstrap'
          image: backendImage
          command: [
            'python'
            '-m'
            'app.scripts.provision_app_database_user'
          ]
          resources: {
            cpu: any('0.5')
            memory: '1Gi'
          }
          env: [
            {
              name: 'DATABASE_ADMIN_URL'
              secretRef: 'database-admin-url'
            }
            {
              name: 'DATABASE_APP_USER'
              value: databaseAppLogin
            }
            {
              name: 'DATABASE_APP_PASSWORD'
              secretRef: 'database-app-password'
            }
            {
              name: 'DATABASE_NAME'
              value: 'powerwise'
            }
          ]
        }
      ]
    }
  }
}

output bootstrapJobName string = databaseBootstrapJob.name
