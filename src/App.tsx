import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { Toaster } from '@/components/ui/toaster'
import { Toaster as Sonner } from '@/components/ui/sonner'
import { TooltipProvider } from '@/components/ui/tooltip'
import { AuthProvider } from '@/context/AuthContext'
import Layout from '@/components/Layout'

import Index from '@/pages/Index'
import Login from '@/pages/Login'
import Talhas from '@/pages/Talhas'
import NovaAnalise from '@/pages/NovaAnalise'
import DetalheAnalise from '@/pages/DetalheAnalise'
import Alertas from '@/pages/Alertas'
import Configuracoes from '@/pages/Configuracoes'
import DownloadPlugin from '@/pages/DownloadPlugin'
import Documentacao from '@/pages/Documentacao'
import RelatorioPublico from '@/pages/RelatorioPublico'
import NotFound from '@/pages/NotFound'

const App = () => (
  <BrowserRouter>
    <AuthProvider>
      <TooltipProvider>
        <Toaster />
        <Sonner position="top-right" closeButton richColors />
        <Routes>
          <Route element={<Layout />}>
            <Route path="/" element={<Index />} />
            <Route path="/login" element={<Login />} />
            <Route path="/talhas" element={<Talhas />} />
            <Route path="/analises/nova" element={<NovaAnalise />} />
            <Route path="/analises/:id" element={<DetalheAnalise />} />
            <Route path="/alertas" element={<Alertas />} />
            <Route path="/configuracoes" element={<Configuracoes />} />
            <Route path="/download-plugin" element={<DownloadPlugin />} />
            <Route path="/documentacao" element={<Documentacao />} />
          </Route>
          <Route path="/relatorio/:id" element={<RelatorioPublico />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </TooltipProvider>
    </AuthProvider>
  </BrowserRouter>
)

export default App
