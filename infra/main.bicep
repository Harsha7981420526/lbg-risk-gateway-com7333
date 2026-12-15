// Landing zone for the LBG risk-tiered gateway (Assessment 2, Section 5).
// Deploys a Log Analytics workspace, a container registry and a Container Apps
// environment. Scale rules mirror the Kubernetes HPA used locally (2 to 8 replicas).
targetScope = 'resourceGroup'

@description('Short prefix for resource names')
param prefix string = 'lbgdemo'

@description('Azure region')
param location string = resourceGroup().location

var suffix = uniqueString(resourceGroup().id)

resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: '${prefix}-logs-${suffix}'
  location: location
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
  }
}

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: '${prefix}acr${suffix}'
  location: location
  sku: { name: 'Basic' }
  properties: {
    adminUserEnabled: false
  }
}

resource env 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: '${prefix}-env'
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logs.properties.customerId
        sharedKey: logs.listKeys().primarySharedKey
      }
    }
  }
}

output registryLoginServer string = acr.properties.loginServer
output environmentId string = env.id
