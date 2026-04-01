/** Amplify configuration from VITE_ environment variables. */

export const awsConfig = {
  region: import.meta.env.VITE_AWS_REGION || 'us-east-1',
  userPoolId: import.meta.env.VITE_USER_POOL_ID || '',
  userPoolClientId: import.meta.env.VITE_USER_POOL_CLIENT_ID || '',
  identityPoolId: import.meta.env.VITE_IDENTITY_POOL_ID || '',
}

export const appConfig = {
  chatHandlerFn: import.meta.env.VITE_CHAT_HANDLER_FN || 'pi-chat_handler',
  getSessionFn: import.meta.env.VITE_GET_SESSION_FN || 'pi-get_session',
  listSessionsFn: import.meta.env.VITE_LIST_SESSIONS_FN || 'pi-list_sessions',
  triggerIngestionFn: import.meta.env.VITE_TRIGGER_INGESTION_FN || 'pi-trigger_ingestion',
  getConfigFn: import.meta.env.VITE_GET_CONFIG_FN || 'pi-get_config',
  updateConfigFn: import.meta.env.VITE_UPDATE_CONFIG_FN || 'pi-update_config',
}

export const amplifyConfig = {
  Auth: {
    Cognito: {
      userPoolId: awsConfig.userPoolId,
      userPoolClientId: awsConfig.userPoolClientId,
      identityPoolId: awsConfig.identityPoolId,
      loginWith: { email: true },
      signUpVerificationMethod: 'code' as const,
      userAttributes: { email: { required: true } },
      allowGuestAccess: false,
      passwordFormat: {
        minLength: 8,
        requireLowercase: true,
        requireUppercase: true,
        requireNumbers: true,
        requireSpecialCharacters: false,
      },
    },
  },
}
