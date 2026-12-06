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
    myLibrary: build.query<HTTPModels['LibraryList'], void>({
      async queryFn() {
        try {
          return { data: await requestModel('LibraryList', '/library') }
        } catch (error) {
          return { error: { message: errorMessage(error) } }
        }
      },
      providesTags: ['Library'],
    }),
    forgetTrack: build.mutation<null, string>({
      async queryFn(trackId) {
        try {
          await request<void>(`/library/${trackId}`, { method: 'DELETE' })
          return { data: null }
        } catch (error) {
          return { error: { message: errorMessage(error) } }
        }
      },
      invalidatesTags: (_result, error) => (error ? [] : ['Library']),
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
      invalidatesTags: (_result, error) => (error ? [] : ['Account', 'AccountHistory', 'Library']),
    }),
  }),
})

export const {
  useListeningHistoryQuery,
  useSignOutMutation,
  useMyLibraryQuery,
  useForgetTrackMutation,
} = accountApi
export const refreshAccount = () =>
  accountApi.util.invalidateTags(['Account', 'AccountHistory', 'Library'])
export const refreshLibrary = () => accountApi.util.invalidateTags(['Library'])

/** Put a track from the listener's library into the room; returns the room's copy. */
export async function addLibraryTrack(roomId: string, trackId: string) {
  return requestModel('Track', `/rooms/${roomId}/library-tracks`, {
    method: 'POST',
    body: JSON.stringify({ trackId }),
  })
}

export function useAccount() {
  return accountApi.useAccountQuery(undefined, { skip: appMode !== 'api' })
}
