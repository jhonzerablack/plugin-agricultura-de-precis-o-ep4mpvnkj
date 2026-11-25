import pb from '@/lib/pocketbase/client'
import type { RecordModel } from 'pocketbase'
import type { TalhaRecord } from '@/services/api'

export type IndiceVegetacao = 'vari' | 'exg' | 'gli' | 'tgi'

export const INDICES_DISPONIVEIS: IndiceVegetacao[] = ['vari', 'exg', 'gli', 'tgi']

export type LimiarIndice = IndiceVegetacao

export type Severidade = 'critico' | 'atencao'

export type StatusAlerta = 'ativo' | 'resolvido'

export interface AlertaRecord extends RecordModel {
  user: string
  talha: string
  analise: string
  indice: IndiceVegetacao
  valor_medido: number
  limiar: number
  severidade: Severidade
  mensagem: string
  data_analise?: string
  status: StatusAlerta
  resolvido_por?: string
  resolvido_em?: string
  origem?: string
  created: string
  updated: string
  expand?: {
    talha?: TalhaRecord
    analise?: RecordModel
    resolvido_por?: RecordModel
  }
}

export interface LimiaresIndice {
  critico: number
  atencao: number
}

export interface LimiaresRecord extends RecordModel {
  user: string
  talha?: string
  vari_critico?: number
  vari_atencao?: number
  exg_critico?: number
  exg_atencao?: number
  gli_critico?: number
  gli_atencao?: number
  tgi_critico?: number
  tgi_atencao?: number
  created: string
  updated: string
}

/** Padrão sugerido quando não há configuração salva (valores de -1 a 1). */
export const LIMIARES_PADRAO: Record<IndiceVegetacao, LimiaresIndice> = {
  vari: { critico: 0.15, atencao: 0.3 },
  exg: { critico: 0.15, atencao: 0.3 },
  gli: { critico: 0.15, atencao: 0.3 },
  tgi: { critico: 0.15, atencao: 0.3 },
}

export const ROTULO_INDICE: Record<IndiceVegetacao, string> = {
  vari: 'VARI',
  exg: 'ExG',
  gli: 'GLI',
  tgi: 'TGI',
}

/** Classifica um valor usando os limiares efetivos (mesma lógica do backend). */
export function classificarValor(
  indice: IndiceVegetacao,
  valor: number,
  limiares?: Partial<Record<IndiceVegetacao, LimiaresIndice>>,
): Severidade | 'saudavel' {
  const lim = limiares?.[indice] ?? LIMIARES_PADRAO[indice]
  if (valor < lim.critico) return 'critico'
  if (valor < lim.atencao) return 'atencao'
  return 'saudavel'
}

/** Converte registros de configuração em mapa de limiares por índice. */
export function limiaresFromRecord(
  rec?: LimiaresRecord | null,
): Record<IndiceVegetacao, LimiaresIndice> {
  const base: Record<IndiceVegetacao, LimiaresIndice> = {
    vari: { ...LIMIARES_PADRAO.vari },
    exg: { ...LIMIARES_PADRAO.exg },
    gli: { ...LIMIARES_PADRAO.gli },
    tgi: { ...LIMIARES_PADRAO.tgi },
  }
  if (!rec) return base
  for (const idx of Object.keys(base) as IndiceVegetacao[]) {
    const c = rec[`${idx}_critico`]
    const a = rec[`${idx}_atencao`]
    if (typeof c === 'number' && isFinite(c)) base[idx].critico = c
    if (typeof a === 'number' && isFinite(a)) base[idx].atencao = a
  }
  return base
}

// ---------------- Alertas ----------------
export async function listAlertas(filtros?: {
  status?: StatusAlerta | 'todos'
  severidade?: Severidade | 'todas'
  talha?: string
}): Promise<AlertaRecord[]> {
  const partes: string[] = []
  if (filtros?.status && filtros.status !== 'todos') {
    partes.push(`status = "${filtros.status}"`)
  }
  if (filtros?.severidade && filtros.severidade !== 'todas') {
    partes.push(`severidade = "${filtros.severidade}"`)
  }
  if (filtros?.talha) {
    partes.push(`talha = "${filtros.talha}"`)
  }
  return pb.collection('alertas').getFullList<AlertaRecord>({
    filter: partes.length > 0 ? partes.join(' && ') : undefined,
    sort: '-created',
    expand: 'talha,analise,resolvido_por',
  })
}

export async function contarAlertasAtivos(): Promise<number> {
  return pb
    .collection('alertas')
    .getFullList<AlertaRecord>({
      filter: 'status = "ativo"',
      fields: 'id,severidade',
    })
    .then((r) => r.length)
}

export async function resolverAlerta(id: string, userId: string): Promise<AlertaRecord> {
  return pb.collection('alertas').update<AlertaRecord>(id, {
    status: 'resolvido',
    resolvido_por: userId,
    resolvido_em: new Date().toISOString(),
  })
}

// ---------------- Limiares (API usada pelas telas) ----------------

/** Busca os limiares globais (ou os padrões se não configurados). */
export async function getLimiares(): Promise<Record<IndiceVegetacao, LimiaresIndice>> {
  const regs = await pb
    .collection('limiares_config')
    .getFullList<LimiaresRecord>({ filter: 'talha = ""' })
  return limiaresFromRecord(regs[0] ?? null)
}

/** Busca os limiares de uma talha (override; cai nos padrões se não configurado). */
export async function getLimiaresTalha(
  talhaId: string,
): Promise<Record<IndiceVegetacao, LimiaresIndice>> {
  const regs = await pb
    .collection('limiares_config')
    .getFullList<LimiaresRecord>({ filter: `talha = "${talhaId}"` })
  return limiaresFromRecord(regs[0] ?? null)
}

/** Salva (cria ou atualiza) os limiares globais. */
export async function saveLimiares(
  limiares: Record<IndiceVegetacao, LimiaresIndice>,
): Promise<void> {
  const regs = await pb
    .collection('limiares_config')
    .getFullList<LimiaresRecord>({ filter: 'talha = ""' })
  const data = {
    vari_critico: limiares.vari.critico,
    vari_atencao: limiares.vari.atencao,
    exg_critico: limiares.exg.critico,
    exg_atencao: limiares.exg.atencao,
    gli_critico: limiares.gli.critico,
    gli_atencao: limiares.gli.atencao,
    tgi_critico: limiares.tgi.critico,
    tgi_atencao: limiares.tgi.atencao,
  }
  if (regs.length > 0) {
    await pb.collection('limiares_config').update<LimiaresRecord>(regs[0].id, data)
  } else {
    await pb.collection('limiares_config').create(data)
  }
}

/** Salva (cria ou atualiza) os limiares de uma talha específica. */
export async function saveLimiaresTalha(
  talhaId: string,
  limiares: Record<IndiceVegetacao, LimiaresIndice>,
): Promise<void> {
  const regs = await pb
    .collection('limiares_config')
    .getFullList<LimiaresRecord>({ filter: `talha = "${talhaId}"` })
  const data = {
    talha: talhaId,
    vari_critico: limiares.vari.critico,
    vari_atencao: limiares.vari.atencao,
    exg_critico: limiares.exg.critico,
    exg_atencao: limiares.exg.atencao,
    gli_critico: limiares.gli.critico,
    gli_atencao: limiares.gli.atencao,
    tgi_critico: limiares.tgi.critico,
    tgi_atencao: limiares.tgi.atencao,
  }
  if (regs.length > 0) {
    await pb.collection('limiares_config').update<LimiaresRecord>(regs[0].id, data)
  } else {
    await pb.collection('limiares_config').create(data)
  }
}
