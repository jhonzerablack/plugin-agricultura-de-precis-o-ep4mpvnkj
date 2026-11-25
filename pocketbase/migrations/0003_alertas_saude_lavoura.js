// Migração 0003: sistema de alertas de saúde da lavoura
// - Coleção "alertas": alertas gerados automaticamente quando os índices
//   de vegetação de uma análise ficam abaixo dos limiares configurados.
// - Coleção "limiares_config": limiares globais (talha vazia) e por talhão (override).
// - Backfill: gera alertas para análises já existentes que apresentem índices baixos.

const INDICES = ['vari', 'exg', 'gli', 'tgi']

// Padrões sugeridos: abaixo de 0,15 = crítico; entre 0,15 e 0,30 = atenção
const LIMIARES_PADRAO = {
  vari: { critico: 0.15, atencao: 0.3 },
  exg: { critico: 0.15, atencao: 0.3 },
  gli: { critico: 0.15, atencao: 0.3 },
  tgi: { critico: 0.15, atencao: 0.3 },
}

const rotulo = { vari: 'VARI', exg: 'ExG', gli: 'GLI', tgi: 'TGI' }

function carregarLimiares(app, talhaId) {
  // 1) Override por talhão
  try {
    const r = app.findFirstRecordByFilter('limiares_config', "talha = '" + talhaId + "'")
    return {
      critico: r.getFloat('vari_critico'),
      atencao: r.getFloat('vari_atencao'),
      porIndice: {
        vari: { critico: r.getFloat('vari_critico'), atencao: r.getFloat('vari_atencao') },
        exg: { critico: r.getFloat('exg_critico'), atencao: r.getFloat('exg_atencao') },
        gli: { critico: r.getFloat('gli_critico'), atencao: r.getFloat('gli_atencao') },
        tgi: { critico: r.getFloat('tgi_critico'), atencao: r.getFloat('tgi_atencao') },
      },
    }
  } catch (_) {}

  // 2) Config global (talha vazio)
  try {
    const r = app.findFirstRecordByFilter('limiares_config', "talha = ''")
    return {
      critico: r.getFloat('vari_critico'),
      atencao: r.getFloat('vari_atencao'),
      porIndice: {
        vari: { critico: r.getFloat('vari_critico'), atencao: r.getFloat('vari_atencao') },
        exg: { critico: r.getFloat('exg_critico'), atencao: r.getFloat('exg_atencao') },
        gli: { critico: r.getFloat('gli_critico'), atencao: r.getFloat('gli_atencao') },
        tgi: { critico: r.getFloat('tgi_critico'), atencao: r.getFloat('tgi_atencao') },
      },
    }
  } catch (_) {}

  // 3) Padrão embutido
  return {
    critico: 0.15,
    atencao: 0.3,
    porIndice: JSON.parse(JSON.stringify(LIMIARES_PADRAO)),
  }
}

function valorIndice(analise, idx) {
  return Number(analise.getString(idx))
}

function gerarAlertasParaAnalise(app, analise) {
  const talhaId = analise.getString('talha')
  if (!talhaId) return

  const talha = app.findRecordById('talhas', talhaId)
  const talhaNome = talha.getString('nome')
  const userId = analise.getString('user')
  const limiares = carregarLimiares(app, talhaId)
  const dataAnalise = analise.getString('data')
  const origem = analise.getString('origem') || 'web'

  for (const idx of INDICES) {
    const valor = valorIndice(analise, idx)
    const lim = limiares.porIndice[idx]
    if (!lim || !isFinite(valor)) continue

    let severidade = ''
    if (valor < lim.critico) severidade = 'critico'
    else if (valor < lim.atencao) severidade = 'atencao'
    else continue

    // Evita duplicar alerta idêntico para a mesma análise + índice
    const existentes = app.findRecordsByFilter(
      'alertas',
      "analise = '" + analise.id + "' && indice = '" + idx + "'",
      '',
      1,
      0,
    )
    if (existentes && existentes.length > 0) continue

    const msg =
      rotulo[idx] +
      ' ' +
      valor.toFixed(2).replace('.', ',') +
      ' na talha ' +
      talhaNome +
      (severidade === 'critico'
        ? ' — estresse severo de vegetação'
        : ' — vegetação abaixo do esperado, requer atenção')

    const col = app.findCollectionByNameOrId('alertas')
    const alerta = new Record(col)
    alerta.set('user', userId)
    alerta.set('talha', talhaId)
    alerta.set('analise', analise.id)
    alerta.set('indice', idx)
    alerta.set('valor_medido', valor)
    alerta.set('limiar', severidade === 'critico' ? lim.critico : lim.atencao)
    alerta.set('severidade', severidade)
    alerta.set('mensagem', msg)
    alerta.set('data_analise', dataAnalise)
    alerta.set('status', 'ativo')
    alerta.set('origem', origem)
    app.save(alerta)
  }
}

function limiaresPorTalhaOuGlobal(app, talhaId) {
  return carregarLimiares(app, talhaId)
}

