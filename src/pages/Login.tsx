import React, { useState } from 'react'
import { useAuth } from '@/context/AuthContext'
import { useNavigate, Link } from 'react-router-dom'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Sprout, Loader2, CheckCircle2, AlertCircle, Eye, EyeOff } from 'lucide-react'
import { toast } from 'sonner'

export default function Login() {
  const { login, register, requestPasswordReset, isAuthenticated } = useAuth()
  const navigate = useNavigate()

  // Redireciona se já autenticado
  React.useEffect(() => {
    document.title = 'Entrar ou Criar Conta | AgroRGB QGIS'
    if (isAuthenticated) {
      navigate('/')
    }
  }, [isAuthenticated, navigate])

  const [activeTab, setActiveTab] = useState<'login' | 'register'>('login')
  const [loading, setLoading] = useState(false)
  const [errorMsg, setErrorMsg] = useState('')
  const [showPassword, setShowPassword] = useState(false)

  // Login state
  const [loginEmail, setLoginEmail] = useState('jhonblackoretorno@gmail.com')
  const [loginPassword, setLoginPassword] = useState('Skip@Pass')

  // Register state
  const [regName, setRegName] = useState('')
  const [regEmail, setRegEmail] = useState('')
  const [regPassword, setRegPassword] = useState('')

  // Forgot password dialog / toggle
  const [forgotOpen, setForgotOpen] = useState(false)
  const [forgotEmail, setForgotEmail] = useState('')
  const [forgotSent, setForgotSent] = useState(false)

  const handleLoginSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setErrorMsg('')
    setLoading(true)

    const res = await login(loginEmail, loginPassword)
    setLoading(false)

    if (res.success) {
      toast.success('Login realizado com sucesso!')
      navigate('/')
    } else {
      setErrorMsg(res.error || 'Credenciais inválidas.')
    }
  }

  const handleRegisterSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setErrorMsg('')
    if (regPassword.length < 8) {
      setErrorMsg('A senha precisa ter no mínimo 8 caracteres.')
      return
    }
    setLoading(true)

    const res = await register(regName, regEmail, regPassword)
    setLoading(false)

    if (res.success) {
      toast.success('Conta criada com sucesso! Seja bem-vindo ao AgroRGB.')
      navigate('/')
    } else {
      setErrorMsg(res.error || 'Não foi possível cadastrar a conta.')
    }
  }

  const handleForgotSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!forgotEmail) return
    setLoading(true)
    const res = await requestPasswordReset(forgotEmail)
    setLoading(false)
    if (res.success) {
      setForgotSent(true)
      toast.success('Instruções de redefinição enviadas para o seu e-mail.')
    } else {
      toast.error('Falha ao enviar e-mail de recuperação.')
    }
  }

  return (
    <div className="mx-auto flex min-h-[calc(100dvh-4rem)] max-w-md items-center justify-center p-4">
      <Card className="w-full shadow-lg border-primary/20">
        <CardHeader className="text-center space-y-2">
          <div className="mx-auto flex size-12 items-center justify-center rounded-xl bg-primary/10 text-primary">
            <Sprout className="size-7" aria-hidden="true" />
          </div>
          <CardTitle className="text-2xl font-bold tracking-tight">
            <h1>AgroRGB QGIS</h1>
          </CardTitle>
          <CardDescription>
            Acesse o painel web para gerenciar talhas, ver análises de drone RGB e receber dados do
            plugin QGIS 3.x
          </CardDescription>
        </CardHeader>
        <CardContent>
          {errorMsg && (
            <Alert variant="destructive" className="mb-4">
              <AlertCircle className="size-4" aria-hidden="true" />
              <AlertDescription>{errorMsg}</AlertDescription>
            </Alert>
          )}

          {!forgotOpen ? (
            <Tabs value={activeTab} onValueChange={(v) => setActiveTab(v as 'login' | 'register')}>
              <TabsList className="grid w-full grid-cols-2 mb-4">
                <TabsTrigger value="login">Entrar</TabsTrigger>
                <TabsTrigger value="register">Criar Conta</TabsTrigger>
              </TabsList>

              <TabsContent value="login">
                <form onSubmit={handleLoginSubmit} className="space-y-4">
                  <div className="space-y-1.5">
                    <Label htmlFor="login-email">E-mail</Label>
                    <Input
                      id="login-email"
                      type="email"
                      autoComplete="username"
                      required
                      placeholder="seu-email@exemplo.com"
                      value={loginEmail}
                      onChange={(e) => setLoginEmail(e.target.value)}
                    />
                  </div>

                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between">
                      <Label htmlFor="login-pass">Senha</Label>
                      <button
                        type="button"
                        onClick={() => {
                          setForgotOpen(true)
                          setForgotEmail(loginEmail)
                        }}
                        className="text-xs text-primary underline-offset-4 hover:underline"
                      >
                        Esqueceu a senha?
                      </button>
                    </div>
                    <div className="relative">
                      <Input
                        id="login-pass"
                        type={showPassword ? 'text' : 'password'}
                        autoComplete="current-password"
                        required
                        className="pr-10"
                        value={loginPassword}
                        onChange={(e) => setLoginPassword(e.target.value)}
                      />
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        className="absolute right-0 top-0 h-full w-9 text-muted-foreground hover:text-foreground"
                        aria-label={showPassword ? 'Ocultar senha' : 'Ver senha'}
                        aria-pressed={showPassword}
                        onClick={() => setShowPassword(!showPassword)}
                      >
                        {showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                      </Button>
                    </div>
                  </div>

                  <Button type="submit" disabled={loading} className="w-full">
                    {loading && <Loader2 className="mr-2 size-4 animate-spin" aria-hidden="true" />}
                    {loading ? 'Entrando...' : 'Entrar no Painel'}
                  </Button>

                  <div className="rounded-md bg-muted/60 p-3 text-xs text-muted-foreground space-y-1">
                    <p className="font-semibold text-foreground">Credenciais de teste geradas:</p>
                    <p>
                      E-mail:{' '}
                      <code className="bg-background px-1 py-0.5 rounded">
                        jhonblackoretorno@gmail.com
                      </code>
                    </p>
                    <p>
                      Senha: <code className="bg-background px-1 py-0.5 rounded">Skip@Pass</code>
                    </p>
                  </div>
                </form>
              </TabsContent>

              <TabsContent value="register">
                <form onSubmit={handleRegisterSubmit} className="space-y-4">
                  <div className="space-y-1.5">
                    <Label htmlFor="reg-name">Nome Completo</Label>
                    <Input
                      id="reg-name"
                      type="text"
                      autoComplete="name"
                      required
                      placeholder="ex: João Silva"
                      value={regName}
                      onChange={(e) => setRegName(e.target.value)}
                    />
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="reg-email">E-mail</Label>
                    <Input
                      id="reg-email"
                      type="email"
                      autoComplete="username"
                      required
                      placeholder="nome@dominio.com"
                      value={regEmail}
                      onChange={(e) => setRegEmail(e.target.value)}
                    />
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="reg-pass">Senha (mínimo 8 caracteres)</Label>
                    <div className="relative">
                      <Input
                        id="reg-pass"
                        type={showPassword ? 'text' : 'password'}
                        autoComplete="new-password"
                        required
                        minLength={8}
                        className="pr-10"
                        value={regPassword}
                        onChange={(e) => setRegPassword(e.target.value)}
                      />
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        className="absolute right-0 top-0 h-full w-9 text-muted-foreground hover:text-foreground"
                        aria-label={showPassword ? 'Ocultar senha' : 'Ver senha'}
                        aria-pressed={showPassword}
                        onClick={() => setShowPassword(!showPassword)}
                      >
                        {showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                      </Button>
                    </div>
                  </div>

                  <Button type="submit" disabled={loading} className="w-full">
                    {loading && <Loader2 className="mr-2 size-4 animate-spin" aria-hidden="true" />}
                    {loading ? 'Cadastrando...' : 'Criar Minha Conta'}
                  </Button>
                </form>
              </TabsContent>
            </Tabs>
          ) : (
            <div className="space-y-4">
              <div className="text-center">
                <h2 className="text-base font-semibold">Recuperar Senha</h2>
                <p className="text-xs text-muted-foreground">
                  Informe o e-mail cadastrado para receber o link oficial de redefinição de senha.
                </p>
              </div>

              {forgotSent ? (
                <div className="rounded-lg bg-primary/10 p-4 text-center space-y-2">
                  <CheckCircle2 className="mx-auto size-8 text-primary" aria-hidden="true" />
                  <p className="text-sm font-medium">E-mail de recuperação enviado!</p>
                  <p className="text-xs text-muted-foreground">
                    Verifique sua caixa de entrada e siga as orientações do e-mail.
                  </p>
                  <Button
                    variant="outline"
                    size="sm"
                    className="mt-2"
                    onClick={() => {
                      setForgotOpen(false)
                      setForgotSent(false)
                    }}
                  >
                    Voltar para o Login
                  </Button>
                </div>
              ) : (
                <form onSubmit={handleForgotSubmit} className="space-y-4">
                  <div className="space-y-1.5">
                    <Label htmlFor="forgot-email">Seu E-mail</Label>
                    <Input
                      id="forgot-email"
                      type="email"
                      required
                      placeholder="seu-email@exemplo.com"
                      value={forgotEmail}
                      onChange={(e) => setForgotEmail(e.target.value)}
                    />
                  </div>
                  <div className="flex gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      className="w-1/2"
                      onClick={() => setForgotOpen(false)}
                    >
                      Cancelar
                    </Button>
                    <Button type="submit" disabled={loading} className="w-1/2">
                      {loading && (
                        <Loader2 className="mr-2 size-4 animate-spin" aria-hidden="true" />
                      )}
                      Enviar Link
                    </Button>
                  </div>
                </form>
              )}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
