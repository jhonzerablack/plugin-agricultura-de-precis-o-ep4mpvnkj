import React, { useEffect, useState } from 'react'
import { useAuth } from '@/context/AuthContext'
import {
  listTalhas,
  createTalha,
  updateTalha,
  deleteTalha,
  listAnalises,
  type TalhaRecord,
  type AnaliseRecord,
} from '@/services/api'
import { listAlertas, type AlertaRecord } from '@/services/alertas'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Badge } from '@/components/ui/badge'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Plus, Edit2, Trash2, MapPin, Loader2, Sprout, Search, BellRing } from 'lucide-react'
import { toast } from 'sonner'
import { Link } from 'react-router-dom'

export default function Talhas() {
  const { isAuthenticated } = useAuth()
  const [talhas, setTalhas] = useState<TalhaRecord[]>([])
  const [analises, setAnalises] = useState<AnaliseRecord[]>([])
  const [alertas, setAlertas] = useState<AlertaRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [searchTerm, setSearchTerm] = useState('')

  // Modal de Criação / Edição
  const [dialogOpen, setDialogOpen] = useState(false)
  const [editingTalha, setEditingTalha] = useState<TalhaRecord | null>(null)
  const [saving, setSaving] = useState(false)

  // Formulário
  const [formNome, setFormNome] = useState('')
  const [formCultura, setFormCultura] = useState('')
  const [formArea, setFormArea] = useState<number | string>('')
  const [formObs, setFormObs] = useState('')

  // Modal de Exclusão
  const [deleteConfirmOpen, setDeleteConfirmOpen] = useState(false)
  const [talhaToDelete, setTalhaToDelete] = useState<TalhaRecord | null>(null)
  const [deleting, setDeleting] = useState(false)

  useEffect(() => {
    document.title = 'Talhas Agrícolas | AgroRGB QGIS'
    loadData()
  }, [isAuthenticated])

  const loadData = async () => {
    setLoading(true)
    try {
      if (isAuthenticated) {
        const [t, a] = await Promise.all([listTalhas(), listAnalises()])
        setTalhas(t)
        setAnalises(a)
        listAlertas({ status: 'ativo' })
          .then(setAlertas)
          .catch(() => setAlertas([]))
      } else {
        setTalhas([])
      }
    } catch (err) {
      toast.error('Erro ao carregar talhas cadastradas.')
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  const openCreateDialog = () => {
    setEditingTalha(null)
    setFormNome('')
    setFormCultura('')
    setFormArea('')
    setFormObs('')
    setDialogOpen(true)
  }

  const openEditDialog = (talha: TalhaRecord) => {
    setEditingTalha(talha)
    setFormNome(talha.nome)
    setFormCultura(talha.cultura)
    setFormArea(talha.area)
    setFormObs(talha.observacoes || '')
    setDialogOpen(true)
  }

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!formNome.trim() || !formCultura.trim() || !formArea) {
      toast.error('Preencha os campos obrigatórios (Nome, Cultura e Área).')
      return
    }

    setSaving(true)
    try {
      if (editingTalha) {
        await updateTalha(editingTalha.id, {
          nome: formNome.trim(),
          cultura: formCultura.trim(),
          area: Number(formArea),
          observacoes: formObs.trim(),
        })
        toast.success(`Talha "${formNome}" atualizada com sucesso!`)
      } else {
        await createTalha({
          nome: formNome.trim(),
          cultura: formCultura.trim(),
          area: Number(formArea),
          observacoes: formObs.trim(),
        })
        toast.success(`Talha "${formNome}" cadastrada com sucesso!`)
      }
      setDialogOpen(false)
      loadData()
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Falha ao salvar talha.'
      toast.error(msg)
    } finally {
      setSaving(false)
    }
  }

  const confirmDelete = (talha: TalhaRecord) => {
    setTalhaToDelete(talha)
    setDeleteConfirmOpen(true)
  }

  const handleDelete = async () => {
    if (!talhaToDelete) return
    setDeleting(true)
    try {
      await deleteTalha(talhaToDelete.id)
      toast.success(`Talha "${talhaToDelete.nome}" excluída com sucesso.`)
      setDeleteConfirmOpen(false)
      setTalhaToDelete(null)
      loadData()
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Não foi possível excluir a talha.'
      toast.error(msg)
    } finally {
      setDeleting(false)
    }
  }

  const filteredTalhas = talhas.filter(
    (t) =>
      t.nome.toLowerCase().includes(searchTerm.toLowerCase()) ||
      t.cultura.toLowerCase().includes(searchTerm.toLowerCase()),
  )

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      {/* Cabeçalho */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Talhas Cadastradas</h1>
          <p className="text-sm text-muted-foreground mt-1">
            Cadastre os talhões da sua propriedade agrícola para registrar análises e receber dados
            do QGIS.
          </p>
        </div>
        <Button onClick={openCreateDialog} className="shadow">
          <Plus className="mr-2 size-4" aria-hidden="true" />
          Cadastrar Nova Talha
        </Button>
      </div>

      {/* Barra de Filtro / Busca */}
      <div className="flex items-center gap-3">
        <div className="relative flex-1 max-w-sm">
          <Search
            className="absolute left-3 top-2.5 size-4 text-muted-foreground"
            aria-hidden="true"
          />
          <Input
            placeholder="Buscar por nome ou cultura..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="pl-9"
          />
        </div>
      </div>

      {/* Tabela de Talhas */}
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">
            <h2>Lista de Talhões ({filteredTalhas.length})</h2>
          </CardTitle>
          <CardDescription>
            Informações agronômicas de área, cultura atual e quantidade de análises registradas
          </CardDescription>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="flex items-center justify-center py-12 text-sm text-muted-foreground">
              <Loader2 className="mr-2 size-5 animate-spin text-primary" />
              Carregando talhas...
            </div>
          ) : filteredTalhas.length === 0 ? (
            <div className="rounded-lg border border-dashed p-10 text-center">
              <MapPin
                className="mx-auto size-10 text-muted-foreground/60 mb-3"
                aria-hidden="true"
              />
              <p className="text-base font-semibold">Nenhuma talha encontrada</p>
              <p className="text-xs text-muted-foreground max-w-sm mx-auto mt-1 mb-4">
                {searchTerm
                  ? 'Nenhum talhão corresponde aos termos pesquisados.'
                  : 'Comece cadastrando os talhões da sua lavoura para realizar análises de drone RGB.'}
              </p>
              <Button onClick={openCreateDialog}>Cadastrar Talha</Button>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead scope="col">Nome da Talha</TableHead>
                    <TableHead scope="col">Cultura</TableHead>
                    <TableHead scope="col">Área (ha)</TableHead>
                    <TableHead scope="col">Análises</TableHead>
                    <TableHead scope="col">Alertas</TableHead>
                    <TableHead scope="col">Observações</TableHead>
                    <TableHead scope="col" className="text-right">
                      Ações
                    </TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {filteredTalhas.map((talha) => {
                    const contagemAnalises = analises.filter((a) => a.talha === talha.id).length
                    return (
                      <TableRow key={talha.id}>
                        <TableCell className="font-semibold text-foreground">
                          <div className="flex items-center gap-2">
                            <Sprout className="size-4 text-primary shrink-0" aria-hidden="true" />
                            <span>{talha.nome}</span>
                          </div>
                        </TableCell>
                        <TableCell>
                          <Badge variant="secondary">{talha.cultura}</Badge>
                        </TableCell>
                        <TableCell>{Number(talha.area).toFixed(1)} ha</TableCell>
                        <TableCell>
                          <Badge variant="outline" className="text-xs">
                            {contagemAnalises} {contagemAnalises === 1 ? 'registro' : 'registros'}
                          </Badge>
                        </TableCell>
                        <TableCell>
                          {(() => {
                            const ativos = alertas.filter((al) => al.talha === talha.id)
                            if (ativos.length === 0)
                              return <span className="text-xs text-muted-foreground">—</span>
                            const criticos = ativos.filter(
                              (al) => al.severidade === 'critico',
                            ).length
                            const temCritico = criticos > 0
                            return (
                              <Link
                                to={`/alertas?talha=${talha.id}`}
                                className="focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded"
                                aria-label={`${ativos.length} ${ativos.length === 1 ? 'alerta ativo' : 'alertas ativos'} na talha ${talha.nome}`}
                              >
                                <Badge
                                  className={
                                    temCritico
                                      ? 'gap-1 bg-destructive text-white hover:bg-destructive'
                                      : 'gap-1 bg-amber-500 text-white hover:bg-amber-500'
                                  }
                                >
                                  <BellRing className="size-3" aria-hidden="true" />
                                  {ativos.length} {ativos.length === 1 ? 'alerta' : 'alertas'}
                                  {temCritico
                                    ? ` (${criticos} crític${criticos === 1 ? 'o' : 'os'})`
                                    : ''}
                                </Badge>
                              </Link>
                            )
                          })()}
                        </TableCell>
                        <TableCell className="max-w-[240px] truncate text-xs text-muted-foreground">
                          {talha.observacoes || '—'}
                        </TableCell>
                        <TableCell className="text-right">
                          <div className="flex items-center justify-end gap-1">
                            <Button
                              variant="ghost"
                              size="icon"
                              onClick={() => openEditDialog(talha)}
                              aria-label={`Editar talha ${talha.nome}`}
                            >
                              <Edit2 className="size-4 text-muted-foreground hover:text-foreground" />
                            </Button>
                            <Button
                              variant="ghost"
                              size="icon"
                              onClick={() => confirmDelete(talha)}
                              aria-label={`Excluir talha ${talha.nome}`}
                              className="text-destructive hover:bg-destructive/10"
                            >
                              <Trash2 className="size-4" />
                            </Button>
                          </div>
                        </TableCell>
                      </TableRow>
                    )
                  })}
                </TableBody>
              </Table>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Modal Dialog: Cadastrar / Editar Talha */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>
              {editingTalha ? `Editar Talha: ${editingTalha.nome}` : 'Cadastrar Nova Talha'}
            </DialogTitle>
            <DialogDescription>
              Informe o nome, cultura agrícola, área em hectares e notas adicionais.
            </DialogDescription>
          </DialogHeader>

          <form onSubmit={handleSave} className="space-y-4 py-2">
            <div className="space-y-1.5">
              <Label htmlFor="talha-nome">
                Nome da Talha{' '}
                <span aria-hidden="true" className="text-destructive">
                  *
                </span>
              </Label>
              <Input
                id="talha-nome"
                required
                placeholder="ex: Talhão 04 - Soja Sul"
                value={formNome}
                onChange={(e) => setFormNome(e.target.value)}
              />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-1.5">
                <Label htmlFor="talha-cultura">
                  Cultura{' '}
                  <span aria-hidden="true" className="text-destructive">
                    *
                  </span>
                </Label>
                <Input
                  id="talha-cultura"
                  required
                  placeholder="ex: Soja, Milho, Café"
                  value={formCultura}
                  onChange={(e) => setFormCultura(e.target.value)}
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="talha-area">
                  Área (hectares){' '}
                  <span aria-hidden="true" className="text-destructive">
                    *
                  </span>
                </Label>
                <Input
                  id="talha-area"
                  type="number"
                  step="0.1"
                  min="0.1"
                  required
                  placeholder="ex: 25.5"
                  value={formArea}
                  onChange={(e) => setFormArea(e.target.value)}
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="talha-obs">Observações (opcional)</Label>
              <Textarea
                id="talha-obs"
                rows={3}
                placeholder="Tipo de solo, data de semeadura, variedade da semente ou notas de manejo..."
                value={formObs}
                onChange={(e) => setFormObs(e.target.value)}
              />
            </div>

            <DialogFooter className="pt-2">
              <Button type="button" variant="outline" onClick={() => setDialogOpen(false)}>
                Cancelar
              </Button>
              <Button type="submit" disabled={saving}>
                {saving && <Loader2 className="mr-2 size-4 animate-spin" aria-hidden="true" />}
                {editingTalha ? 'Salvar Alterações' : 'Cadastrar Talha'}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Alert Dialog: Confirmar Exclusão */}
      <AlertDialog open={deleteConfirmOpen} onOpenChange={setDeleteConfirmOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Excluir esta talha?</AlertDialogTitle>
            <AlertDialogDescription>
              Tem certeza que deseja excluir o talhão <strong>"{talhaToDelete?.nome}"</strong>? Esta
              ação também removerá as análises e resultados associados a ele.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deleting}>Cancelar</AlertDialogCancel>
            <AlertDialogAction
              onClick={handleDelete}
              disabled={deleting}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              {deleting ? 'Excluindo...' : 'Sim, Excluir Talha'}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  )
}
