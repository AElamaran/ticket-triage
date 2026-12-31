// Everything the project needs in Azure, with limited permissions for GitHub.
param location string = 'japaneast'
@description('Output of: python -m cloud.names')
param suffix string
@description('Who may use the GitHub identities: repo:OWNER@OWNER_ID/REPO@REPO_ID:ref:refs/heads/main')
param githubSubject string
@description('Object ID of the person who runs the application')
param userObjectId string

var roles = {
  dataScientist: 'f6c7c914-8db3-469d-8ca1-694a8f32e121'
  aiUser: 'a97b65f3-24c7-4388-baec-2e87135dc908' // Cognitive Services User
}

resource storage 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: 'ticket${suffix}'
  location: location
  kind: 'StorageV2'
  sku: { name: 'Standard_LRS' }
  properties: { allowBlobPublicAccess: false, minimumTlsVersion: 'TLS1_2', supportsHttpsTrafficOnly: true }
}

resource vault 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: 'ticket-kv-${suffix}'
  location: location
  properties: { tenantId: subscription().tenantId, enableRbacAuthorization: true, sku: { family: 'A', name: 'standard' } }
}

resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: 'ticket-logs-${suffix}'
  location: location
  properties: { sku: { name: 'PerGB2018' }, retentionInDays: 30 }
}

resource insights 'Microsoft.Insights/components@2020-02-02' = {
  name: 'ticket-insights-${suffix}'
  location: location
  kind: 'web'
  properties: { Application_Type: 'web', WorkspaceResourceId: logs.id }
}

resource workspace 'Microsoft.MachineLearningServices/workspaces@2024-10-01' = {
  name: 'ticket-triage-ws'
  location: location
  identity: { type: 'SystemAssigned' }
  sku: { name: 'Basic', tier: 'Basic' }
  properties: { storageAccount: storage.id, keyVault: vault.id, applicationInsights: insights.id }
}

// No machine runs (or costs anything) until a pipeline starts, and it stops after 5 idle minutes.
resource cluster 'Microsoft.MachineLearningServices/workspaces/computes@2024-10-01' = {
  parent: workspace
  name: 'cpu-cluster'
  location: location
  properties: {
    computeType: 'AmlCompute'
    properties: {
      vmSize: 'Standard_F4s_v2'
      vmPriority: 'Dedicated'
      remoteLoginPortPublicAccess: 'Disabled'
      scaleSettings: { minNodeCount: 0, maxNodeCount: 1, nodeIdleTimeBeforeScaleDown: 'PT5M' }
    }
  }
}

resource ai 'Microsoft.CognitiveServices/accounts@2024-10-01' = {
  name: 'ticket-ai-${suffix}'
  location: location
  kind: 'AIServices'
  sku: { name: 'S0' }
  properties: {
    customSubDomainName: 'ticket-ai-${suffix}'
    disableLocalAuth: true // no API keys: only Entra sign-in works
    publicNetworkAccess: 'Enabled'
  }
}

// Stricter than Azure's default: block harmful replies from "Low" severity up.
resource filter 'Microsoft.CognitiveServices/accounts/raiPolicies@2024-10-01' = {
  parent: ai
  name: 'strict-output'
  properties: {
    mode: 'Blocking'
    basePolicyName: 'Microsoft.Default'
    contentFilters: concat(
      map(['Hate', 'Sexual', 'Violence', 'Selfharm'], n => { name: n, blocking: true, enabled: true, severityThreshold: 'Medium', source: 'Prompt' }),
      map(['Hate', 'Sexual', 'Violence', 'Selfharm'], n => { name: n, blocking: true, enabled: true, severityThreshold: 'Low', source: 'Completion' }),
      [{ name: 'Jailbreak', blocking: true, enabled: true, source: 'Prompt' }]
    )
  }
}

resource notes 'Microsoft.CognitiveServices/accounts/deployments@2024-10-01' = {
  parent: ai
  name: 'handover-notes'
  sku: { name: 'GlobalStandard', capacity: 10 }
  properties: {
    model: { format: 'OpenAI-OSS', name: 'gpt-oss-120b', version: '4' }
    raiPolicyName: filter.name
  }
}

resource trainer 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'ticket-github-train'
  location: location
}
resource deployer 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'ticket-github-deploy'
  location: location
}
resource trainerLogin 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = {
  parent: trainer
  name: 'github'
  properties: { issuer: 'https://token.actions.githubusercontent.com', subject: githubSubject, audiences: ['api://AzureADTokenExchange'] }
}
resource deployerLogin 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = {
  parent: deployer
  name: 'github'
  properties: { issuer: 'https://token.actions.githubusercontent.com', subject: githubSubject, audiences: ['api://AzureADTokenExchange'] }
}

// Can deploy, but cannot change models, so it cannot approve one.
resource deployRole 'Microsoft.Authorization/roleDefinitions@2022-04-01' = {
  name: guid(resourceGroup().id, 'ticket-triage-deployer')
  properties: {
    roleName: 'Ticket triage deployer ${suffix}'
    description: 'Deploys approved models. Cannot register, change or approve models.'
    type: 'CustomRole'
    assignableScopes: [resourceGroup().id]
    permissions: [
      {
        actions: [
          'Microsoft.MachineLearningServices/workspaces/read'
          'Microsoft.MachineLearningServices/workspaces/*/read'
          'Microsoft.MachineLearningServices/workspaces/*/write'
          'Microsoft.MachineLearningServices/workspaces/*/delete'
          'Microsoft.MachineLearningServices/workspaces/*/action'
        ]
        notActions: [
          'Microsoft.MachineLearningServices/workspaces/models/write'
          'Microsoft.MachineLearningServices/workspaces/models/delete'
          'Microsoft.MachineLearningServices/workspaces/models/versions/write'
          'Microsoft.MachineLearningServices/workspaces/models/versions/delete'
          'Microsoft.MachineLearningServices/workspaces/computes/*/write'
          'Microsoft.MachineLearningServices/workspaces/computes/*/delete'
        ]
      }
    ]
  }
}

resource trainerAccess 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(workspace.id, trainer.id, 'train')
  scope: workspace
  properties: {
    principalId: trainer.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.dataScientist)
  }
}
resource deployerAccess 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(workspace.id, deployer.id, 'deploy')
  scope: workspace
  properties: {
    principalId: deployer.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: deployRole.id
  }
}
resource userAccess 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(ai.id, userObjectId, 'use')
  scope: ai
  properties: {
    principalId: userObjectId
    principalType: 'User'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.aiUser)
  }
}

output trainClientId string = trainer.properties.clientId
output deployClientId string = deployer.properties.clientId