migrate(
  (app) => {
    // ---------- Coleção: limiares_config ----------
    const limiaresCol = new Collection({
      name: 'limiares_config',
      type: 'base',
      listRule: "@request.auth.id != '' && user = @request.auth.id",
      viewRule: "@request.auth.id != '' && user = @request.auth.id",
      createRule: "@request.auth.id != '' && user = @request.auth.id",
      updateRule: "@request.auth.id != '' && user = @request.auth.id",
      deleteRule: "@request.auth.id != '' && user = @request.auth.id",
      fields: [
        {
          name: 'user',
          type: 'relation',
          required: true,
          collectionId: '_pb_users_auth_',
          cascadeDelete: true,
          maxSelect: 1,
        },
        {
          name: 'talha',
          type: 'relation',
          required: false,
          collectionId: app.findCollectionByNameOrId('talhas').id,
          cascadeDelete: true,
          maxSelect: 1,
        },
        { name: 'vari_critico', type: 'number' },
        { name: 'vari_atencao', type: 'number' },
        { name: 'exg_critico', type: 'number' },
        { name: 'exg_atencao', type: 'number' },
        { name: 'gli_critico', type: 'number' },
        { name: 'gli_atencao', type: 'number' },
        { name: 'tgi_critico', type: 'number' },
        { name: 'tgi_atencao', type: 'number' },
        { name: 'created', type: 'autodate', onCreate: true, onUpdate: false },
        { name: 'updated', type: 'autodate', onCreate: true, onUpdate: true },
      ],
      indexes: ['CREATE UNIQUE INDEX idx_limiares_user_talha ON limiares_config (user, talha)'],
    })
    app.save(limiaresCol)

    // ---------- Coleção: alertas ----------
    const alertasCol = new Collection({
      name: 'alertas',
      type: 'base',
      // Leitura restrita ao dono; criação só pelo backend (hooks usam privilégio de superuser)
      listRule: "@request.auth.id != '' && user = @request.auth.id",
      viewRule: "@request.auth.id != '' && user = @request.auth.id",
      createRule: null,
      // "Resolver" é a única mudança feita pelo cliente: status + quem/quando
      updateRule: "@request.auth.id != '' && user = @request.auth.id && status = 'ativo'",
      deleteRule: "@request.auth.id != '' && user = @request.auth.id",
      fields: [
        {
          name: 'user',
          type: 'relation',
          required: true,
          collectionId: '_pb_users_auth_',
          cascadeDelete: true,
          maxSelect: 1,
        },
        {
          name: 'talha',
          type: 'relation',
          required: true,
          collectionId: app.findCollectionByNameOrId('talhas').id,
          cascadeDelete: true,
          maxSelect: 1,
        },
        {
          name: 'analise',
          type: 'relation',
          required: true,
          collectionId: app.findCollectionByNameOrId('analises').id,
          cascadeDelete: true,
          maxSelect: 1,
        },
        {
          name: 'indice',
          type: 'select',
          values: ['vari', 'exg', 'gli', 'tgi'],
          maxSelect: 1,
          required: true,
        },
        { name: 'valor_medido', type: 'number', required: true },
        { name: 'limiar', type: 'number', required: true },
        {
          name: 'severidade',
          type: 'select',
          values: ['critico', 'atencao'],
          maxSelect: 1,
          required: true,
        },
        { name: 'mensagem', type: 'text', required: true },
        { name: 'data_analise', type: 'date' },
        {
          name: 'status',
          type: 'select',
          values: ['ativo', 'resolvido'],
          maxSelect: 1,
          required: true,
        },
        {
          name: 'resolvido_por',
          type: 'relation',
          collectionId: '_pb_users_auth_',
          cascadeDelete: false,
          maxSelect: 1,
        },
        { name: 'resolvido_em', type: 'date' },
        { name: 'origem', type: 'text' },
        { name: 'created', type: 'autodate', onCreate: true, onUpdate: false },
        { name: 'updated', type: 'autodate', onCreate: true, onUpdate: true },
      ],
      indexes: [
        'CREATE UNIQUE INDEX idx_alertas_analise_indice ON alertas (analise, indice)',
        'CREATE INDEX idx_alertas_user_status ON alertas (user, status)',
        'CREATE INDEX idx_alertas_talha ON alertas (talha)',
      ],
    })
    app.save(alertasCol)

    // ---------- Backfill: alertas para análises já existentes ----------
    const analises = app.findRecordsByFilter('analises', '1=1', '-created', 500, 0)
    for (const a of analises) {
      try {
        gerarAlertasParaAnalise(app, a)
      } catch (e) {
        console.log('backfill alerta falhou p/ analise ' + a.id + ': ' + e)
      }
    }
  },
  (app) => {
    // down
    try {
      const a = app.findCollectionByNameOrId('alertas')
      app.delete(a)
    } catch (_) {}
    try {
      const l = app.findCollectionByNameOrId('limiares_config')
      app.delete(l)
    } catch (_) {}
  },
)
