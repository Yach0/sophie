import { api } from './api'
import type { WidgetLoginData } from './widget-login'

const customHeaders = {
  'X-Client-Type': 'sophiehub-web',
  'X-Request-Source': 'auth-provider',
}

export const authApi = {
  login: async (operatorToken: string) => {
    return api.POST('/auth/login/operator', {
      body: { token: operatorToken },
      headers: customHeaders,
    })
  },

  loginTMA: async (initData: string) => {
    return api.POST('/auth/login/tma', {
      body: { initData },
      headers: customHeaders,
    })
  },

  loginWidget: async (data: WidgetLoginData) => {
    return api.POST('/auth/login/widget', {
      body: data,
      headers: customHeaders,
    })
  },
}
