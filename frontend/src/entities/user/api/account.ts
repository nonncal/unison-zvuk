import { baseApi, request, requestModel, setCsrfToken, type HTTPModels } from '@/shared/api'
import { appMode } from '@/shared/config'
import { errorMessage } from '@/shared/lib/errors'

export async function enterAccount(
  mode: 'login' | 'register',
  payload: HTTPModels['SignIn'] | HTTPModels['SignUp'],
) {
  const data = await requestModel('AuthResult', `/auth/${mode}`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
  setCsrfToken(data.csrfToken)
}

export async function deleteAccount(payload: HTTPModels['AccountPassword']) {
  await request<void>('/auth/me', { method: 'DELETE', body: JSON.stringify(payload) })
  setCsrfToken(null)
}

const accountApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    account: build.query<HTTPModels['AuthState'], void>({
      async queryFn() {
        try {
          return { data: await requestModel('AuthState', '/auth/me') }
        } catch (error) {
          return { error: { message: errorMessage(error) } }
        }
      },
      providesTags: ['Account'],
    }),
    listeningHistory: build.query<HTTPModels['AccountHistory'], void>({
      async queryFn() {
        try {
          return { data: await requestModel('AccountHistory', '/auth/history') }
        } catch (error) {
          return { error: { message: errorMessage(error) } }
        }
      },
      providesTags: ['AccountHistory'],
      keepUnusedDataFor: 0,
    }),
    signOut: build.mutation<null, void>({
      async queryFn() {
        try {
          await request<void>('/auth/logout', { method: 'POST' })
          setCsrfToken(null)
          return { data: null }
        } catch (error) {
          return { error: { message: errorMessage(error) } }
        }
      },
      invalidatesTags: (_result, error) => (error ? [] : ['Account', 'AccountHistory']),
    }),
  }),
})

export const { useListeningHistoryQuery, useSignOutMutation } = accountApi
export const refreshAccount = () => accountApi.util.invalidateTags(['Account', 'AccountHistory'])

export function useAccount() {
  return accountApi.useAccountQuery(undefined, { skip: appMode !== 'api' })
}
