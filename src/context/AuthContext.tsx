import React, { createContext, useContext, useEffect, useState } from 'react'
import pb from '@/lib/pocketbase/client'
import type { RecordModel } from 'pocketbase'

interface AuthContextType {
  user: RecordModel | null
  token: string | null
  isLoading: boolean
  isAuthenticated: boolean
  login: (email: string, pass: string) => Promise<{ success: boolean; error?: string }>
  register: (
    name: string,
    email: string,
    pass: string,
  ) => Promise<{ success: boolean; error?: string }>
  requestPasswordReset: (email: string) => Promise<{ success: boolean; error?: string }>
  logout: () => void
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<RecordModel | null>(pb.authStore.record)
  const [token, setToken] = useState<string | null>(pb.authStore.token)
  const [isLoading, setIsLoading] = useState<boolean>(true)

  useEffect(() => {
    // Escuta mudanças de authStore
    const unsubscribe = pb.authStore.onChange((newToken, newRecord) => {
      setToken(newToken)
      setUser(newRecord)
    })

    // Se houver token mas ainda não validou
    if (pb.authStore.isValid) {
      setUser(pb.authStore.record)
      setToken(pb.authStore.token)
    }
    setIsLoading(false)

    return () => {
      unsubscribe()
    }
  }, [])

  const login = async (email: string, pass: string) => {
    try {
      const authData = await pb.collection('users').authWithPassword(email.trim(), pass)
      setUser(authData.record)
      setToken(authData.token)
      return { success: true }
    } catch (err: unknown) {
      const errorMsg =
        err instanceof Error
          ? err.message
          : 'Falha ao realizar login. Verifique seu e-mail e senha.'
      return { success: false, error: errorMsg }
    }
  }

  const register = async (name: string, email: string, pass: string) => {
    try {
      const newUser = await pb.collection('users').create({
        name: name.trim(),
        email: email.trim(),
        password: pass,
        passwordConfirm: pass,
      })
      // Tenta enviar verificação de e-mail (se configurado)
      try {
        await pb.collection('users').requestVerification(email.trim())
      } catch {
        /* intentionally ignored */
      }

      // Autentica logo em seguida
      const authData = await pb.collection('users').authWithPassword(email.trim(), pass)
      setUser(authData.record || newUser)
      setToken(authData.token)
      return { success: true }
    } catch (err: unknown) {
      const errorMsg =
        err instanceof Error ? err.message : 'Falha ao criar conta. Verifique os dados informados.'
      return { success: false, error: errorMsg }
    }
  }

  const requestPasswordReset = async (email: string) => {
    try {
      await pb.collection('users').requestPasswordReset(email.trim())
      return { success: true }
    } catch (err: unknown) {
      const errorMsg =
        err instanceof Error ? err.message : 'Não foi possível solicitar a recuperação.'
      return { success: false, error: errorMsg }
    }
  }

  const logout = () => {
    pb.authStore.clear()
    setUser(null)
    setToken(null)
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isLoading,
        isAuthenticated: !!user,
        login,
        register,
        requestPasswordReset,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthContextType {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth deve ser usado dentro de um AuthProvider')
  }
  return context
}
