import { baseApi, requestModel, type HTTPModels } from '@/shared/api'
import { AppError, errorMessage } from '@/shared/lib/errors'

export type DJSource = NonNullable<HTTPModels['DJRequest']['source']>

const djApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    askDj: build.mutation<
      HTTPModels['DJResult'],
      { roomId: string; message: string; source: DJSource }
    >({
      async queryFn({ roomId, message, source }, { signal }) {
        try {
          return {
            data: await requestModel('DJResult', `/rooms/${roomId}/dj`, {
              method: 'POST',
              body: JSON.stringify({ message, source }),
              signal,
            }),
          }
        } catch (error) {
          return {
            error: {
              message:
                error instanceof AppError && error.code === 'RATE_LIMITED'
                  ? 'Слишком много запросов к диджею. Попробуйте через минуту.'
                  : errorMessage(error),
            },
          }
        }
      },
    }),
  }),
})

export const { useAskDjMutation } = djApi
