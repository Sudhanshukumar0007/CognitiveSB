import { createClient } from '@supabase/supabase-js'

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY

// SEC-15: fail loudly instead of silently talking to "https://placeholder.supabase.co".
if (!supabaseUrl || !supabaseAnonKey) {
  throw new Error(
    'Missing VITE_SUPABASE_URL / VITE_SUPABASE_ANON_KEY. Copy frontend/.env.example to frontend/.env ' +
      '(or pass them as build args) and rebuild.',
  )
}

export const supabase = createClient(supabaseUrl, supabaseAnonKey)
