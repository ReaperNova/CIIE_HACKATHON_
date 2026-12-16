const KEY = 'secondserve.tokens'

export interface Tokens {
  access_token: string
  refresh_token: string
}

export function loadTokens(): Tokens | null {
  const saved = localStorage.getItem(KEY)
  return saved ? (JSON.parse(saved) as Tokens) : null
}

export function saveTokens({ access_token, refresh_token }: Tokens) {
  localStorage.setItem(KEY, JSON.stringify({ access_token, refresh_token }))
}

export function clearTokens() {
  localStorage.removeItem(KEY)
}
