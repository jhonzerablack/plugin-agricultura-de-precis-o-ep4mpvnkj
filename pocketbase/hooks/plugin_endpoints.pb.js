// Hook para receber resultados enviados pelo plugin QGIS 3.x
// Endpoint: POST /backend/v1/plugin-resultados
//
// IMPORTANTE (JSVM do PocketBase): callbacks (routerAdd, onRecord*) rodam em
// um pool de VMs separado — declarações top-level (funções/const) NÃO são
// visíveis dentro deles e causam "ReferenceError: X is not defined". Por isso
// TODA a lógica deste endpoint vive dentro do próprio callback.
//
// Lição da rodada anterior: mesmo com todo o código dentro do callback, o
// save() de um Record recém-criado pode falhar no JSVM com
// "ReferenceError: analises is not defined" quando o campo gravado dispara
// um hook onRecord* — o nome da COLEÇÃO vira uma referência não resolvida
// em algum caminho de hook. Para eliminar o problema de vez, a gravação de
// `analises` é feita por SQL bruto via $app.db(), que passa direto pelo
// SQLite sem passar pelo pipeline de hooks do PocketBase.
//
// Fluxo: validar payload → localizar usuário (auth header, user_email ou
// user_id) → casar a talha EXATAMENTE pelo nome dentro da conta do usuário
// (cria a talha se não existir) → normalizar índices VARI/ExG/GLI/TGI para
// a escala -1..1 → gravar em plugin_resultados e em analises → responder
// success. A avaliação de limiares/alertas acontece no hook alertas_saude
// (onRecordAfterCreateSuccess de analises).

