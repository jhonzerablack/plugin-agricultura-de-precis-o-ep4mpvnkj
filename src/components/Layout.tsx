import { useEffect, useRef, useState } from 'react'
import { Outlet, useLocation, Link, NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '@/context/AuthContext'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from '@/components/ui/sheet'
import {
  Sprout,
  LayoutDashboard,
  MapPin,
  UploadCloud,
  Download,
  BookOpen,
  Menu,
  LogOut,
  User,
  ExternalLink,
  BellRing,
  Settings,
} from 'lucide-react'

export default function Layout() {
  const { pathname } = useLocation()
  const mainRef = useRef<HTMLElement>(null)
  const lastPath = useRef(pathname)
  const { user, isAuthenticated, logout } = useAuth()
  const navigate = useNavigate()
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)

  useEffect(() => {
    if (lastPath.current === pathname) return
    lastPath.current = pathname
    window.scrollTo({ top: 0, behavior: 'instant' })
    mainRef.current?.focus({ preventScroll: true })
    setMobileMenuOpen(false)
  }, [pathname])

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  const navItems = [
    { to: '/', label: 'Painel', icon: LayoutDashboard },
    { to: '/talhas', label: 'Talhas', icon: MapPin },
    { to: '/analises/nova', label: 'Nova Análise', icon: UploadCloud },
    { to: '/alertas', label: 'Alertas', icon: BellRing },
    { to: '/configuracoes', label: 'Configurações', icon: Settings },
    { to: '/download-plugin', label: 'Download do Plugin', icon: Download },
    { to: '/documentacao', label: 'Documentação', icon: BookOpen },
  ]

  return (
    <div className="flex min-h-dvh flex-col bg-background text-foreground">
      {/* Skip Link para acessibilidade */}
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-primary focus:px-4 focus:py-2 focus:text-primary-foreground focus:ring-2 focus:ring-ring"
      >
        Pular para o conteúdo principal
      </a>

      {/* Header com Navegação */}
      <header className="sticky top-0 z-40 border-b bg-card/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-6">
            <Link
              to="/"
              className="flex items-center gap-2 text-lg font-bold tracking-tight text-primary hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 rounded-md"
            >
              <div className="flex size-9 items-center justify-center rounded-lg bg-primary text-primary-foreground">
                <Sprout className="size-5" aria-hidden="true" />
              </div>
              <span className="flex flex-col text-left leading-none">
                <span className="text-base font-extrabold text-foreground">AgroRGB</span>
                <span className="text-[11px] font-medium text-muted-foreground">
                  Plugin QGIS & Painel
                </span>
              </span>
            </Link>

            {/* Desktop Nav */}
            <nav aria-label="Principal" className="hidden md:flex md:items-center md:gap-1">
              {navItems.map((item) => {
                const Icon = item.icon
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === '/'}
                    className={({ isActive }) =>
                      `flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                        isActive
                          ? 'bg-primary/10 text-primary font-semibold border-b-2 border-primary'
                          : 'text-muted-foreground hover:bg-muted hover:text-foreground'
                      }`
                    }
                  >
                    <Icon className="size-4" aria-hidden="true" />
                    <span>{item.label}</span>
                  </NavLink>
                )
              })}
            </nav>
          </div>

          <div className="flex items-center gap-2">
            {isAuthenticated ? (
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button
                    variant="outline"
                    size="sm"
                    className="flex items-center gap-2 focus-visible:ring-2 focus-visible:ring-ring"
                    aria-label="Menu do usuário"
                  >
                    <User className="size-4 text-primary" aria-hidden="true" />
                    <span className="hidden sm:inline max-w-[140px] truncate text-xs font-medium">
                      {user?.name || user?.email || 'Produtor'}
                    </span>
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end" className="w-56">
                  <DropdownMenuLabel>
                    <div className="flex flex-col space-y-1">
                      <p className="text-sm font-medium leading-none">
                        {user?.name || 'Produtor Rural'}
                      </p>
                      <p className="text-xs leading-none text-muted-foreground truncate">
                        {user?.email}
                      </p>
                    </div>
                  </DropdownMenuLabel>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem asChild>
                    <Link to="/talhas" className="cursor-pointer">
                      <MapPin className="mr-2 size-4" aria-hidden="true" />
                      Minhas Talhas
                    </Link>
                  </DropdownMenuItem>
                  <DropdownMenuItem asChild>
                    <Link to="/download-plugin" className="cursor-pointer">
                      <Download className="mr-2 size-4" aria-hidden="true" />
                      Baixar Plugin QGIS
                    </Link>
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem
                    onClick={handleLogout}
                    className="text-destructive cursor-pointer"
                  >
                    <LogOut className="mr-2 size-4" aria-hidden="true" />
                    Sair da Conta
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            ) : (
              <Button asChild size="sm" variant="default">
                <Link to="/login">Entrar / Cadastrar</Link>
              </Button>
            )}

            {/* Mobile Menu Sheet */}
            <div className="md:hidden">
              <Sheet open={mobileMenuOpen} onOpenChange={setMobileMenuOpen}>
                <SheetTrigger asChild>
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label="Abrir menu de navegação"
                    className="focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <Menu className="size-5" aria-hidden="true" />
                  </Button>
                </SheetTrigger>
                <SheetContent side="right" className="w-72">
                  <SheetHeader className="text-left border-b pb-4">
                    <SheetTitle className="flex items-center gap-2 text-base">
                      <Sprout className="size-5 text-primary" aria-hidden="true" />
                      AgroRGB - QGIS
                    </SheetTitle>
                  </SheetHeader>
                  <nav aria-label="Navegação móvel" className="flex flex-col gap-1 py-4">
                    {navItems.map((item) => {
                      const Icon = item.icon
                      return (
                        <NavLink
                          key={item.to}
                          to={item.to}
                          end={item.to === '/'}
                          onClick={() => setMobileMenuOpen(false)}
                          className={({ isActive }) =>
                            `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                              isActive
                                ? 'bg-primary/10 text-primary font-semibold'
                                : 'text-muted-foreground hover:bg-muted hover:text-foreground'
                            }`
                          }
                        >
                          <Icon className="size-4" aria-hidden="true" />
                          <span>{item.label}</span>
                        </NavLink>
                      )
                    })}
                    <div className="mt-4 pt-4 border-t flex flex-col gap-2">
                      {isAuthenticated ? (
                        <Button
                          variant="destructive"
                          size="sm"
                          onClick={() => {
                            setMobileMenuOpen(false)
                            handleLogout()
                          }}
                          className="justify-start gap-2"
                        >
                          <LogOut className="size-4" aria-hidden="true" />
                          Sair da Conta
                        </Button>
                      ) : (
                        <Button asChild size="sm" onClick={() => setMobileMenuOpen(false)}>
                          <Link to="/login">Entrar no Sistema</Link>
                        </Button>
                      )}
                    </div>
                  </nav>
                </SheetContent>
              </Sheet>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content Landmark */}
      <main id="main-content" ref={mainRef} tabIndex={-1} className="flex-1 focus:outline-none">
        <Outlet />
      </main>

      {/* Footer */}
      <footer className="border-t bg-card py-6 text-center text-xs text-muted-foreground">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-4 sm:flex-row sm:px-6 lg:px-8">
          <p>
            © {new Date().getFullYear()} Plugin Agricultura de Precisão. Índices RGB (VARI, ExG,
            GLI, TGI) para QGIS 3.x.
          </p>
          <div className="flex items-center gap-4">
            <Link to="/documentacao" className="underline hover:text-foreground">
              Documentação
            </Link>
            <Link to="/download-plugin" className="underline hover:text-foreground">
              Download do Plugin
            </Link>
            <a
              href="https://qgis.org"
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 underline hover:text-foreground"
            >
              QGIS.org
              <ExternalLink className="size-3" aria-hidden="true" />
              <span className="sr-only">(abre em nova aba)</span>
            </a>
          </div>
        </div>
      </footer>
    </div>
  )
}
