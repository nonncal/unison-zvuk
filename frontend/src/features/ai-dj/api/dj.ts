import { baseApi, requestModel, type HTTPModels } from '@/shared/api'
import { AppError, errorMessage } from '@/shared/lib/errors'

const djApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    askDj: build.mutation<HTTPModels['DJResult'], { roomId: string; message: string }>({
      async queryFn({ roomId, message }, { signal }) {
        try {
          return {
            data: await requestModel('DJResult', `/rooms/${roomId}/dj`, {
              method: 'POST',
              body: JSON.stringify({ message }),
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
