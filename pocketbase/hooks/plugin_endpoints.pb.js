// Hook para receber resultados enviados pelo plugin QGIS 3.x
// Endpoint: POST /backend/v1/plugin-resultados
// Também suporta OPTIONS para pre-flight CORS

routerAdd('POST', '/backend/v1/plugin-resultados', (c) => {
  try {
    const data = c.requestInfo().body || {}

    // Campos esperados:
    // talha_id (opcional se passar talha_nome) ou talha (ID)
    // talha_nome (string)
    // data_voo (string YYYY-MM-DD ou ISO)
    // vari, exg, gli, tgi (números)
    // versao_plugin (string)
    // raster_nome (string)
    // user_email ou token / user_id
    // detalhes (objeto opcional)

    let userId = ''
    if (c.auth) {
      userId = c.auth.id
    }

    // Se não estiver autenticado pelo header padrão, aceita user_email ou user_id no corpo
    if (!userId && data.user_email) {
      try {
        const u = $app.findAuthRecordByEmail('users', data.user_email)
        userId = u.id
      } catch (_) {}
    } else if (!userId && data.user_id) {
      try {
        const u = $app.findRecordById('users', data.user_id)
        userId = u.id
      } catch (_) {}
    }

    // Se ainda não encontrou, pega o primeiro usuário da base para vincular
    if (!userId) {
      try {
        const firstUser = $app.findRecordsByFilter('users', '1=1', '+created', 1, 0)
        if (firstUser && firstUser.length > 0) {
          userId = firstUser[0].id
        }
      } catch (_) {}
    }

    if (!userId) {
      return c.json(400, {
        success: false,
        error: 'Nenhum usuário encontrado para associar o resultado.',
      })
    }

    // Identificar a talha correspondente
    let talhaId = data.talha_id || data.talha || ''
    let talhaRecord = null

    if (talhaId) {
      try {
        talhaRecord = $app.findRecordById('talhas', talhaId)
      } catch (_) {}
    }

    if (!talhaRecord && data.talha_nome) {
      try {
        const found = $app.findRecordsByFilter(
          'talhas',
          "user = '" + userId + "' && nome ~ '" + data.talha_nome.replace(/'/g, '') + "'",
          '-created',
          1,
          0,
        )
        if (found && found.length > 0) {
          talhaRecord = found[0]
          talhaId = talhaRecord.id
        }
      } catch (_) {}
    }

    // Se a talha não foi encontrada e o plugin enviou talha_nome, cria a talha automaticamente
    if (!talhaRecord) {
      const talhasCol = $app.findCollectionByNameOrId('talhas')
      talhaRecord = new Record(talhasCol)
      talhaRecord.set('user', userId)
      talhaRecord.set(
        'nome',
        data.talha_nome || 'Talhão QGIS ' + new Date().toLocaleDateString('pt-BR'),
      )
      talhaRecord.set('cultura', data.cultura || 'Monitoramento RGB')
      talhaRecord.set('area', Number(data.area_ha || data.area || 10))
      talhaRecord.set(
        'observacoes',
        'Talhão criado automaticamente a partir de envio do plugin QGIS.',
      )
      $app.save(talhaRecord)
      talhaId = talhaRecord.id
    }

    // Formata ou normaliza data do voo
    let dataVoo = data.data_voo || data.data || new Date().toISOString()
    if (typeof dataVoo === 'string' && dataVoo.length === 10) {
      dataVoo = dataVoo + ' 12:00:00.000Z'
    }

    // ------------------------------------------------------------------
    // Normalização de ExG e TGI (compatibilidade com versões antigas do
    // plugin): os limiares de alerta (0,15 crítico / 0,30 atenção) esperam
    // índices normalizados na faixa -1..1. Plugins antigos (<= 1.1.1) enviam
    // ExG e TGI na escala bruta de níveis digitais (ex.: 48,6 ou 32,71 —
    // sempre com |valor| > 5). Se ambos os índices vierem nessa escala,
    // assume-se que estão brutos e normalizamos por min-max:
    //   normalizado = (valor - min) / (max - min) * 2 - 1
    // com min/max tipicos de DN 8 bits. VARI e GLI já são naturalmente -1..1.
    const variVal = Number(data.vari ?? 0)
    const gliVal = Number(data.gli ?? 0)
    let exgVal = Number(data.exg ?? 0)
    let tgiVal = Number(data.tgi ?? 0)

    function normalizarBruto(v) {
      if (!isFinite(v)) return 0
      // Faixa típica de DN 8 bits para os índices brutos:
      //   ExG bruto ~ [-255, 510]  TGI bruto ~ [-155, 100]
      const min = -255
      const max = 510
      const norm = ((v - min) / (max - min)) * 2 - 1
      return Math.max(-1, Math.min(1, norm))
    }

    const escalaBruta = Math.abs(exgVal) > 5 || Math.abs(tgiVal) > 5
    if (escalaBruta) {
      exgVal = normalizarBruto(exgVal)
      tgiVal = normalizarBruto(tgiVal)
    }
    // Clamp de segurança para o caso de índices já normalizados fora da faixa
    if (exgVal > -1.000001 && exgVal < 5 && (exgVal < -1 || exgVal > 1)) {
      exgVal = Math.max(-1, Math.min(1, exgVal))
    }
    if (tgiVal > -1.000001 && tgiVal < 5 && (tgiVal < -1 || tgiVal > 1)) {
      tgiVal = Math.max(-1, Math.min(1, tgiVal))
    }

    // Salvar em plugin_resultados
    const pluginResCol = $app.findCollectionByNameOrId('plugin_resultados')
    const pluginRecord = new Record(pluginResCol)
    pluginRecord.set('user', userId)
    pluginRecord.set('talha', talhaId)
    pluginRecord.set('talha_nome', talhaRecord.getString('nome'))
    pluginRecord.set('data_voo', dataVoo)
    pluginRecord.set('vari', variVal)
    pluginRecord.set('exg', exgVal)
    pluginRecord.set('gli', gliVal)
    pluginRecord.set('tgi', tgiVal)
    pluginRecord.set('versao_plugin', data.versao_plugin || '1.0.0')
    pluginRecord.set('raster_nome', data.raster_nome || 'raster_qgis.tif')
    pluginRecord.set(
      'detalhes_json',
      typeof data.detalhes === 'object'
        ? JSON.stringify(data.detalhes)
        : data.detalhes_json || '{}',
    )
    $app.save(pluginRecord)

    // Também salvar como uma análise na coleção `analises` para que apareça no histórico integrado
    const analisesCol = $app.findCollectionByNameOrId('analises')
    const analiseRecord = new Record(analisesCol)
    analiseRecord.set('user', userId)
    analiseRecord.set('talha', talhaId)
    analiseRecord.set('data', dataVoo)
    analiseRecord.set('vari', variVal)
    analiseRecord.set('exg', exgVal)
    analiseRecord.set('gli', gliVal)
    analiseRecord.set('tgi', tgiVal)
    analiseRecord.set(
      'observacoes',
      'Recebido via QGIS Plugin v' +
        (data.versao_plugin || '1.0.0') +
        (data.raster_nome ? ' (' + data.raster_nome + ')' : ''),
    )
    analiseRecord.set('origem', 'plugin_qgis')
    $app.save(analiseRecord)

    return c.json(200, {
      success: true,
      message: 'Resultado do plugin QGIS recebido e registrado com sucesso!',
      resultado_id: pluginRecord.id,
      analise_id: analiseRecord.id,
      talha_id: talhaId,
      talha_nome: talhaRecord.getString('nome'),
      valores: {
        vari: variVal,
        exg: exgVal,
        gli: gliVal,
        tgi: tgiVal,
      },
    })
  } catch (err) {
    return c.json(500, {
      success: false,
      error: 'Erro interno ao processar dados do plugin QGIS: ' + err.toString(),
    })
  }
})

// Endpoint GET para verificação de status e instruções da API
routerAdd('GET', '/backend/v1/plugin-status', (c) => {
  return c.json(200, {
    status: 'online',
    servico: 'API do Painel de Agricultura de Precisão',
    versao_compativel_plugin: '1.0.0',
    indices_suportados: ['VARI', 'ExG', 'GLI', 'TGI'],
    qgis_versao_recomendada: '3.x (3.22 a 3.36+)',
    endpoint_envio: '/backend/v1/plugin-resultados',
  })
})