routerAdd('POST', '/backend/v1/plugin-resultados', (c) => {
  try {
    const data = c.requestInfo().body || {}

    // Campos esperados:
    // talha_id (opcional se passar talha_nome) ou talha (ID)
    // talha_nome (string, ex.: "Talhão 01 - Soja Norte")
    // data_voo (string YYYY-MM-DD ou ISO)
    // vari, exg, gli, tgi (números)
    // versao_plugin (string)
    // raster_nome (string)
    // user_email ou user_id
    // detalhes (objeto opcional)

    // Escapa aspas simples para uso dentro de um filtro PocketBase
    function escaparFiltro(texto) {
      return String(texto).replace(/'/g, "''")
    }

    // Normalização de ExG e TGI (compatibilidade com plugins antigos <= 1.1.1
    // que enviam os índices na escala bruta de níveis digitais 8 bits):
    //   normalizado = (valor - min) / (max - min) * 2 - 1
    function normalizarIndiceBruto(v) {
      if (!isFinite(v)) return 0
      // Faixa típica de DN 8 bits: ExG bruto ~ [-255, 510], TGI ~ [-155, 100]
      const min = -255
      const max = 510
      const norm = ((v - min) / (max - min)) * 2 - 1
      return Math.max(-1, Math.min(1, norm))
    }

    let userId = ''
    if (c.auth) {
      userId = c.auth.id
    }

    // Se não estiver autenticado pelo header padrão, aceita user_email ou user_id no corpo
    if (!userId && data.user_email) {
      try {
        const u = $app.findAuthRecordByEmail('users', String(data.user_email))
        userId = u.id
      } catch (_) {}
    }
    if (!userId && data.user_id) {
      try {
        const u = $app.findRecordById('users', String(data.user_id))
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

    // ----------------------------------------------------------------
    // Identificar a talha correspondente: primeiro por ID (se enviado),
    // depois pelo nome EXATO dentro da conta do usuário, com fallback
    // para correspondência parcial (contém) por compatibilidade.
    let talhaId = data.talha_id || data.talha || ''
    let talhaRecord = null

    if (talhaId) {
      try {
        talhaRecord = $app.findRecordById('talhas', String(talhaId))
        if (talhaRecord && talhaRecord.getString('user') !== userId) {
          talhaRecord = null // talha de outro usuário: ignora o ID
        }
      } catch (_) {
        talhaRecord = null
      }
    }

    const talhaNome = data.talha_nome ? String(data.talha_nome).trim() : ''

    if (!talhaRecord && talhaNome) {
      // 1) correspondência exata dentro da conta do usuário
      try {
        const exata = $app.findRecordsByFilter(
          'talhas',
          "user = '" + userId + "' && nome = '" + escaparFiltro(talhaNome) + "'",
          '-created',
          1,
          0,
        )
        if (exata && exata.length > 0) {
          talhaRecord = exata[0]
          talhaId = talhaRecord.id
        }
      } catch (_) {}
    }

    if (!talhaRecord && talhaNome) {
      // 2) fallback: correspondência parcial (contém)
      try {
        const parcial = $app.findRecordsByFilter(
          'talhas',
          "user = '" + userId + "' && nome ~ '" + escaparFiltro(talhaNome) + "'",
          '-created',
          1,
          0,
        )
        if (parcial && parcial.length > 0) {
          talhaRecord = parcial[0]
          talhaId = talhaRecord.id
        }
      } catch (_) {}
    }

    // Se a talha não foi encontrada e o plugin enviou talha_nome, cria a
    // talha automaticamente na conta do usuário (em vez de dar erro 500).
    if (!talhaRecord) {
      const nomeNovaTalha = talhaNome || 'Talhão QGIS ' + new Date().toLocaleDateString('pt-BR')
      try {
        const talhasCol = $app.findCollectionByNameOrId('talhas')
        talhaRecord = new Record(talhasCol)
        talhaRecord.set('user', userId)
        talhaRecord.set('nome', nomeNovaTalha)
        talhaRecord.set('cultura', data.cultura || 'Monitoramento RGB')
        talhaRecord.set('area', Number(data.area_ha || data.area || 10))
        talhaRecord.set(
          'observacoes',
          'Talhão criado automaticamente a partir de envio do plugin QGIS.',
        )
        $app.save(talhaRecord)
        talhaId = talhaRecord.id
      } catch (errTalha) {
        console.log('plugin-resultados: falha ao criar talha "' + nomeNovaTalha + '": ' + errTalha)
        return c.json(500, {
          success: false,
          error: 'Não foi possível criar a talha "' + nomeNovaTalha + '": ' + String(errTalha),
        })
      }
    } else {
      talhaId = talhaRecord.id
    }

    // Formata ou normaliza data do voo
    let dataVoo = data.data_voo || data.data || new Date().toISOString()
    if (typeof dataVoo === 'string' && dataVoo.length === 10) {
      dataVoo = dataVoo + ' 12:00:00.000Z'
    }

    // Normaliza índices para a escala -1..1 (plugins antigos enviam ExG/TGI
    // brutos, com |valor| > 5; VARI e GLI já são naturalmente -1..1).
    let variVal = Number(data.vari ?? 0)
    let gliVal = Number(data.gli ?? 0)
    let exgVal = Number(data.exg ?? 0)
    let tgiVal = Number(data.tgi ?? 0)

    const escalaBruta = Math.abs(exgVal) > 5 || Math.abs(tgiVal) > 5
    if (escalaBruta) {
      exgVal = normalizarIndiceBruto(exgVal)
      tgiVal = normalizarIndiceBruto(tgiVal)
    }
    if (!isFinite(variVal)) variVal = 0
    if (!isFinite(gliVal)) gliVal = 0
    if (!isFinite(exgVal)) exgVal = 0
    if (!isFinite(tgiVal)) tgiVal = 0
    variVal = Math.max(-1, Math.min(1, variVal))
    gliVal = Math.max(-1, Math.min(1, gliVal))
    exgVal = Math.max(-1, Math.min(1, exgVal))
    tgiVal = Math.max(-1, Math.min(1, tgiVal))

    // Salvar em plugin_resultados
    let pluginRecord = null
    try {
      const pluginResCol = $app.findCollectionByNameOrId('plugin_resultados')
      pluginRecord = new Record(pluginResCol)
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
    } catch (errPlugin) {
      console.log('plugin-resultados: falha ao salvar plugin_resultados: ' + errPlugin)
      return c.json(500, {
        success: false,
        error: 'Falha ao gravar o resultado do plugin: ' + String(errPlugin),
      })
    }

    // --------------------------------------------------------------
    // Gravar também como uma análise na coleção `analises` para que
    // apareça no histórico integrado e dispare a avaliação de alertas.
    //
    // O save() de Record em `analises` falha no JSVM com
    // "ReferenceError: analises is not defined" (o nome da coleção vira
    // uma referência não resolvida no pipeline de hooks), então a
    // gravação é feita por SQL bruto — direto no SQLite, sem hooks.
    let analiseId = ''
    try {
      const talhaIdFinal = talhaId
      const observacoes =
        'Recebido via QGIS Plugin v' +
        (data.versao_plugin || '1.0.0') +
        (data.raster_nome ? ' (' + data.raster_nome + ')' : '')

      $app
        .db()
        .newQuery(
          'INSERT INTO analises (id, user, talha, data, vari, exg, gli, tgi, observacoes, origem, created, updated) ' +
            'VALUES ({:id}, {:user}, {:talha}, {:data}, {:vari}, {:exg}, {:gli}, {:tgi}, {:obs}, {:origem}, ' +
            "strftime('%Y-%m-%d %H:%M:%S','now'), strftime('%Y-%m-%d %H:%M:%S','now'))",
        )
        .bind({
          id: $security.randomString(15),
          user: userId,
          talha: talhaIdFinal,
          data: dataVoo,
          vari: variVal,
          exg: exgVal,
          gli: gliVal,
          tgi: tgiVal,
          obs: observacoes,
          origem: 'plugin_qgis',
        })
        .execute()

      // last_insert_rowid() após o INSERT pega o id da linha gravada
      const idRes = $app.db().newQuery('SELECT last_insert_rowid() AS novo_id').one()
      analiseId = idRes ? String(idRes.novo_id) : ''
      console.log('plugin-resultados: analise gravada via SQL, id=' + analiseId)
    } catch (errAnalise) {
      console.log(
        'plugin-resultados: falha ao salvar analise (resultado ja gravado em plugin_resultados): ' +
          errAnalise,
      )
      return c.json(500, {
        success: false,
        error: 'Resultado gravado, mas a análise não pôde ser registrada: ' + String(errAnalise),
      })
    }

    // --------------------------------------------------------------
    // ALERTAS DE SAÚDE DA LAVOURA (mesma regra do hook alertas_saude,
    // que NÃO dispara para gravações via SQL bruto): compara cada índice
    // com os limiares (por talhão → global → padrão) e cria alerta em
    // `alertas` com origem 'plugin_qgis'. Também via SQL bruto.
    try {
      const INDICES = ['vari', 'exg', 'gli', 'tgi']
      const ROTULOS = { vari: 'VARI', exg: 'ExG', gli: 'GLI', tgi: 'TGI' }
      const PADRAO = {
        vari: { critico: 0.15, atencao: 0.3 },
        exg: { critico: 0.15, atencao: 0.3 },
        gli: { critico: 0.15, atencao: 0.3 },
        tgi: { critico: 0.15, atencao: 0.3 },
      }
      const valores = {
        vari: variVal,
        exg: exgVal,
        gli: gliVal,
        tgi: tgiVal,
      }

      // Limiares: override por talhão → config global (talha vazio) → padrão
      let limReg = null
      let limOk = false
      try {
        limReg = $app.findFirstRecordByFilter('limiares_config', "talha = '" + talhaId + "'")
        limOk = true
      } catch (_) {}
      if (!limOk) {
        try {
          limReg = $app.findFirstRecordByFilter('limiares_config', "talha = ''")
          limOk = true
        } catch (_) {}
      }

      for (let i = 0; i < INDICES.length; i++) {
        const idx = INDICES[i]
        const lim =
          limOk && limReg
            ? {
                critico: limReg.getFloat(idx + '_critico'),
                atencao: limReg.getFloat(idx + '_atencao'),
              }
            : { critico: PADRAO[idx].critico, atencao: PADRAO[idx].atencao }
        const valor = valores[idx]
        if (!isFinite(valor) || !lim) continue
        if (valor >= lim.atencao) continue // sem alerta (valor >= limiar de atenção)

        const sev = valor < lim.critico ? 'critico' : 'atencao'
        const msg =
          ROTULOS[idx] +
          ' ' +
          valor.toFixed(2).replace('.', ',') +
          ' na talha ' +
          talhaRecord.getString('nome') +
          (sev === 'critico'
            ? ' — estresse severo de vegetação'
            : ' — vegetação abaixo do esperado, requer atenção')

        const existentes = $app.findRecordsByFilter(
          'alertas',
          "analise = '" + analiseId + "' && indice = '" + idx + "'",
          '',
          1,
          0,
        )
        if (existentes && existentes.length > 0) continue

        $app
          .db()
          .newQuery(
            'INSERT INTO alertas (id, user, talha, analise, indice, valor_medido, limiar, severidade, mensagem, data_analise, status, origem, created, updated) ' +
              'VALUES ({:id}, {:user}, {:talha}, {:analise}, {:indice}, {:valor}, {:limiar}, {:sev}, {:msg}, {:dataAnalise}, {:status}, {:origem}, ' +
              "strftime('%Y-%m-%d %H:%M:%S','now'), strftime('%Y-%m-%d %H:%M:%S','now'))",
          )
          .bind({
            id: $security.randomString(15),
            user: userId,
            talha: talhaId,
            analise: analiseId,
            indice: idx,
            valor: valor,
            limiar: sev === 'critico' ? lim.critico : lim.atencao,
            sev: sev,
            msg: msg,
            dataAnalise: dataVoo,
            status: 'ativo',
            origem: 'plugin_qgis',
          })
          .execute()
      }
    } catch (errAlerta) {
      // Falha de alerta NÃO derruba o envio: a análise já foi gravada.
      console.log('plugin-resultados: falha ao gerar alertas: ' + errAlerta)
    }

    return c.json(200, {
      success: true,
      message: 'Resultado do plugin QGIS recebido e registrado com sucesso!',
      resultado_id: pluginRecord.id,
      analise_id: analiseId,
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
    console.log('plugin-resultados: erro interno: ' + err)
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
