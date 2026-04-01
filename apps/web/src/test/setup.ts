/** Vitest test setup. */
/// <reference types="vitest" />
import '@testing-library/jest-dom'

// Mock AWS Amplify
vi.mock('aws-amplify/auth', () => ({
  fetchAuthSession: vi.fn(() => Promise.resolve({
    credentials: {
      accessKeyId: 'test',
      secretAccessKey: 'test',
      sessionToken: 'test',
    },
  })),
  getCurrentUser: vi.fn(() => Promise.resolve({ userId: 'test-user' })),
}))

vi.mock('aws-amplify', () => ({
  Amplify: { configure: vi.fn() },
}))
